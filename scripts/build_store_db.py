"""Build the store database from ``assets.json``.

Stream-parses the 62 MB ``assets.json`` Starbucks-locator export, keeps only
stores located in Europe or India, flattens each record to the shape the MCP
server serves, and writes ``app/data/stores.json``.

Run from the project root::

    python scripts/build_store_db.py

The source file is large, so parsing is streamed with :mod:`ijson` to keep
memory flat. If ``ijson`` is unavailable the script falls back to
:func:`json.load`.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable

# ISO 3166-1 alpha-2 codes considered "Europe" for this dataset, plus India.
EUROPE_CODES: frozenset[str] = frozenset(
    {
        "AL", "AD", "AT", "BE", "BA", "BG", "HR", "CY", "CZ", "DK", "EE", "FI",
        "FR", "DE", "GR", "HU", "IS", "IE", "IT", "LV", "LI", "LT", "LU", "MT",
        "MC", "ME", "NL", "MK", "NO", "PL", "PT", "RO", "RS", "SK", "SI", "ES",
        "SE", "CH", "UA", "GB", "SM", "VA", "MD", "BY", "RU", "XK", "GI", "JE",
        "GG", "IM", "FO",
    }
)
INCLUDED_CODES: frozenset[str] = EUROPE_CODES | {"IN"}

PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent
SOURCE_FILE: Path = PROJECT_ROOT / "assets.json"
OUTPUT_FILE: Path = PROJECT_ROOT / "app" / "data" / "stores.json"


def _str(value: Any) -> str:
    """Coerce a possibly-``None`` source value to a clean string."""
    return "" if value is None else str(value)


def flatten_store(store: dict[str, Any]) -> dict[str, str]:
    """Flatten a raw source store into the shape served by the MCP server."""
    address = store.get("address") or {}
    contact = store.get("contact") or {}
    lines = address.get("lines") or []
    return {
        "storeId": _str(store.get("storeId")),
        "name": _str(store.get("name")),
        "address": ", ".join(line for line in lines if line),
        "countryCode": _str(address.get("countryCode")),
        "city": _str(address.get("city")),
        "zipcode": _str(address.get("zipcode")),
        "contact": _str(contact.get("phone")),
    }


def _iter_source_stores(source: Path) -> Iterable[dict[str, Any]]:
    """Yield raw store dicts from the source file, streaming when possible."""
    try:
        import ijson  # type: ignore

        with source.open("rb") as handle:
            yield from ijson.items(handle, "stores.item")
    except ModuleNotFoundError:
        with source.open(encoding="utf-8") as handle:
            data = json.load(handle)
        yield from data.get("stores", [])


def build(source: Path = SOURCE_FILE, output: Path = OUTPUT_FILE) -> int:
    """Build the flattened store DB; return the number of stores written."""
    stores: list[dict[str, str]] = [
        flatten_store(store)
        for store in _iter_source_stores(source)
        if ((store.get("address") or {}).get("countryCode")) in INCLUDED_CODES
    ]

    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as handle:
        json.dump(stores, handle, ensure_ascii=False, indent=2)

    return len(stores)


def main() -> None:
    count = build()
    print(f"Wrote {count} stores to {OUTPUT_FILE.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()
