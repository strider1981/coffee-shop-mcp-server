"""Tests for the product catalog and deterministic per-store assignment."""

from app import catalog


def test_catalog_has_30_products():
    assert len(catalog.CATALOG) == 30


def test_every_product_has_mandatory_fields():
    for product in catalog.CATALOG:
        assert product["product_id"]
        assert product["product_name"]
        assert product["product_price"]
        assert product["image_url"]


def test_product_ids_are_unique():
    ids = [p["product_id"] for p in catalog.CATALOG]
    assert len(ids) == len(set(ids))


def test_get_product_known_and_unknown():
    assert catalog.get_product("P001")["product_name"] == "Caffè Latte"
    assert catalog.get_product("NOPE") is None


def test_assignment_count_within_bounds():
    products = catalog.assign_products("store-123")
    assert catalog.MIN_PRODUCTS_PER_STORE <= len(products) <= catalog.MAX_PRODUCTS_PER_STORE


def test_assignment_is_deterministic():
    first = catalog.assign_products("store-abc")
    second = catalog.assign_products("store-abc")
    assert [p["product_id"] for p in first] == [p["product_id"] for p in second]


def test_assignment_differs_across_stores():
    a = [p["product_id"] for p in catalog.assign_products("store-a")]
    b = [p["product_id"] for p in catalog.assign_products("store-z")]
    assert a != b


def test_assignment_returns_copies():
    products = catalog.assign_products("store-1")
    products[0]["product_name"] = "MUTATED"
    # Original catalog entry must be untouched.
    assert all(p["product_name"] != "MUTATED" for p in catalog.CATALOG)
