"""Coffee Shop MCP server.

Exposes two tools over the MCP Streamable HTTP transport:

* ``get_store_products`` - store details plus its product menu.
* ``create_order`` - compute an order total, persist the order, return its id.

The store database and product catalog are read-only and bundled with the
deployment package; orders are persisted to S3 (see :mod:`orders_store`).
"""

import json
import secrets
import string
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Final

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import BaseModel, Field

from . import catalog, orders_store

DATA_DIR: Final[Path] = Path(__file__).resolve().parent / "data"
STORES_FILE: Final[Path] = DATA_DIR / "stores.json"

ORDER_ID_LENGTH: Final[int] = 10
ORDER_ID_ALPHABET: Final[str] = string.ascii_uppercase + string.digits


def _load_store_index(path: Path = STORES_FILE) -> dict[str, dict[str, str]]:
    """Load stores.json into a ``{storeId: store}`` index (once, at import)."""
    with path.open(encoding="utf-8") as handle:
        stores: list[dict[str, str]] = json.load(handle)
    return {store["storeId"]: store for store in stores}


# Loaded once during the Lambda init phase and reused across warm invocations.
STORE_INDEX: Final[dict[str, dict[str, str]]] = _load_store_index()

# DNS-rebinding protection guards localhost servers from malicious web pages.
# Behind API Gateway the Host header is the gateway domain (not in any allow
# list), so the relevant control here is API-layer auth, not host pinning.
mcp = FastMCP(
    "coffee-shop",
    stateless_http=True,
    transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
)


class OrderItem(BaseModel):
    """A single line item in an order request."""

    product_id: str = Field(description="Catalog product id, e.g. 'P001'")
    quantity: int = Field(gt=0, description="Number of units ordered (> 0)")
    product_price: float | None = Field(
        default=None,
        description="Optional client-supplied unit price; the catalog price is "
        "authoritative and used for the total regardless.",
    )


def _generate_order_id() -> str:
    """Generate a random alphanumeric order id."""
    return "".join(secrets.choice(ORDER_ID_ALPHABET) for _ in range(ORDER_ID_LENGTH))


@mcp.tool()
def get_store_products(store_id: str) -> dict[str, Any]:
    """Look up a single coffee shop and the menu of products it sells.

    Use this tool to (a) retrieve a store's profile (name, full address, city,
    country, postal code, and phone number) and (b) get the catalog of drinks
    and food items currently available at that specific store, including each
    product's id, name, price, and image. This is the tool to call before
    placing an order: it tells you which ``product_id`` values are valid for the
    store and what each item costs.

    Each store offers a curated selection of 20-25 items drawn from the wider
    coffee-shop menu (espresso drinks, brewed coffee, frappuccinos, teas, plus
    pastries and snacks). The selection is stable, so the same store always
    returns the same products.

    When to use:
        - The user asks what a particular store sells, its prices, or its
          contact/address details.
        - You need valid ``product_id`` values and prices to build a
          ``create_order`` request.

    Args:
        store_id: The unique identifier of the store to look up (for example
            "1005156"). Obtain this from a prior store search or from the user.

    Returns:
        A JSON object describing the store and its products::

            {
              "storeId": str,        # the store's unique id
              "name": str,           # store/branch name
              "address": str,        # street address (may be empty)
              "countryCode": str,    # ISO 3166-1 alpha-2, e.g. "GB", "FR", "IN"
              "city": str,           # city (may be empty)
              "zipcode": str,        # postal code (may be empty)
              "contact": str,        # phone number (may be empty)
              "products": [
                {
                  "product_id": str,      # use this when creating an order
                  "product_name": str,    # human-readable item name
                  "product_price": str,   # unit price in USD, e.g. "4.45"
                  "image_url": str        # image of the product
                },
                ...
              ]
            }

        Some address/contact fields may be empty strings when the source data
        is incomplete for that store.

    Raises:
        ValueError: If ``store_id`` does not match any known store.
    """
    store = STORE_INDEX.get(store_id)
    if store is None:
        raise ValueError(f"Unknown store_id: {store_id!r}")

    return {
        "storeId": store["storeId"],
        "name": store["name"],
        "address": store["address"],
        "countryCode": store["countryCode"],
        "city": store["city"],
        "zipcode": store["zipcode"],
        "contact": store["contact"],
        "products": catalog.assign_products(store_id),
    }


@mcp.tool()
def create_order(store_id: str, products: list[OrderItem]) -> dict[str, Any]:
    """Place an order for one or more products at a coffee shop and get its total.

    Use this tool to submit a purchase: given a store and a list of items with
    quantities, it validates the request, computes the total cost, records the
    order, and returns a confirmation with a unique order id and the amount due.
    The order is persisted, so calling this tool actually places the order (it is
    not a price quote or a dry run) - confirm the items and quantities with the
    user before calling it.

    Before calling, use ``get_store_products`` to obtain valid ``product_id``
    values and prices for the chosen ``store_id``; every item ordered must be a
    product the catalog recognizes.

    Pricing: the unit price is always taken from the authoritative catalog. Any
    ``product_price`` you include per item is optional and is ignored when
    computing the total, so you cannot influence the charged amount by sending a
    different price. The returned ``order_total`` is the sum of
    (catalog unit price x quantity) across all items, in USD, rounded to cents.

    When to use:
        - The user has decided what to buy and wants to place/confirm an order.
        - You need an authoritative total for a concrete basket of items.

    Args:
        store_id: The unique identifier of the store the order is placed at
            (the same id used with ``get_store_products``).
        products: The basket - a non-empty list of line items. Each item has:
            - ``product_id`` (str, required): a valid catalog id, e.g. "P001".
            - ``quantity`` (int, required): number of units, must be greater
              than 0.
            - ``product_price`` (float, optional): ignored for the total;
              the catalog price is authoritative.

    Returns:
        A confirmation object::

            {
              "order_id": str,       # unique alphanumeric id for the placed order
              "order_total": float   # total amount due in USD, rounded to cents
            }

    Raises:
        ValueError: If ``store_id`` is unknown, the ``products`` list is empty,
            or any ``product_id`` is not in the catalog. (Quantities of 0 or
            less are rejected before this tool runs, by input validation.)
    """
    if store_id not in STORE_INDEX:
        raise ValueError(f"Unknown store_id: {store_id!r}")
    if not products:
        raise ValueError("Order must contain at least one product")

    order_total = 0.0
    line_items: list[dict[str, Any]] = []
    for item in products:
        product = catalog.get_product(item.product_id)
        if product is None:
            raise ValueError(f"Unknown product_id: {item.product_id!r}")
        unit_price = float(product["product_price"])
        order_total += unit_price * item.quantity
        line_items.append(
            {
                "product_id": item.product_id,
                "quantity": item.quantity,
                "product_price": unit_price,
            }
        )

    order_total = round(order_total, 2)
    order = {
        "order_id": _generate_order_id(),
        "order_date": datetime.now(timezone.utc).isoformat(),
        "order_total": order_total,
        "store_id": store_id,
        "products": line_items,
    }
    orders_store.append_order(order)

    return {"order_id": order["order_id"], "order_total": order_total}


# ASGI app for the Lambda Web Adapter / local uvicorn.
app = mcp.streamable_http_app()


if __name__ == "__main__":
    mcp.run()
