"""Tests for the MCP server tools."""

import pytest

from app import catalog, orders_store, server


@pytest.fixture
def known_store_id():
    return next(iter(server.STORE_INDEX))


# --------------------------------------------------------------------------
# get_store_products
# --------------------------------------------------------------------------
def test_get_store_products_shape(known_store_id):
    result = server.get_store_products(known_store_id)
    assert set(result) == {
        "storeId", "name", "address", "countryCode",
        "city", "zipcode", "contact", "products",
    }
    assert result["storeId"] == known_store_id
    assert 20 <= len(result["products"]) <= 25


def test_get_store_products_product_fields(known_store_id):
    product = server.get_store_products(known_store_id)["products"][0]
    assert set(product) >= {"product_id", "product_name", "product_price", "image_url"}


def test_get_store_products_unknown_store():
    with pytest.raises(ValueError, match="Unknown store_id"):
        server.get_store_products("does-not-exist")


# --------------------------------------------------------------------------
# create_order
# --------------------------------------------------------------------------
def test_create_order_computes_total(known_store_id, s3_bucket):
    items = [server.OrderItem(product_id="P001", quantity=2)]
    unit = float(catalog.get_product("P001")["product_price"])
    result = server.create_order(known_store_id, items)
    assert result["order_total"] == round(unit * 2, 2)
    assert len(result["order_id"]) == server.ORDER_ID_LENGTH
    assert result["order_id"].isalnum()


def test_create_order_uses_catalog_price_not_client_price(known_store_id, s3_bucket):
    # Client lies about the price; the catalog price must win.
    items = [server.OrderItem(product_id="P001", quantity=1, product_price=0.01)]
    unit = float(catalog.get_product("P001")["product_price"])
    result = server.create_order(known_store_id, items)
    assert result["order_total"] == round(unit, 2)


def test_create_order_multiple_items(known_store_id, s3_bucket):
    items = [
        server.OrderItem(product_id="P001", quantity=1),
        server.OrderItem(product_id="P022", quantity=3),
    ]
    expected = round(
        float(catalog.get_product("P001")["product_price"]) * 1
        + float(catalog.get_product("P022")["product_price"]) * 3,
        2,
    )
    assert server.create_order(known_store_id, items)["order_total"] == expected


def test_create_order_persists_to_s3(known_store_id, s3_bucket):
    items = [server.OrderItem(product_id="P001", quantity=1)]
    result = server.create_order(known_store_id, items)
    stored = orders_store.read_orders()
    assert len(stored) == 1
    assert stored[0]["order_id"] == result["order_id"]
    assert stored[0]["store_id"] == known_store_id
    assert "order_date" in stored[0]
    assert stored[0]["products"][0]["product_id"] == "P001"


def test_create_order_unknown_store(s3_bucket):
    items = [server.OrderItem(product_id="P001", quantity=1)]
    with pytest.raises(ValueError, match="Unknown store_id"):
        server.create_order("nope", items)


def test_create_order_empty_products(known_store_id, s3_bucket):
    with pytest.raises(ValueError, match="at least one product"):
        server.create_order(known_store_id, [])


def test_create_order_unknown_product(known_store_id, s3_bucket):
    items = [server.OrderItem(product_id="ZZZ", quantity=1)]
    with pytest.raises(ValueError, match="Unknown product_id"):
        server.create_order(known_store_id, items)


def test_create_order_rejects_non_positive_quantity():
    with pytest.raises(ValueError):
        server.OrderItem(product_id="P001", quantity=0)


def test_order_ids_are_unique(known_store_id, s3_bucket):
    items = [server.OrderItem(product_id="P001", quantity=1)]
    ids = {server.create_order(known_store_id, items)["order_id"] for _ in range(20)}
    assert len(ids) == 20
