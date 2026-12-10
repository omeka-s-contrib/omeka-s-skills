# Omeka S Agent Skills: developer commands (the primary developer interface).
#
# Two layers:
#   * core (standard library only, Python 3.8+):  make validate  make test  make lint-policy  make check-core
#   * full (development tools, never needed to install or use a skill):  make lint  make format  make check
# Install the dev tools once:  python -m pip install -r requirements-dev.txt && npm ci
# Tool versions are pinned in requirements-dev.txt, package.json (+ lockfile) and ACTIONLINT_VERSION below.
PYTHON ?= python3
RUFF ?= ruff
SKILLSCHECK ?= skillscheck
SKILLS_REF ?= skills-ref
NPX = npx --no-install
ACTIONLINT_VERSION ?= 1.7.12
ACTIONLINT ?= $(shell command -v actionlint 2>/dev/null)
export PYTHONPATH := scripts:tests

.PHONY: help validate test integration-mutation lint lint-policy lint-python lint-markdown lint-json lint-actions lint-skills \
	format format-python format-markdown format-json generate check check-core package integration agent-evals-validate

help:
	@echo "make validate        skills + repository rules (stdlib), plus skills-ref when installed"
	@echo "make test            unit tests, eval proxies, fixtures"
	@echo "make lint            all linters: policy, Python, Markdown, JSON, workflows, skills (read-only)"
	@echo "make lint-policy     repository workflow policy only (stdlib)"
	@echo "make lint-python     Ruff lint + format check"
	@echo "make lint-markdown   markdownlint-cli2 on every Markdown file"
	@echo "make lint-json       Biome check on JSON/JSONC (vendored schemas excluded)"
	@echo "make lint-actions    actionlint on GitHub workflows"
	@echo "make lint-skills     skillscheck (extra skill checks)"
	@echo "make format          APPLY fixes: Ruff, markdownlint --fix, Biome (never run by CI)"
	@echo "make generate        regenerate README catalog and docs/sources.md"
	@echo "make check           everything CI runs (needs dev tools)"
	@echo "make check-core      stdlib-only subset: lint-policy validate test generated files"
	@echo "make package         build and verify release archives into dist/"
	@echo "make integration     real Omeka S in Docker (opt-in, needs Docker + network)"
	@echo "make integration-mutation  real Infection and StrykerJS on the disposable fixtures (opt-in, Docker, Node.js, network)"

validate:
	$(PYTHON) scripts/validate_skills.py
	@if command -v $(SKILLS_REF) >/dev/null 2>&1; then for d in skills/*/; do $(SKILLS_REF) validate "$$d" || exit 1; done; \
	else echo "skills-ref not installed: reference validation skipped (pip install -r requirements-dev.txt)"; fi

test:
	$(PYTHON) -m unittest discover -s tests -p 'test_*.py'

lint: lint-policy lint-python lint-markdown lint-json lint-actions lint-skills

lint-policy:
	$(PYTHON) scripts/lint.py

lint-python:
	$(RUFF) check .
	$(RUFF) format --check .

lint-markdown:
	$(NPX) markdownlint-cli2

lint-json:
	$(NPX) biome check .

lint-actions:
ifneq ($(ACTIONLINT),)
	$(ACTIONLINT)
else
	docker run --rm -v "$(CURDIR)":/repo -w /repo rhysd/actionlint:$(ACTIONLINT_VERSION)
endif

lint-skills:
	@find skills -name __pycache__ -type d -prune -exec rm -rf {} + 2>/dev/null || true
	$(SKILLSCHECK) skills --check spec,quality,disclosure --strict

format: format-python format-markdown format-json generate

format-python:
	$(RUFF) check --fix .
	$(RUFF) format .

format-markdown:
	$(NPX) markdownlint-cli2 --fix

format-json:
	$(NPX) biome check --write .

generate:
	$(PYTHON) scripts/generate_readme.py --write
	$(PYTHON) scripts/upstream_check.py render

check: lint validate test agent-evals-validate
	$(PYTHON) scripts/generate_readme.py --check
	$(PYTHON) scripts/upstream_check.py render --check

check-core: lint-policy
	$(PYTHON) scripts/validate_skills.py
	$(MAKE) test agent-evals-validate
	$(PYTHON) scripts/generate_readme.py --check
	$(PYTHON) scripts/upstream_check.py render --check

agent-evals-validate:
	$(PYTHON) tests/agent_evals/run_evals.py validate

package:
	$(PYTHON) scripts/package_skills.py
	$(PYTHON) scripts/package_skills.py --verify dist

integration:
	OMEKA_INTEGRATION=1 $(PYTHON) -m unittest tests/integration/test_integration.py -v

integration-mutation:
	MUTATION_INTEGRATION=1 $(PYTHON) -m unittest tests/integration/test_mutation_fixtures.py -v
