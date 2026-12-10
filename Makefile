# Omeka S Agent Skills: developer commands. Python 3.9+ and the standard library are enough.
PYTHON ?= python3

.PHONY: help validate test lint generate check package integration agent-evals-validate
help:
	@echo "make validate   validate every skill and repository rule"
	@echo "make test       run unit tests, eval scenarios and fixtures"
	@echo "make lint       JSON/text hygiene, script and workflow checks"
	@echo "make generate   regenerate the README catalog and docs/sources.md"
	@echo "make check      everything CI runs, offline"
	@echo "make package    build release archives and SHA256SUMS into dist/ and verify them"
	@echo "make integration  real Omeka S in Docker (opt-in, needs Docker + network)"

validate:
	$(PYTHON) scripts/validate_skills.py

test:
	$(PYTHON) -m unittest discover -s tests -p 'test_*.py'

lint:
	$(PYTHON) scripts/lint.py

generate:
	$(PYTHON) scripts/generate_readme.py --write
	$(PYTHON) scripts/upstream_check.py render

check: lint validate test agent-evals-validate
	$(PYTHON) scripts/generate_readme.py --check
	$(PYTHON) scripts/upstream_check.py render --check

agent-evals-validate:
	$(PYTHON) tests/agent_evals/run_evals.py validate

integration:
	OMEKA_INTEGRATION=1 $(PYTHON) -m unittest tests/integration/test_integration.py -v

package:
	$(PYTHON) scripts/package_skills.py
	$(PYTHON) scripts/package_skills.py --verify dist
