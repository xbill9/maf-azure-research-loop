# Microsoft Agent Framework + Azure port of the ADK research -> judge -> course loop.
.PHONY: all help lint unit local down test foundry deploy url destroy clean

all: help

help:
	@echo "make lint      ruff lint and format check (offline)"
	@echo "make unit      offline tests: remote agents, model and search faked (needs pytest)"
	@echo "make foundry   Foundry account, project and the web_search model (needed by local and deploy)"
	@echo "make local     model, agents and UI on this machine; UI at http://localhost:8000"
	@echo "make down      stop the local processes"
	@echo "make test      fail-path check: a judge that always fails, loop stops after 3 rounds"
	@echo "make deploy    everything on Azure Container Apps; prints the public URL"
	@echo "make url       print the public URL"
	@echo "make destroy   delete the resource group and everything in it"
	@echo "make clean     remove logs and caches"

lint:
	ruff check .
	ruff format --check .
	@echo "lint OK"

unit:
	python3 -m pytest -q tests

foundry:
	infra/deploy_foundry.sh

local:
	infra/local.sh up

down:
	infra/local.sh down

test:
	infra/local.sh up stub
	cd agents && JUDGE_URL=http://localhost:8012/ python3 orchestrator.py Curling

deploy: foundry
	infra/deploy_apps.sh

url:
	@. infra/env.sh && echo "https://$$(az containerapp show -g $$RG -n mrl-web --query properties.configuration.ingress.fqdn -o tsv)"

destroy:
	infra/destroy.sh

clean:
	rm -rf .run agents/__pycache__ app/__pycache__ tests/__pycache__ .ruff_cache .pytest_cache
