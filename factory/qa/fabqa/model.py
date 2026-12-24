"""Core data model for fabqa: rules, issues, context, report."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Callable


class Severity(str, Enum):
    ERROR = "error"
    WARNING = "warning"


@dataclass
class Issue:
    message: str
    severity: Severity = Severity.ERROR
    path: str = ""

    def __str__(self) -> str:
        return self.message


@dataclass
class Rule:
    id: str
    title: str
    group: str
    source: str
    fn: Callable[["Context"], list[Issue]]
    when: Callable[["Context"], bool] | None = None   # profile predicate (None = always)

    def applies(self, ctx: "Context") -> bool:
        return self.when is None or self.when(ctx)


@dataclass
class Context:
    """Everything a rule may inspect for one product."""

    product_dir: Path
    meta: dict[str, Any]
    listing: dict[str, Any]

    # ── derived paths ────────────────────────────────────────────────
    @property
    def slug(self) -> str:
        return str(self.meta.get("slug", ""))

    @property
    def version(self) -> int:
        return int(self.meta.get("version", 0))

    @property
    def dist_dir(self) -> Path:
        return self.product_dir / "dist"

    @property
    def listing_dir(self) -> Path:
        return self.product_dir / "listing"

    @property
    def media_dir(self) -> Path:
        return self.product_dir / "media"

    @property
    def description_path(self) -> Path:
        name = self.listing.get("description_file", "description.md")
        return self.listing_dir / str(name)

    @property
    def description(self) -> str:
        try:
            return self.description_path.read_text(encoding="utf-8")
        except OSError:
            return ""

    @property
    def complete_zip(self) -> Path | None:
        name = (self.meta.get("artifacts") or {}).get("complete_zip")
        return self.dist_dir / str(name) if name else None

    @property
    def unitypackage(self) -> Path | None:
        name = (self.meta.get("artifacts") or {}).get("unitypackage")
        return self.dist_dir / str(name) if name else None

    @property
    def claims(self) -> dict[str, Any]:
        return dict(self.meta.get("claims") or {})

    @property
    def media(self) -> dict[str, Any]:
        return dict((self.listing.get("media") or {}))

    def limit(self, key: str, default: int) -> int:
        return int((self.meta.get("limits") or {}).get(key, default))


@dataclass
class RuleResult:
    rule: Rule
    issues: list[Issue] = field(default_factory=list)
    skipped: bool = False

    @property
    def errors(self) -> list[Issue]:
        return [i for i in self.issues if i.severity is Severity.ERROR]

    @property
    def warnings(self) -> list[Issue]:
        return [i for i in self.issues if i.severity is Severity.WARNING]

    @property
    def status(self) -> str:
        if self.skipped:
            return "skip"
        if self.errors:
            return "fail"
        if self.warnings:
            return "warn"
        return "pass"


@dataclass
class Report:
    product_dir: Path
    results: list[RuleResult]

    @property
    def total(self) -> int:
        return len(self.results)

    @property
    def skipped(self) -> int:
        return sum(1 for r in self.results if r.status == "skip")

    @property
    def applicable(self) -> int:
        return self.total - self.skipped

    @property
    def failed(self) -> int:
        return sum(1 for r in self.results if r.status == "fail")

    @property
    def warned(self) -> int:
        return sum(1 for r in self.results if r.status == "warn")

    @property
    def passed(self) -> int:
        return self.applicable - self.failed

    @property
    def ok(self) -> bool:
        return self.failed == 0

    def format_text(self) -> str:
        icons = {"pass": "✅", "warn": "⚠️ ", "fail": "❌", "skip": "➖"}
        lines = [
            f"fabqa — {self.product_dir}",
            "─" * 72,
        ]
        for r in self.results:
            lines.append(f"{icons[r.status]} {r.rule.id}  [{r.rule.group:<7}] {r.rule.title}"
                         + ("  (not applicable to this profile)" if r.skipped else ""))
            for issue in r.issues:
                mark = "!" if issue.severity is Severity.ERROR else "~"
                lines.append(f"      {mark} {issue.message}")
        lines.append("─" * 72)
        summary = f"FAB QA: {self.passed}/{self.applicable} checks passed"
        if self.skipped:
            summary += f" ({self.skipped} skipped by profile)"
        if self.warned:
            summary += f", {self.warned} warning{'s' if self.warned > 1 else ''}"
        if self.failed:
            summary += f" — {self.failed} FAILED"
        lines.append(("✅ " if self.ok else "❌ ") + summary)
        return "\n".join(lines)

    def to_json(self) -> dict[str, Any]:
        return {
            "product": str(self.product_dir),
            "total": self.total,
            "applicable": self.applicable,
            "skipped": self.skipped,
            "passed": self.passed,
            "failed": self.failed,
            "warnings": self.warned,
            "ok": self.ok,
            "results": [
                {
                    "id": r.rule.id,
                    "title": r.rule.title,
                    "group": r.rule.group,
                    "source": r.rule.source,
                    "status": r.status,
                    "issues": [
                        {"severity": i.severity.value, "message": i.message, "path": i.path}
                        for i in r.issues
                    ],
                }
                for r in self.results
            ],
        }


def slugify(name: str) -> str:
    """Normalize a folder/title into a product slug (Fab-safe)."""
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
