"""Rule execution and context loading."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from .checks import RULES
from .model import Context, Report, RuleResult


def load_context(product_dir: Path | str) -> Context:
    product_dir = Path(product_dir)
    if not product_dir.is_dir():
        raise FileNotFoundError(f"product dir not found: {product_dir}")
    meta_path = product_dir / "product.yaml"
    if not meta_path.exists():
        raise FileNotFoundError(f"missing {meta_path}")
    meta = yaml.safe_load(meta_path.read_text(encoding="utf-8")) or {}
    listing: dict[str, Any] = {}
    listing_path = product_dir / "listing" / "listing.yaml"
    if listing_path.exists():
        listing = yaml.safe_load(listing_path.read_text(encoding="utf-8")) or {}
    return Context(product_dir=product_dir, meta=meta, listing=listing)


def run(product_dir: Path | str) -> Report:
    ctx = load_context(product_dir)
    results: list[RuleResult] = []
    for rule in RULES:
        if not rule.applies(ctx):
            results.append(RuleResult(rule=rule, skipped=True))
            continue
        try:
            issues = rule.fn(ctx)
        except Exception as exc:  # noqa: BLE001 — a crashing rule is a finding
            from .model import Issue, Severity
            issues = [Issue(f"rule crashed: {type(exc).__name__}: {exc}", Severity.ERROR)]
        results.append(RuleResult(rule=rule, issues=list(issues)))
    return Report(product_dir=Path(product_dir), results=results)
