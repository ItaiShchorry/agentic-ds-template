"""{{PROJECT_NAME}} — the library under src/template_pkg/.

Public API: re-export the names users import from here, and nothing else. A name exported
here is a promise (plan/CONVENTIONS.md §Public API).
"""

from template_pkg.contracts import Example, Predictor

__all__ = ["Example", "Predictor"]
