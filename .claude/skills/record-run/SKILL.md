---
name: record-run
description: Run a command (a live agent run, a probe script, an Azure check) and save its transcript as evidence in docs/evidence/, then add a dated NOTES.md entry linking it. Use when a run produces figures that README or NOTES.md will cite.
---

Arguments: `$ARGUMENTS` — the evidence name (hyphenated, no extension) followed by the command to run. Ask for whichever is missing.

1. Pick the file `docs/evidence/<name>.txt`. If it already exists, show its first lines and ask before replacing it.
2. Write the header: the line from `date -u +%Y-%m-%dT%H:%M:%SZ`, then one line with the command and the model/deployment/region it runs against (from `infra/env.sh` values, not memory).
3. Run the command from the repo root and append its stdout and stderr to the file verbatim (`... 2>&1 | tee -a docs/evidence/<name>.txt`). If the agents must be up, start them with `make local` (or `infra/local.sh up stub` for the fail path) first. Keep a raw copy in `.run/` too.
4. If the command is a new probe script, save the script itself as `docs/evidence/<name_with_underscores>.py` exactly as run, and never edit it afterwards.
5. Pull the figures for NOTES.md out of the transcript with a command (grep, awk, a short python3 one-liner) — do not count or sum by eye. Quote the exact numbers.
6. Add an entry at the top of `NOTES.md` (newest-first) under `## YYYY-MM-DD: <topic>`: numbers first, plain words, and a link to `docs/evidence/<name>.txt`. If the run failed, record that as the result.
7. Run `make lint`. Show the user the NOTES.md diff; commit only if asked.
