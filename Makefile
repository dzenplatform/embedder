.DEFAULT_GOAL := run

.PHONY: setup run run-cpu run-mps run-gpu test clean help

PYTHON_VERSION ?= 3.12
DEVICE ?= cpu
export UV_PROJECT_ENVIRONMENT = venv
SH = . venv/bin/activate &&

venv/bin/activate:
	uv venv venv --python=$(PYTHON_VERSION)

setup: venv/bin/activate ## install local development dependencies
	$(SH) uv sync --extra test --active

.env: .env.example
	cp .env.example .env

run: setup .env ## start the service locally
	@set -a; . ./.env; set +a; \
	if [ ! -f "$$EMBEDDER_MODEL_DIR/modules.json" ]; then \
		echo "Downloading embedding model to $$EMBEDDER_MODEL_DIR..."; \
		$(SH) dzen-embedder-fetch-model --model-id "$$EMBEDDER_MODEL_ID" --model-dir "$$EMBEDDER_MODEL_DIR"; \
	fi; \
	$(SH) EMBEDDER_DEVICE=$(DEVICE) dzen-embedder-serve

run-cpu: ## start locally on CPU
	@$(MAKE) run DEVICE=cpu

run-mps: ## start locally on Apple Silicon MPS
	@$(MAKE) run DEVICE=mps

run-gpu: ## start locally on a CUDA GPU
	@$(MAKE) run DEVICE=cuda

test: setup ## run tests
	$(SH) pytest -q

clean: ## remove local Python environment and test artifacts
	@rm -rf venv .pytest_cache .coverage htmlcov
	@find . -type d -name '__pycache__' -prune -exec rm -rf {} +
	@find . -type f -name '*.pyc' -delete

help: ## display this help message
	@echo "Please use \`make <target>' where <target> is one of"
	@grep '^[a-zA-Z]' $(MAKEFILE_LIST) | sort | awk -F ':.*?## ' 'NF==2 {printf "\033[36m  %-25s\033[0m %s\n", $$1, $$2}'
