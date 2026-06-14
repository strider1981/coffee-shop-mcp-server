"""Tests for the store-database build script."""

import json

from scripts import build_store_db


def test_flatten_store_full_record():
    raw = {
        "storeId": "42",
        "name": "Test Cafe",
        "address": {
            "lines": ["1 High St", "Floor 2"],
            "countryCode": "GB",
            "city": "London",
            "zipcode": "E1 6AN",
        },
        "contact": {"phone": "+44 123", "website": "https://x"},
    }
    assert build_store_db.flatten_store(raw) == {
        "storeId": "42",
        "name": "Test Cafe",
        "address": "1 High St, Floor 2",
        "countryCode": "GB",
        "city": "London",
        "zipcode": "E1 6AN",
        "contact": "+44 123",
    }


def test_flatten_store_handles_nulls():
    raw = {
        "storeId": "7",
        "name": "Sparse",
        "address": {"lines": None, "countryCode": "IN", "city": None, "zipcode": None},
        "contact": {},
    }
    flat = build_store_db.flatten_store(raw)
    assert flat["address"] == ""
    assert flat["city"] == ""
    assert flat["zipcode"] == ""
    assert flat["contact"] == ""
    assert flat["countryCode"] == "IN"


def test_flatten_store_missing_objects():
    flat = build_store_db.flatten_store({"storeId": "1", "name": "X"})
    assert flat["address"] == ""
    assert flat["contact"] == ""


def test_india_is_included():
    assert "IN" in build_store_db.INCLUDED_CODES


def test_us_is_excluded():
    assert "US" not in build_store_db.INCLUDED_CODES


def test_build_filters_to_included_countries(tmp_path):
    source = tmp_path / "src.json"
    output = tmp_path / "out.json"
    source.write_text(
        json.dumps(
            {
                "stores": [
                    {"storeId": "1", "name": "EU", "address": {"countryCode": "FR"}},
                    {"storeId": "2", "name": "IN", "address": {"countryCode": "IN"}},
                    {"storeId": "3", "name": "US", "address": {"countryCode": "US"}},
                    {"storeId": "4", "name": "None", "address": {"countryCode": None}},
                ]
            }
        )
    )
    count = build_store_db.build(source=source, output=output)
    assert count == 2
    written = json.loads(output.read_text())
    assert {s["storeId"] for s in written} == {"1", "2"}
