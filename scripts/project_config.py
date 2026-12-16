"""scripts/project_config.py — the few project-specific names the harness scripts need.

`scripts/init_template.py` rewrites `template_pkg` everywhere when a project is created, so
this file normally needs no hand edit. Stdlib only, imports nothing.
"""

from __future__ import annotations

# The import name of the library under src/ (src/<PKG>/).
PKG = "template_pkg"

# Environment variables the hooks honour. Fixed names, so they survive a package rename.
FULL_SUITE_ENV = "PROJECT_FULL_SUITE"  # =1: hooks run the whole suite, no selection
NO_TEST_CACHE_ENV = "PROJECT_NO_TEST_CACHE"  # =1: hooks ignore the pass cache
SUITE_LOCK_HELD_ENV = "PROJECT_SUITE_LOCK_HELD"  # set by the suite lock for its children

# Where the frozen contracts live (plan/RULES.md §2).
CONTRACTS_PREFIX = f"src/{PKG}/contracts/"
