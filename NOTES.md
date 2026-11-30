# Notes

Newest first. Microsoft Agent Framework 1.26.0, agent-framework-a2a 1.0.0b261112, a2a-sdk 1.3.1,
Python 3.14. Phi-4-mini-instruct version 1, GlobalStandard, capacity 20 (20 requests and 20,000
tokens per minute), eastus2.

## 2026-11-30: offline tests and the failure message

`make unit`: 37 pytest cases with the remote agents, the model and the search replaced by stand-ins,
3.27 s, no Azure calls ([`docs/evidence/offline-tests.txt`](docs/evidence/offline-tests.txt)).
Six deliberate breaks, one at a time, each failed at least one test
([`docs/evidence/break-check.txt`](docs/evidence/break-check.txt)).

### MAF failure events carry only the exception's class name

`WorkflowErrorDetails.message` is `str(exc)` only with `SENSITIVE_DATA_ENABLED`; otherwise it is
the class name. `events()` raised on the first `executor_failed` event, so a failed judge task read
`message='RemoteFailure'`. MAF raises the original exception after the events; `events()` now lets
it through and raises from an event only when the run ends without raising
([`docs/evidence/remote-failure-message.txt`](docs/evidence/remote-failure-message.txt)):
`RemoteFailure: judge task TASK_STATE_FAILED`. The live fail path after the change: three fails,
no course, 72.3 s ([`docs/evidence/fail-path-after-fix.txt`](docs/evidence/fail-path-after-fix.txt)).

## 2026-11-29: on Azure Container Apps

Four apps in one environment: three agents and the web app, 0.5 vCPU and 1 GiB each. Only the web
app has external ingress.

One run through the public URL on "Curling", 56.6 s in total
([`docs/evidence/public-ui-stream.txt`](docs/evidence/public-ui-stream.txt)):

| Stage | Round 1 | Round 2 |
|---|---|---|
| researcher | 17.1 s | 8.9 s |
| judge | 6.0 s (fail) | 3.6 s (pass) |
| content builder | | 20.6 s |

A 3,437-character course with 8 `##` sections.

One run on the workstation against the same deployments
([`docs/evidence/local-run.txt`](docs/evidence/local-run.txt)): judge pass on round 1, a course with
9 `##` sections, 215.8 s. The researcher took 167.9 s of that: its first model call stalled until
the 120 s client timeout and the retry answered.

### Container Apps drops a silent response after 240 s

The public ingress closes a request that sends nothing for 240 s. The web app writes a blank line
every 20 s while the workflow runs; the ADK frontend skips blank lines.

### `--command` takes one executable

`az containerapp create --command "python researcher.py"` stores one argv element and the container
fails with `exec: "python researcher.py": stat python researcher.py: no such file or directory`.
The executable goes in `--command`, the rest in `--args`.

### The async Azure credential needs aiohttp

`azure.identity.aio.DefaultAzureCredential` with a managed identity imports aiohttp, which
azure-identity does not install: `ImportError: aiohttp package is not installed`, and the revision
stays `Activating`. The image pins it.

## 2026-11-29: the fail path

`make test`, with `tests/fail_judge.py` as the judge
([`docs/evidence/fail-path.txt`](docs/evidence/fail-path.txt)): researcher and judge three times
each, verdicts `fail, fail, fail`, no course, 79.7 s, exit 0.

| Stage | Round 1 | Round 2 | Round 3 |
|---|---|---|---|
| researcher | 27.6 s | 25.3 s | 15.2 s |
| judge | 8.0 s | 1.9 s | 1.4 s |

Each round searched (11 sources each). Rounds 2 and 3 searched for
`Curling. Add more detail on the rules.`, the topic plus the judge's feedback
([`docs/evidence/fail-path-searches.txt`](docs/evidence/fail-path-searches.txt)).

## 2026-11-29: hosted Phi-4-mini

([`docs/evidence/hosted-phi-probe.txt`](docs/evidence/hosted-phi-probe.txt)) 13.6 tokens per second
for a 323-token reply.

### No tool calls, no JSON schema

| request | result |
|---|---|
| one tool, `tool_choice` not set or `auto` | 0 tool calls in 4, text replies |
| `tool_choice="required"` | 400: `The provided JSON schema contains features not supported by xgrammar.` |
| `response_format` `json_schema` | 422 |
| `response_format` `json_object` | valid JSON |

So the researcher's search runs before the model turn: a MAF `AgentMiddleware` (`SearchFirst`)
searches for the request and adds the results to it. The judge uses `json_object`, and the
orchestrator validates the reply as `JudgeFeedback`; anything else counts as `fail`.

### It ignores the system message

Twelve judge requests in JSON mode, instructions naming the keys `status` and `feedback`, with and
without an example reply:

| instructions in | valid `JudgeFeedback` |
|---|---|
| the system message ([`judge-keys-system.txt`](docs/evidence/judge-keys-system.txt)) | 0 of 12 |
| the user message ([`judge-keys-user.txt`](docs/evidence/judge-keys-user.txt)) | 12 of 12 |

With the system message, the replies were JSON about the topic (`{"topic": "Curling", ...}`).
MAF's `instruction_role="user"` sends the instructions as a separate user message, and the judge
still answered off-schema in 3 of 3 calls. `InlineInstructions` in `agents/common.py` puts each
agent's instructions at the top of the request message itself; through MAF the judge then
returned valid `JudgeFeedback` in 3 of 3 calls.

### A call can stall

One judge call stayed open for more than 10 minutes. The model client has a 120 s timeout and
three retries.

## 2026-11-29: the workflow

`agents/orchestrator.py` is a `WorkflowBuilder` graph of three executors. The researcher sends
`Findings`, the judge sends `Verdict`, and two conditional edges read the verdict: `failed`
(status `fail` and rounds left) back to the researcher, `passed` on to the content builder. The
round limit sits on the edge, so the loop stops after three rounds with no course.

### A failed remote task arrives as the caller's own prompt

When an A2A task fails without artifacts, `A2AAgent` builds its reply from the task's last history
entry, which is the request it sent. `ask()` in the orchestrator checks the task state and raises on
`TASK_STATE_FAILED`, `REJECTED` and `CANCELED`.

## 2026-11-29: web search

The Foundry `web_search` tool on the Responses API (`$FOUNDRY_PROJECT_ENDPOINT/openai/v1/responses`,
`gpt-4.1-mini`, Entra token for `https://ai.azure.com`, role `Foundry User`) returned 11 source URLs
per search, with `include=["web_search_call.action.sources"]`.

### The default content filter blocks some answers

([`docs/evidence/content-filter.txt`](docs/evidence/content-filter.txt))

| query | result |
|---|---|
| `Curling` | `incomplete`, `content_filter` |
| `curling rules`, `history of curling`, `Photosynthesis` | `completed` |

The search runs; the filter blocks the answer, and not on every call: `Curling` has also passed on
the first try. `web_search` retries a blocked query once as
`Find comprehensive, factual information about: Curling`, which went through in every run here
(`tries=2` in [`fail-path-searches.txt`](docs/evidence/fail-path-searches.txt)).
