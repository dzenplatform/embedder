.DEFAULT_GOAL := run

.PHONY: setup run test

setup:
	python3.12 -m venv venv
	venv/bin/pip install --upgrade pip
	venv/bin/pip install -e '.[test]'

run:
	test -f config.env
	set -a; . ./config.env; set +a; venv/bin/dzen-embedder-serve

test:
	PYTHONPATH=. venv/bin/pytest -q
