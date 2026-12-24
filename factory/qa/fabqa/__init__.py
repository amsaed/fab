"""fabqa — 34 automated checks for Fab-ready product packages."""

from .model import Context, Issue, Report, Rule, RuleResult, Severity
from .runner import load_context, run

__version__ = "1.0.0"
__all__ = [
    "Context",
    "Issue",
    "Report",
    "Rule",
    "RuleResult",
    "Severity",
    "load_context",
    "run",
    "__version__",
]
