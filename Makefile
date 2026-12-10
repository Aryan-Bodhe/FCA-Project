# Running this project without remembering any of it.
#
#   make            what you can do
#   make run        build the frontend and serve the whole app on :8000
#   make dev        backend + Vite with hot reload, for working on it
#   make check      everything CI would run
#
# Nothing here needs the virtualenv activated: every target uses .venv
# explicitly, and creates it if it is missing.

SHELL := /bin/bash
.ONESHELL:
.DEFAULT_GOAL := help

VENV  := .venv
PY    := $(VENV)/bin/python3
PIP   := $(VENV)/bin/pip
PORT  ?= 8000
VITE_PORT ?= 5173

# Sentinels, so install work is not redone on every call. Note that .ONESHELL
# is in effect: every `cd` in a recipe is wrapped in a subshell so it cannot
# leak into the lines that follow it.
PY_STAMP   := $(VENV)/.deps-installed
NPM_STAMP  := frontend/node_modules/.make-installed

# Everything the backend and frontend are built from, so `run` only rebuilds
# the bundle when something it depends on actually changed.
FRONTEND_SRC := $(shell find frontend/src -type f 2>/dev/null) \
                frontend/index.html frontend/package.json \
                frontend/tsconfig.json frontend/vite.config.ts
DIST := frontend/dist/index.html

.PHONY: help install run serve dev build test test-backend test-frontend \
        lint lint-backend lint-frontend check regen clean clean-all

## help: what you can do
help:
	@echo
	@echo "  Concept lattice visualiser"
	@echo
	@sed -n 's/^## //p' $(MAKEFILE_LIST) | awk -F': ' '{printf "  \033[1m%-16s\033[0m %s\n", $$1, $$2}'
	@echo
	@echo "  Variables: PORT=$(PORT) VITE_PORT=$(VITE_PORT)"
	@echo

# ------------------------------------------------------------------ install

## install: create .venv and install Python + npm dependencies
install: $(PY_STAMP) $(NPM_STAMP)

$(VENV):
	@echo "→ creating $(VENV)"
	@python3 -m venv $(VENV)

# Dependency names are read out of pyproject.toml rather than repeated here,
# so there is one list to keep correct. `pip install .` is not an option: the
# pyproject is config only, not a package definition.
$(PY_STAMP): pyproject.toml | $(VENV)
	@echo "→ installing Python dependencies"
	@$(PIP) install --quiet --upgrade pip
	@$(PIP) install --quiet $$($(PY) -c "import tomllib, pathlib; \
	  d = tomllib.loads(pathlib.Path('pyproject.toml').read_text()); \
	  p = d['project']; \
	  print(' '.join(p['dependencies'] + [x for g in p['optional-dependencies'].values() for x in g]))")
	@touch $@

$(NPM_STAMP): frontend/package-lock.json frontend/package.json
	@echo "→ installing npm dependencies"
	@(cd frontend && npm install --silent)
	@touch $@

# -------------------------------------------------------------------- build

## build: build the frontend into frontend/dist
build: $(DIST)

$(DIST): $(NPM_STAMP) $(FRONTEND_SRC)
	@echo "→ building the frontend"
	@(cd frontend && npm run build)

# ---------------------------------------------------------------------- run

## run: build the frontend, then serve everything on PORT (default 8000)
run: install build
	@echo
	@echo "  → http://localhost:$(PORT)"
	@echo
	@$(VENV)/bin/uvicorn api.main:app --app-dir backend --port $(PORT)

## serve: serve without rebuilding the frontend first
serve: $(PY_STAMP)
	@$(VENV)/bin/uvicorn api.main:app --app-dir backend --port $(PORT) --reload

## dev: backend + Vite, both with hot reload
dev: install
	@echo
	@echo "  → http://localhost:$(VITE_PORT)   (Vite proxies /api to :$(PORT))"
	@echo
	$(VENV)/bin/uvicorn api.main:app --app-dir backend --port $(PORT) --reload &
	backend=$$!
	# Kill the backend we started, by pid -- not `kill 0`, which would take
	# out whatever else happens to share this process group.
	trap 'kill $$backend 2>/dev/null' EXIT INT TERM
	# Vite proxies /api to FCA_API_URL; without this, PORT would move the
	# backend and leave the proxy pointing at the old one.
	(cd frontend && FCA_API_URL=http://127.0.0.1:$(PORT) npm run dev -- --port $(VITE_PORT))

# -------------------------------------------------------------------- tests

## test: both test suites
test: test-backend test-frontend

## test-backend: pytest
test-backend: $(PY_STAMP)
	@$(PY) -m pytest

## test-frontend: vitest
test-frontend: $(NPM_STAMP)
	@(cd frontend && npm test)

## lint: ruff and eslint, plus the TypeScript type check
lint: lint-backend lint-frontend

lint-backend: $(PY_STAMP)
	@$(VENV)/bin/ruff check backend

lint-frontend: $(NPM_STAMP)
	@(cd frontend && npm run typecheck && npx eslint src)

## check: lint and test everything, as CI would
check: lint test

# ------------------------------------------------------------- regeneration

## regen: rebuild docs/openapi.json, the TS types and the golden traces
regen: $(PY_STAMP) $(NPM_STAMP)
	@echo "→ docs/openapi.json"
	@$(PY) backend/scripts/export_openapi.py
	@echo "→ frontend/src/api/schema.d.ts"
	@(cd frontend && npm run gen:types --silent)
	@echo "→ docs/examples/*.json"
	@$(PY) backend/scripts/make_example_traces.py
	@echo
	@echo "  Review the diff: these files are committed and tested for staleness."

# ------------------------------------------------------------------ cleanup

## clean: remove caches and the built frontend
clean:
	@$(PY) cleanup.py 2>/dev/null || python3 cleanup.py
	@rm -rf frontend/dist
	@echo "→ cleaned"

## clean-all: also remove .venv and node_modules
clean-all: clean
	@rm -rf $(VENV) frontend/node_modules
	@echo "→ removed $(VENV) and frontend/node_modules"
