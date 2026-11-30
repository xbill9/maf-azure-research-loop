# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

- `make lint` — `ruff check .` + `ruff format --check .`. No fix target: run `ruff format .` yourself.
- `make unit` — offline pytest suite in `tests/test_*.py` (~3 s). Remote agents, model and search are faked (`FakeAgent` in `tests/conftest.py`, `monkeypatch` on `orchestrator.remote`, `researcher._search`, `main.events`); tests call `asyncio.run`, no pytest-asyncio. One test: `python3 -m pytest -q tests -k <name>`. pytest is not in the Dockerfile; install it into the active `python3`.
- `make test` — live end-to-end fail-path run: starts the agents plus the always-fail stub judge (`tests/fail_judge.py`, port 8012), then `cd agents && JUDGE_URL=http://localhost:8012/ python3 orchestrator.py Curling`. Expect three fail verdicts, no course, exit 0. Calls hosted Phi on Foundry (needs `az login`, costs tokens).
- Verify a code change with `make lint`, `make unit`, then `make test`; all may be run without asking.
- `make local` / `make down` — run the three agents and the web app on this machine (`infra/local.sh`); logs and pids in `.run/`. One topic by hand: `cd agents && python3 orchestrator.py <topic>`.
- `make deploy` (runs `make foundry` first) may be run without asking. **Ask before `make destroy`** — it deletes the resource group and purges the Foundry account.
- `make clean` deletes `.run/`, which holds raw run captures — check before running it.
- Dependencies live only in the Dockerfile's `pip install` line (no pyproject/requirements). Install them into the active `python3`; no venv.

## Environment

- `infra/env.sh` is sourced by every script and calls `az account show`; every value can be overridden from the environment. Auth is `DefaultAzureCredential` everywhere (`az login` locally, user-assigned identity `mrl-id` on Azure). The signed-in user needs "Foundry User", which `make foundry` grants.
- Image is built in the cloud by `az acr build` in `infra/deploy_apps.sh`, tagged with the git short sha. Infra is plain `az` bash, no Bicep/Terraform.

## Architecture gotchas

- Agents import each other by bare module name (`common`, `orchestrator`, …) with `agents/` on `sys.path`; `app/main.py` adds it too.
- Hosted Phi-4-mini makes no tool calls (`tool_choice=auto` ignores tools, `required` → 400, `json_schema` → 422, `json_object` works). So web search runs *before* the model turn (`SearchFirst` middleware, Foundry Responses API on gpt-4.1-mini), and the judge uses `json_object` validated as `JudgeFeedback`; anything invalid counts as fail. Don't reintroduce tool calling for Phi.
- Phi ignores the system message; `InlineInstructions` puts instructions at the top of the user message. `instruction_role="user"` does not fix it.
- A failed A2A task returns the caller's own prompt — `ask()` must keep checking task state.
- Container Apps ingress drops a response silent for 240 s; the web app sends a blank line every `HEARTBEAT` (20 s) and the frontend skips blank lines.
- `az containerapp --command` takes one executable; arguments go in `--args`.
- The async Azure credential with a managed identity needs `aiohttp` (pinned in the image).

## Evidence and NOTES.md

- `docs/evidence/` holds probe scripts and run transcripts kept exactly as run — never edit or reformat them (ruff excludes them). Transcripts: hyphenated `*.txt`, first line an ISO UTC timestamp, then the command/model details.
- `NOTES.md` is newest-first, `## YYYY-MM-DD: topic` headings, numbers first, linking the evidence files. Every figure in README/NOTES must come from a transcript in `docs/evidence/`. Use `/record-run` to capture one.
