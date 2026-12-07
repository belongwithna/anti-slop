"""ASDI — Anti-Slop Design Intelligence toolkit.

A standard-library-only implementation of the machine-checkable parts of the
ASDI skill: knowledge base, Design DNA profiles, reference collections,
anti-slop heuristics, benchmarking, token generation, project profiles,
workflow selection, research logs, and security scanning.

The package never performs network access. Anything that would require a
browser, vision model, or rendered screenshot is explicitly reported as
unavailable rather than simulated.
"""

__version__ = "2.0.0"
SCHEMA_VERSION = "2.0"
