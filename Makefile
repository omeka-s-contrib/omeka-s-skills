# Omeka S Agent Skills: developer commands. Python 3.9+ and the standard library are enough.
PYTHON ?= python3

.PHONY: help validate test lint generate check package
help:
	@echo "make validate   validate every skill and repository rule"
	@echo "make test       run unit tests, eval scenarios and fixtures"
	@echo "make lint       JSON/text hygiene, script and workflow checks"
	@echo "make generate   regenerate the README catalog and docs/sources.md"
	@echo "make check      everything CI runs, offline"
	@echo "make package    build release archives and SHA256SUMS into dist/"

validate:
	$(PYTHON) scripts/validate_skills.py

test:
	$(PYTHON) -m unittest discover -s tests -p 'test_*.py'

lint:
	$(PYTHON) scripts/lint.py

generate:
	$(PYTHON) scripts/generate_readme.py --write
	$(PYTHON) scripts/upstream_check.py render

check: lint validate test
	$(PYTHON) scripts/generate_readme.py --check
	$(PYTHON) scripts/upstream_check.py render --check

package:
	$(PYTHON) scripts/package_skills.py
