"""Shared pytest fixtures.

Sets up environment variables and a moto-backed S3 bucket so the orders store
can be exercised without touching real AWS.
"""

import os
import sys
from pathlib import Path

import boto3
import pytest
from moto import mock_aws

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

TEST_BUCKET = "test-orders-bucket"
TEST_KEY = "orders.json"


@pytest.fixture
def s3_bucket(monkeypatch):
    """Provide a mocked S3 bucket and wire the orders-store env vars to it."""
    monkeypatch.setenv("ORDERS_BUCKET", TEST_BUCKET)
    monkeypatch.setenv("ORDERS_KEY", TEST_KEY)
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    with mock_aws():
        client = boto3.client("s3", region_name="us-east-1")
        client.create_bucket(Bucket=TEST_BUCKET)
        yield client
