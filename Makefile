.PHONY: help data test build clean deploy destroy run

PYTHON ?= python3
BUILD_DIR ?= build

help:
	@echo "Targets:"
	@echo "  data     Build app/data/stores.json from assets.json"
	@echo "  test     Run pytest with coverage"
	@echo "  build    Assemble the Lambda deployment package into $(BUILD_DIR)/"
	@echo "  deploy   terraform init + apply (requires AWS creds)"
	@echo "  destroy  terraform destroy"
	@echo "  run      Run the MCP server locally over Streamable HTTP"
	@echo "  clean    Remove build artifacts"

data:
	$(PYTHON) scripts/build_store_db.py

test:
	$(PYTHON) -m pytest

# Target platform for the Lambda runtime (Amazon Linux, x86_64, Python 3.13).
LAMBDA_PY_VERSION ?= 3.13
LAMBDA_PLATFORM   ?= manylinux2014_x86_64

# Assemble code + data + vendored deps under $(BUILD_DIR)/ for Terraform to zip.
# Dependencies are installed as Linux wheels so the package runs on Lambda
# regardless of the host OS (don't ship native macOS/Windows binaries).
build: data
	rm -rf $(BUILD_DIR)
	mkdir -p $(BUILD_DIR)/app
	cp -r app/*.py app/data app/run.sh $(BUILD_DIR)/app/
	chmod +x $(BUILD_DIR)/app/run.sh
	cp app/run.sh $(BUILD_DIR)/run.sh
	chmod +x $(BUILD_DIR)/run.sh
	$(PYTHON) -m pip install -r app/requirements.txt --target $(BUILD_DIR) \
		--platform $(LAMBDA_PLATFORM) --python-version $(LAMBDA_PY_VERSION) \
		--only-binary=:all: --implementation cp --quiet
	@echo "Build assembled in $(BUILD_DIR)/"

deploy: build
	cd infra && terraform init && terraform apply

destroy:
	cd infra && terraform destroy

run: data
	$(PYTHON) -m uvicorn app.server:app --host 0.0.0.0 --port 8080

clean:
	rm -rf $(BUILD_DIR) infra/lambda_package.zip .pytest_cache .coverage
