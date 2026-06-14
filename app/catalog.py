"""Product catalog and deterministic per-store product assignment.

The catalog (``data/products.json``) is a small, read-only menu shared by every
store. Each store is assigned 20-25 of those products, chosen deterministically
from a seed of its ``store_id`` so the same store always returns the same menu
without persisting a large per-store mapping.
"""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Final

# A product as stored in the catalog file.
Product = dict[str, str]

DATA_DIR: Final[Path] = Path(__file__).resolve().parent / "data"
PRODUCTS_FILE: Final[Path] = DATA_DIR / "products.json"

MIN_PRODUCTS_PER_STORE: Final[int] = 20
MAX_PRODUCTS_PER_STORE: Final[int] = 25


def _load_catalog(path: Path = PRODUCTS_FILE) -> list[Product]:
    """Load the product catalog from disk."""
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


# Loaded once at import (Lambda init phase) and reused across warm invocations.
CATALOG: Final[list[Product]] = _load_catalog()
CATALOG_BY_ID: Final[dict[str, Product]] = {p["product_id"]: p for p in CATALOG}


def get_product(product_id: str) -> Product | None:
    """Return the catalog product for ``product_id`` or ``None`` if unknown."""
    return CATALOG_BY_ID.get(product_id)


def assign_products(store_id: str) -> list[Product]:
    """Return the deterministic 20-25 product selection for a store.

    Seeding :class:`random.Random` with ``store_id`` makes the selection stable
    across calls and processes for the same store.
    """
    rng = random.Random(store_id)
    count = rng.randint(MIN_PRODUCTS_PER_STORE, MAX_PRODUCTS_PER_STORE)
    count = min(count, len(CATALOG))
    selected = rng.sample(CATALOG, count)
    return [dict(product) for product in selected]
