# Coffee Shop MCP Server

A [Model Context Protocol](https://modelcontextprotocol.io) server that exposes
a coffee-shop catalog and ordering API, deployable as an AWS serverless Lambda
function (Streamable HTTP transport, `us-east-1`).

## Tools

| Tool | Input | Output |
|---|---|---|
| `get_store_products` | `store_id: string` | Store details + its product list (20–25 items) |
| `create_order` | `store_id: string`, `products: [{product_id, quantity, product_price?}]` | `{order_id, order_total}` |

`get_store_products` response shape:

```json
{
  "storeId": "1005156",
  "name": "Newmarket - A14 South",
  "address": "Newmarket South, A14 Service Area South, Newmarket Heath",
  "countryCode": "GB",
  "city": "Newmarket",
  "zipcode": "CB8 0XG",
  "contact": "+44 1638 358390",
  "products": [
    {"product_id": "P001", "product_name": "Caffè Latte", "product_price": "4.45", "image_url": "https://..."}
  ]
}
```

## Data model

- **Store database** (`app/data/stores.json`) — generated from `assets.json` by
  `scripts/build_store_db.py`, filtered to **Europe + India** (~3,311 stores).
  Read-only; bundled in the deployment package and indexed by `storeId` at import.
- **Product catalog** (`app/data/products.json`) — 30 popular Starbucks items
  (beverages + snacks) with `product_id`, `product_name`, `product_price`
  (USD), and `image_url`. Read-only; bundled.
- **Per-store products** — each store's 20–25 products are derived
  *deterministically* from a seed of its `store_id` at request time, so the same
  store always returns the same menu without storing a large mapping.
- **Orders** (`orders.json`) — persisted to **S3** (Lambda's bundled filesystem
  is read-only). Each `create_order` does a read-modify-write of the JSON array.
  Order shape:

  ```json
  {
    "order_id": "A1B2C3D4E5",
    "order_date": "2026-06-14T10:30:00+00:00",
    "order_total": 13.35,
    "store_id": "1005156",
    "products": [{"product_id": "P001", "quantity": 3, "product_price": 4.45}]
  }
  ```

> **Note on `product_price`:** the catalog price is authoritative. Any
> client-supplied `product_price` in `create_order` is ignored when computing
> the total, to prevent price tampering.

## Storage layout (deployment)

| Data | Where | Why |
|---|---|---|
| Store DB + catalog | Bundled in the Lambda package | Read-only, small, zero per-request latency |
| Orders | S3 bucket | Mutable; Lambda filesystem is read-only and `/tmp` is ephemeral |

## Architecture

```
MCP client → API Gateway (HTTP API, ANY /mcp)
           → Lambda (Lambda Web Adapter → uvicorn → FastMCP, stateless Streamable HTTP)
           → reads bundled stores.json + products.json
           → reads/writes orders.json in S3
```

## Local development

```bash
pip install -r app/requirements.txt boto3       # boto3 for the orders store
make data                                        # build app/data/stores.json
make test                                        # pytest + coverage (≥80%)

# Run the server locally over Streamable HTTP (needs S3 creds + ORDERS_BUCKET to place orders):
export ORDERS_BUCKET=my-bucket ORDERS_KEY=orders.json
make run                                          # serves http://localhost:8080/mcp
```

Connect with the [MCP Inspector](https://github.com/modelcontextprotocol/inspector)
or any MCP client pointed at `http://localhost:8080/mcp`.

## Deploy to AWS (us-east-1)

Requires AWS credentials and Terraform ≥ 1.5.

```bash
make build                  # assemble code + data + deps into build/
cd infra
terraform init
terraform apply             # creates Lambda, API Gateway, S3 bucket, IAM
```

Terraform outputs the public `mcp_endpoint` (`.../mcp`) and the `orders_bucket`.
Update `lambda_web_adapter_layer_arn` in `infra/variables.tf` if the adapter
layer version changes for your region/architecture.

To tear down: `make destroy`.

## Known limitations & hardening

- **Concurrency:** S3 read-modify-write of `orders.json` can lose updates under
  concurrent invocations. Mitigations: conditional `PutObject` with an `If-Match`
  ETag + retry, or migrate orders to **DynamoDB** (one `PutItem` per order).
- **Auth:** the API Gateway route is unauthenticated. Add an IAM/JWT authorizer
  (MCP spec OAuth 2.1) before exposing publicly.
- **Images:** `image_url` values are placeholder images, not licensed assets.

## Project layout

```
app/            FastMCP server, catalog, S3 orders store, data files, run.sh
scripts/        build_store_db.py (assets.json → stores.json)
infra/          Terraform (Lambda, API Gateway, S3, IAM)
tests/          pytest suite (S3 mocked with moto)
```
