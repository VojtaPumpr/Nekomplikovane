"""cdc_harness – LLM harness for Clavien–Dindo classification of postoperative complications.

Principle: the LLM reads text and extracts events with verbatim quotes; positions of
quotes are computed by the harness, and the grade is computed by deterministic rules.
"""

HARNESS_VERSION = "0.1.0"
