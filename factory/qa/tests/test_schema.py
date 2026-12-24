"""product.yaml must satisfy the factory JSON Schema."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[3]
SCHEMA = json.loads((REPO_ROOT / "factory" / "schema" / "product.schema.json").read_text())


def validate(meta: dict) -> None:
    jsonschema = pytest.importorskip("jsonschema")
    jsonschema.validate(instance=meta, schema=SCHEMA)


def test_fixture_meta_valid(release: Path):
    meta = yaml.safe_load((release / "product.yaml").read_text())
    validate(meta)


def test_megaui_baseline_valid():
    meta = yaml.safe_load((REPO_ROOT / "products" / "megaui" / "product.yaml").read_text())
    validate(meta)


def test_all_scaffolded_products_valid():
    products = REPO_ROOT / "products"
    for product_yaml in sorted(products.glob("*/product.yaml")):
        meta = yaml.safe_load(product_yaml.read_text())
        validate(meta)  # raises on violation — message names the file


def test_schema_rejects_bad_slug():
    jsonschema = pytest.importorskip("jsonschema")
    bad = {"slug": "Bad Slug!", "title": "x", "version": 1, "license": "standard",
           "ai_assisted": True, "unity": {"min_version": "2022.3"},
           "artifacts": {"unitypackage": "a_unity_v1.unitypackage",
                         "complete_zip": "a_complete_v1.zip"},
           "claims": {"x": 1}, "themes": ["t"]}
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(instance=bad, schema=SCHEMA)
