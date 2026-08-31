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

run: setup ## start the service locally
	@if [ ! -f config.env ]; then \
		echo "config.env is missing; run: cp config.example.env config.env"; \
		exit 1; \
	fi
	@set -a; . ./config.env; set +a; $(SH) DZEN_EMBEDDER_DEVICE=$(DEVICE) dzen-embedder-serve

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
