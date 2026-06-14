"""Tests for the S3-backed orders store."""

import json

import pytest

from app import orders_store


def test_read_orders_empty_when_no_object(s3_bucket):
    assert orders_store.read_orders() == []


def test_append_then_read_single_order(s3_bucket):
    orders_store.append_order({"order_id": "ABC", "order_total": 1.0})
    stored = orders_store.read_orders()
    assert stored == [{"order_id": "ABC", "order_total": 1.0}]


def test_append_accumulates_orders(s3_bucket):
    orders_store.append_order({"order_id": "A"})
    orders_store.append_order({"order_id": "B"})
    stored = orders_store.read_orders()
    assert [o["order_id"] for o in stored] == ["A", "B"]


def test_read_orders_handles_empty_body(s3_bucket):
    s3_bucket.put_object(Bucket="test-orders-bucket", Key="orders.json", Body=b"")
    assert orders_store.read_orders() == []


def test_stored_object_is_valid_json(s3_bucket):
    orders_store.append_order({"order_id": "X"})
    body = s3_bucket.get_object(Bucket="test-orders-bucket", Key="orders.json")["Body"].read()
    assert json.loads(body) == [{"order_id": "X"}]


def test_missing_bucket_env_raises(monkeypatch):
    monkeypatch.delenv("ORDERS_BUCKET", raising=False)
    with pytest.raises(RuntimeError):
        orders_store.read_orders()
