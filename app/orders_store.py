"""Persistence for orders, backed by a single ``orders.json`` object in S3.

Lambda's bundled filesystem is read-only and ``/tmp`` is ephemeral, so orders
are stored in S3 instead. Each ``append_order`` call performs a
read-modify-write on the JSON array object.

Known limitation: read-modify-write is not safe under concurrent invocations
(a lost-update race). See the README "Hardening" section for mitigations
(conditional writes with ETag, or migrating to DynamoDB).
"""

from __future__ import annotations

import json
import os
from typing import Any

import boto3
from botocore.exceptions import ClientError

Order = dict[str, Any]

ORDERS_BUCKET_ENV = "ORDERS_BUCKET"
ORDERS_KEY_ENV = "ORDERS_KEY"
DEFAULT_ORDERS_KEY = "orders.json"


def _bucket() -> str:
    bucket = os.environ.get(ORDERS_BUCKET_ENV)
    if not bucket:
        raise RuntimeError(f"{ORDERS_BUCKET_ENV} environment variable is not set")
    return bucket


def _key() -> str:
    return os.environ.get(ORDERS_KEY_ENV, DEFAULT_ORDERS_KEY)


def _client() -> Any:
    """Create an S3 client (kept as a function so tests can patch boto3)."""
    return boto3.client("s3")


def read_orders() -> list[Order]:
    """Return all stored orders, or an empty list if none exist yet."""
    try:
        response = _client().get_object(Bucket=_bucket(), Key=_key())
    except ClientError as error:
        if error.response.get("Error", {}).get("Code") in {"NoSuchKey", "404"}:
            return []
        raise
    body = response["Body"].read().decode("utf-8").strip()
    return json.loads(body) if body else []


def append_order(order: Order) -> None:
    """Append a single order to the stored ``orders.json`` array."""
    orders = read_orders()
    orders.append(order)
    _client().put_object(
        Bucket=_bucket(),
        Key=_key(),
        Body=json.dumps(orders, ensure_ascii=False, indent=2).encode("utf-8"),
        ContentType="application/json",
    )
