"""Shared helpers: JSON/YAML data I/O, hashing, safe paths, colour math.

PyYAML is used for reading YAML when it is installed, but the module ships a
small, tested YAML subset parser and emitter so the toolkit works on a bare
Python installation. The subset supports block mappings, block sequences,
quoted and plain scalars, comments, and the empty flow collections `[]`/`{}`.
It deliberately rejects block scalars (`|`, `>`) and flow collections with
content, because silently mis-parsing them would corrupt knowledge entries.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import tempfile
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "2.0"

# --------------------------------------------------------------------------
# YAML subset
# --------------------------------------------------------------------------

_TRUE = {"true", "yes", "on"}
_FALSE = {"false", "no", "off"}
_NULL = {"null", "~", "none"}


class YamlSubsetError(ValueError):
    """Raised when YAML outside the supported subset is encountered."""


def _strip_comment(line: str) -> str:
    out = []
    quote = None
    i = 0
    while i < len(line):
        ch = line[i]
        if quote:
            out.append(ch)
            if ch == "\\" and quote == '"' and i + 1 < len(line):
                out.append(line[i + 1])
                i += 2
                continue
            if ch == quote:
                # doubled single quote escapes itself
                if quote == "'" and i + 1 < len(line) and line[i + 1] == "'":
                    out.append(line[i + 1])
                    i += 2
                    continue
                quote = None
        else:
            if ch in "\"'":
                quote = ch
                out.append(ch)
            elif ch == "#" and (i == 0 or line[i - 1] in " \t"):
                break
            else:
                out.append(ch)
        i += 1
    return "".join(out)


def _unquote(text: str) -> str:
    text = text.strip()
    if len(text) >= 2 and text[0] == text[-1] == '"':
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return text[1:-1]
    if len(text) >= 2 and text[0] == text[-1] == "'":
        return text[1:-1].replace("''", "'")
    return text


def parse_scalar(text: str) -> Any:
    text = text.strip()
    if text == "":
        return None
    if text in ("[]", "{}"):
        return [] if text == "[]" else {}
    if text[0] in "\"'":
        return _unquote(text)
    low = text.lower()
    if low in _NULL:
        return None
    if low in _TRUE:
        return True
    if low in _FALSE:
        return False
    if re.fullmatch(r"[-+]?\d+", text):
        try:
            return int(text)
        except ValueError:  # pragma: no cover - defensive
            return text
    if re.fullmatch(r"[-+]?(\d+\.\d*|\.\d+|\d+)([eE][-+]?\d+)?", text):
        try:
            return float(text)
        except ValueError:  # pragma: no cover - defensive
            return text
    return text


def _tokenize_yaml(text: str) -> list[tuple[int, str, int]]:
    tokens: list[tuple[int, str, int]] = []
    for lineno, raw in enumerate(text.splitlines(), start=1):
        if "\t" in raw[: len(raw) - len(raw.lstrip())]:
            raise YamlSubsetError(f"line {lineno}: tabs are not valid YAML indentation")
        stripped = _strip_comment(raw).rstrip()
        if not stripped.strip():
            continue
        content = stripped.lstrip(" ")
        indent = len(stripped) - len(content)
        if content in ("---", "..."):
            continue
        tokens.append((indent, content, lineno))
    return tokens


def _split_key(content: str, lineno: int) -> tuple[str, str]:
    quote = None
    for i, ch in enumerate(content):
        if quote:
            if ch == quote:
                quote = None
            continue
        if ch in "\"'":
            quote = ch
        elif ch == ":" and (i + 1 == len(content) or content[i + 1] in " \t"):
            return _unquote(content[:i]), content[i + 1 :].strip()
    raise YamlSubsetError(f"line {lineno}: expected 'key: value' mapping entry")


def _parse_block(tokens, idx, indent):
    if idx >= len(tokens):
        return None, idx
    if tokens[idx][0] != indent:
        raise YamlSubsetError(
            f"line {tokens[idx][2]}: unexpected indentation {tokens[idx][0]} (expected {indent})"
        )
    if tokens[idx][1].startswith("- ") or tokens[idx][1] == "-":
        return _parse_sequence(tokens, idx, indent)
    return _parse_mapping(tokens, idx, indent)


def _parse_sequence(tokens, idx, indent):
    items = []
    while idx < len(tokens) and tokens[idx][0] == indent and (
        tokens[idx][1].startswith("- ") or tokens[idx][1] == "-"
    ):
        _, content, lineno = tokens[idx]
        rest = content[1:].strip()
        idx += 1
        if not rest:
            if idx < len(tokens) and tokens[idx][0] > indent:
                value, idx = _parse_block(tokens, idx, tokens[idx][0])
            else:
                value = None
            items.append(value)
            continue
        # "- key: value" begins an inline mapping item
        if re.match(r"^[^\"']*:(\s|$)", rest) and not rest.startswith(("[", "{")):
            key, val = _split_key(rest, lineno)
            item: dict[str, Any] = {}
            item[key] = parse_scalar(val) if val else None
            # continue mapping at deeper indentation
            if idx < len(tokens) and tokens[idx][0] > indent:
                child_indent = tokens[idx][0]
                extra, idx = _parse_mapping(tokens, idx, child_indent)
                for k, v in extra.items():
                    if k in item and item[k] is None:
                        item[k] = v
                    else:
                        item[k] = v
            items.append(item)
        else:
            items.append(parse_scalar(rest))
    return items, idx


def _parse_mapping(tokens, idx, indent):
    mapping: dict[str, Any] = {}
    while idx < len(tokens) and tokens[idx][0] == indent:
        _, content, lineno = tokens[idx]
        if content.startswith("- "):
            raise YamlSubsetError(f"line {lineno}: sequence item inside a mapping block")
        key, rest = _split_key(content, lineno)
        idx += 1
        if rest:
            if rest in ("|", ">", "|-", ">-"):
                raise YamlSubsetError(
                    f"line {lineno}: block scalars ('|' / '>') are not supported by the "
                    "built-in YAML subset; use JSON or install PyYAML"
                )
            if rest.startswith(("[", "{")) and rest not in ("[]", "{}"):
                raise YamlSubsetError(
                    f"line {lineno}: flow collections with content are not supported; "
                    "use block syntax, JSON, or install PyYAML"
                )
            mapping[key] = parse_scalar(rest)
        else:
            if idx < len(tokens) and tokens[idx][0] > indent:
                mapping[key], idx = _parse_block(tokens, idx, tokens[idx][0])
            elif (
                idx < len(tokens)
                and tokens[idx][0] == indent
                and tokens[idx][1].startswith("- ")
            ):
                # YAML allows a sequence at the same indent as its parent key
                mapping[key], idx = _parse_sequence(tokens, idx, indent)
            else:
                mapping[key] = None
    return mapping, idx


def parse_yaml_subset(text: str) -> Any:
    tokens = _tokenize_yaml(text)
    if not tokens:
        return None
    value, idx = _parse_block(tokens, 0, tokens[0][0])
    if idx != len(tokens):
        raise YamlSubsetError(
            f"line {tokens[idx][2]}: could not parse remainder of document"
        )
    return value


def _pyyaml_available() -> bool:
    if os.environ.get("ASDI_NO_PYYAML"):
        return False
    try:
        import yaml  # noqa: F401
    except Exception:  # pragma: no cover - depends on environment
        return False
    return True


def loads_yaml(text: str) -> Any:
    if _pyyaml_available():
        import yaml

        class _NoTimestampLoader(yaml.SafeLoader):
            pass

        # Keep ISO dates as strings so profiles and DNA round-trip exactly.
        _NoTimestampLoader.yaml_implicit_resolvers = {
            key: [(tag, regex) for tag, regex in resolvers if tag != "tag:yaml.org,2002:timestamp"]
            for key, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
        }
        try:
            return yaml.load(text, Loader=_NoTimestampLoader)
        except yaml.YAMLError:
            # fall through to the subset parser for a clearer error message
            pass
    return parse_yaml_subset(text)


def _yaml_scalar(value: Any) -> str:
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
            return json.dumps(str(value))
        return repr(value) if isinstance(value, float) else str(value)
    text = str(value)
    if text == "":
        return '""'
    needs_quotes = (
        text.strip() != text
        or text.lower() in _TRUE | _FALSE | _NULL
        or text[0] in "-?:,[]{}#&*!|>'\"%@`"
        or ": " in text
        or " #" in text
        or "\n" in text
        or text.endswith(":")
    )
    if needs_quotes or re.fullmatch(r"[-+]?(\d+\.\d*|\.\d+|\d+)([eE][-+]?\d+)?", text):
        return json.dumps(text)
    return text


def dumps_yaml(value: Any, indent: int = 0) -> str:
    pad = " " * indent
    if isinstance(value, dict):
        if not value:
            return pad + "{}"
        lines = []
        for key, item in value.items():
            key_text = _yaml_scalar(str(key))
            if isinstance(item, dict) and item:
                lines.append(f"{pad}{key_text}:")
                lines.append(dumps_yaml(item, indent + 2))
            elif isinstance(item, list) and item:
                lines.append(f"{pad}{key_text}:")
                lines.append(dumps_yaml(item, indent + 2))
            else:
                lines.append(f"{pad}{key_text}: {_yaml_scalar(item) if not isinstance(item, (dict, list)) else ('{}' if isinstance(item, dict) else '[]')}")
        return "\n".join(lines)
    if isinstance(value, list):
        if not value:
            return pad + "[]"
        lines = []
        for item in value:
            if isinstance(item, dict) and item:
                body = dumps_yaml(item, indent + 2)
                first, *rest = body.splitlines()
                lines.append(f"{pad}- {first.lstrip()}")
                lines.extend(rest)
            elif isinstance(item, list) and item:
                body = dumps_yaml(item, indent + 2)
                first, *rest = body.splitlines()
                lines.append(f"{pad}- {first.lstrip()}")
                lines.extend(rest)
            else:
                lines.append(f"{pad}- {_yaml_scalar(item) if not isinstance(item, (dict, list)) else ('{}' if isinstance(item, dict) else '[]')}")
        return "\n".join(lines)
    return pad + _yaml_scalar(value)


# --------------------------------------------------------------------------
# Data I/O
# --------------------------------------------------------------------------

def load_data(path: Path) -> Any:
    text = Path(path).read_text(encoding="utf-8")
    if Path(path).suffix.lower() in (".yaml", ".yml"):
        return loads_yaml(text)
    return json.loads(text)


def dump_data(path: Path, data: Any, fmt: str | None = None) -> Path:
    path = Path(path)
    fmt = (fmt or path.suffix.lstrip(".") or "json").lower()
    path.parent.mkdir(parents=True, exist_ok=True)
    if fmt in ("yaml", "yml"):
        text = dumps_yaml(data) + "\n"
    elif fmt == "json":
        text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    else:
        raise ValueError(f"unsupported output format: {fmt}")
    _atomic_write(path, text)
    return path


def _atomic_write(path: Path, text: str) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".asdi-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def content_hash(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def slugify(text: str, max_length: int = 64) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")
    slug = re.sub(r"-{2,}", "-", slug)
    return slug[:max_length].strip("-") or "entry"


def now_iso() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


# --------------------------------------------------------------------------
# Path safety
# --------------------------------------------------------------------------

class PathSafetyError(ValueError):
    """Raised when a path escapes its declared root or targets a symlink."""


def safe_join(root: Path, relative: str) -> Path:
    """Join *relative* under *root*, rejecting traversal and absolute paths."""
    if not isinstance(relative, str) or not relative.strip():
        raise PathSafetyError("empty path")
    rel = relative.replace("\\", "/")
    if rel.startswith("/") or re.match(r"^[A-Za-z]:", rel):
        raise PathSafetyError(f"absolute paths are not allowed: {relative}")
    parts = [p for p in rel.split("/") if p not in ("", ".")]
    if any(p == ".." for p in parts):
        raise PathSafetyError(f"path traversal is not allowed: {relative}")
    root = Path(root).resolve()
    target = (root / Path(*parts)).resolve()
    if target != root and root not in target.parents:
        raise PathSafetyError(f"path escapes root: {relative}")
    return target


def safe_read_text(path: Path, max_bytes: int = 2_000_000) -> str:
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(path)
    size = path.stat().st_size
    if size > max_bytes:
        raise ValueError(f"file too large to inspect safely ({size} bytes): {path}")
    data = path.read_bytes()
    if b"\x00" in data[:4096]:
        raise ValueError(f"binary file cannot be read as text: {path}")
    return data.decode("utf-8", errors="replace")


# --------------------------------------------------------------------------
# Colour maths (WCAG 2.x)
# --------------------------------------------------------------------------

_NAMED = {
    "black": "#000000",
    "white": "#ffffff",
    "red": "#ff0000",
    "green": "#008000",
    "blue": "#0000ff",
    "gray": "#808080",
    "grey": "#808080",
}


def parse_color(value: str) -> tuple[int, int, int]:
    """Parse #rgb, #rrggbb, rgb()/rgba(), or a few CSS named colours."""
    if not isinstance(value, str):
        raise ValueError(f"not a colour: {value!r}")
    text = value.strip().lower()
    text = _NAMED.get(text, text)
    match = re.fullmatch(r"#([0-9a-f]{3})", text)
    if match:
        return tuple(int(c * 2, 16) for c in match.group(1))  # type: ignore[return-value]
    match = re.fullmatch(r"#([0-9a-f]{6})([0-9a-f]{2})?", text)
    if match:
        h = match.group(1)
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    match = re.fullmatch(
        r"rgba?\(\s*(\d{1,3})\s*[,\s]\s*(\d{1,3})\s*[,\s]\s*(\d{1,3})\s*(?:[,/]\s*[\d.]+%?\s*)?\)",
        text,
    )
    if match:
        rgb = tuple(int(match.group(i)) for i in (1, 2, 3))
        if all(0 <= c <= 255 for c in rgb):
            return rgb  # type: ignore[return-value]
    raise ValueError(f"unsupported colour format: {value!r}")


def relative_luminance(rgb: tuple[int, int, int]) -> float:
    def channel(c: int) -> float:
        s = c / 255.0
        return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4

    r, g, b = (channel(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(fg: str, bg: str) -> float:
    l1 = relative_luminance(parse_color(fg))
    l2 = relative_luminance(parse_color(bg))
    lighter, darker = max(l1, l2), min(l1, l2)
    return round((lighter + 0.05) / (darker + 0.05), 2)


def wcag_pass(fg: str, bg: str, large_text: bool = False) -> tuple[bool, float]:
    ratio = contrast_ratio(fg, bg)
    threshold = 3.0 if large_text else 4.5
    return ratio >= threshold, ratio
