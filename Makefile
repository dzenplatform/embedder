.DEFAULT_GOAL := run

.PHONY: setup run test clean help

PYTHON_VERSION ?= 3.12
export UV_PROJECT_ENVIRONMENT = venv
SH = . venv/bin/activate &&

venv/bin/activate:
	uv venv venv --python=$(PYTHON_VERSION)

setup: venv/bin/activate ## install dependencies for the configured device
	./scripts/setup-python.sh

run: ## start the prepared service locally
	@model_dir=$$($(SH) python -c 'from embedder.config import Settings; print(Settings.load().model_dir)'); \
	if [ ! -f "$$model_dir/modules.json" ]; then \
		echo "Embedding model is missing; run: make setup"; \
		exit 1; \
	fi; \
	$(SH) dzen-embedder-serve

test: venv/bin/activate ## run tests without downloading the model
	./scripts/setup-python.sh --skip-model
	$(SH) pytest -q

clean: ## remove local Python environment and test artifacts
	@rm -rf venv .pytest_cache .coverage htmlcov
	@find . -type d -name '__pycache__' -prune -exec rm -rf {} +
	@find . -type f -name '*.pyc' -delete

help: ## display this help message
	@echo "Please use \`make <target>' where <target> is one of"
	@grep '^[a-zA-Z]' $(MAKEFILE_LIST) | sort | awk -F ':.*?## ' 'NF==2 {printf "\033[36m  %-25s\033[0m %s\n", $$1, $$2}'
