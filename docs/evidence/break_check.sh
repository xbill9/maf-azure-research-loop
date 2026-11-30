#!/usr/bin/env bash
# Break the code one way at a time, run the offline tests, put the code back.
# Each line: what was broken, then pytest's last line. Run from the repo root on a clean tree.
set -u
date -u +%Y-%m-%dT%H:%M:%SZ
echo "python3 -m pytest -q tests after each change, then git checkout"
try() {
  printf '%-44s ' "$1"
  sed -i "$2" "$3"
  python3 -m pytest -q -p no:warnings tests 2>&1 | tail -1
  git checkout -q -- "$3"
}
try "round limit off by one" 's/v.round < MAX_ROUNDS/v.round <= MAX_ROUNDS/' agents/orchestrator.py
try "ask() ignores failed tasks" 's/raise RemoteFailure/pass  # raise RemoteFailure/' agents/orchestrator.py
try "instructions in the first user message" 's/range(len(context.messages) - 1, -1, -1)/range(len(context.messages))/' agents/common.py
try "no retry on a content-filter block" 's/if _blocked(resp):$/if False:/' agents/researcher.py
try "no blank-line heartbeat" 's/yield "\\n"/pass/' app/main.py
try "raise on the first failure event" 's/and failure is None:$/:\n            raise RuntimeError(f"{ev.type}: {getattr(ev, \x27details\x27, None)}")/' agents/orchestrator.py
git status --short agents app
