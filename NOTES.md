# Notes

Newest first. Microsoft Agent Framework 1.26.0, agent-framework-a2a 1.0.0b261112, a2a-sdk 1.3.1,
foundry-local-sdk 2.5.0, Phi-4-mini (`Phi-4-mini-instruct-generic-cpu:5`), Python 3.14.

## 2026-11-29: the fail path

`make test`, with `tests/fail_judge.py` as the judge on the workstation
([`docs/evidence/fail-path.txt`](docs/evidence/fail-path.txt)): researcher and judge three times each,
verdicts `fail, fail, fail`, no course, 842.9 s in total, exit 0.

| Stage | Round 1 | Round 2 | Round 3 |
|---|---|---|---|
| researcher | 134.4 s | 156.8 s | 495.0 s |
| judge | 26.0 s | 25.7 s | 4.7 s |

Rounds 1 and 2 each made one `web_search` (11 sources). Round 3 made none and returned 110
characters; the workstation was swapping. The stand-in judge's instruction asks for an exact JSON
reply; Phi wrote prose in two of three rounds, which the orchestrator reads as `fail`.

### A forced tool call with a missing argument fails the request

The first `make test` stopped in round 3 on `RemoteFailure`. Phi's forced call to `web_search`
left out `query`; Foundry Local checks the call against the tool schema and returned HTTP 500,
`Required property 'query' not found`. `query` is now optional: when it is empty, `web_search`
searches the topic, which a MAF `AgentMiddleware` on the researcher keeps from the request.

## 2026-11-29: Azure Container Apps

Five apps in one environment, eastus2: the model (4 vCPU, 8 GiB), three agents and the web app
(0.5 vCPU, 1 GiB each). Only the web app has external ingress.

One run through the public URL on "Curling", 253.0 s in total
([`docs/evidence/public-ui-stream.txt`](docs/evidence/public-ui-stream.txt)): researcher 121.5 s
(one `web_search`, retried past the content filter, 11 sources), judge pass on round 1 in 29.1 s,
content builder 101.8 s, a 2,708-character course with 8 `##` sections. The model container used
about 2 of its 4 vCPUs while generating.

### Reply length sets the time

Phi on 4 vCPUs writes a few tokens per second, so each agent caps its reply: researcher 1,024
tokens, judge 512, content builder 3,000 (`serve(..., max_tokens=)`, `MAX_TOKENS` overrides).
With the 4,096-token cap on every agent, one judge reply was still generating after 11 minutes;
with 512 it took 29.1 s.

### The model image carries the weights

`model/Dockerfile` downloads Phi-4-mini at build time. In Azure Container Registry the build took
5 min 6 s; the same 4.9 GB download on the workstation took 1,528 s. The container starts with
`download_s=0.0` and loads the model in 7.6 s.

### Container Apps drops a silent response after 240 s

The public ingress closes a request that sends nothing for 240 s. One Phi reply on CPU can take
longer, so the web app writes a blank line every 20 s while the workflow runs; the ADK frontend
skips blank lines. A call from the web app to the judge inside the environment stayed open for
more than 11 minutes, so the internal agent calls do not need the same treatment.

### `--command` takes one executable

`az containerapp create --command "python researcher.py"` stores one argv element and the
container fails with `exec: "python researcher.py": stat python researcher.py: no such file or
directory`; the revision still reports `Running`. The executable goes in `--command`, the rest in `--args`.

## 2026-11-29: Phi-4-mini on Foundry Local

### Tool calls come back as text unless the call is required

On the workstation (16 cores, 7 GB RAM, no GPU), six requests with one `web_search` tool
([`docs/evidence/tool-probe-local.txt`](docs/evidence/tool-probe-local.txt)):

| `tool_choice` | structured tool calls |
|---|---|
| not set | 0 of 2 |
| `auto` | 0 of 2 |
| `required` | 2 of 2 |

Without `required`, Phi writes the call as JSON text (`[{"type":"web_search","parameters":{"query":"curling"}}]`)
and the reply ends with `finish=stop`. The researcher sets `tool_choice="required"`. MAF's
function loop sets the choice back to `None` after the first round of calls
(`_reset_required_tool_choice` in `agent_framework/_tools.py`), so the agent answers in text after
one search.

### JSON-schema output works

The judge passes `JudgeFeedback` as `response_format`; Foundry Local turns it into a grammar and the
reply parsed as JSON on every call ([`docs/evidence/phi-probe-local.txt`](docs/evidence/phi-probe-local.txt)).

### Speed and memory

8.7 tokens per second for a 243-token reply on the workstation with memory free. Loaded, the model
server held 3.1 GB resident. With two courses running at once the kernel killed it for memory;
with Chrome open it ran from swap (11.2 of 11.7 GB used) and one researcher reply took 1,268 s.
`make local` wants about 4 GB of free RAM.

## 2026-11-29: the workflow

`agents/orchestrator.py` is a `WorkflowBuilder` graph of three executors. The researcher sends
`Findings`, the judge sends `Verdict`, and two conditional edges read the verdict:
`failed` (status `fail` and rounds left) back to the researcher, `passed` on to the content builder.
The round limit sits on the edge, so the loop stops after three rounds with no course.

With stand-in agents: an always-fail judge gave researcher, judge three times and no output; a
passing judge gave researcher, judge, content builder.

One local run on "Curling", 1,627.7 s in total: the judge failed round 1 and passed round 2, then a
course with 7 `##` sections. That run was swapping (see above).

### A failed remote task arrives as the caller's own prompt

When an A2A task fails without artifacts, `A2AAgent` builds its reply from the task's last history
entry, which is the request it sent. The researcher's "research" was the topic itself
(`research_chars=13` for "curling rules"). `ask()` in the orchestrator checks the task state and
raises on `TASK_STATE_FAILED`, `REJECTED` and `CANCELED`.

## 2026-11-29: web search

The Foundry `web_search` tool on the Responses API (`$FOUNDRY_PROJECT_ENDPOINT/openai/v1/responses`,
`gpt-4.1-mini`, Entra token for `https://ai.azure.com`, role `Foundry User`) returned 10 to 11
source URLs per search, with `include=["web_search_call.action.sources"]`.

### The default content filter blocks a bare "Curling"

([`docs/evidence/content-filter.txt`](docs/evidence/content-filter.txt))

| query | result |
|---|---|
| `Curling` | `incomplete`, `content_filter` (4 of 4 here; it passed once on the first try in the fail-path run) |
| `Research the topic: Curling` | `incomplete`, `content_filter` (2 of 2) |
| `curling rules`, `history of curling`, `Photosynthesis` | `completed` |
| `Find comprehensive, factual information about: Curling` | `completed` (2 of 2) |

The search runs; the filter blocks the answer. `web_search` retries a blocked query once in that
last form; on "Curling" the retry returned 11 sources.
