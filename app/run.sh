#!/bin/bash
# Entrypoint for AWS Lambda Web Adapter.
# The adapter forwards API Gateway requests to this HTTP app on $PORT.
set -euo pipefail
exec python -m uvicorn app.server:app --host 0.0.0.0 --port "${PORT:-8080}"
