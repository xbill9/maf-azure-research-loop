"""Phi-4-mini on Foundry Local: one plain reply timed for tokens per second, one tool call, one JSON-schema reply."""
import json, sys, time
from openai import OpenAI
c = OpenAI(base_url=sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5273/v1", api_key="x")
mid = sys.argv[2] if len(sys.argv) > 2 else "Phi-4-mini-instruct-generic-cpu:5"
print("model", mid)
t = time.time()
r = c.chat.completions.create(model=mid, messages=[{"role": "user", "content": "Write 200 words about curling."}], max_tokens=400)
dt = time.time() - t
print(f"plain: secs={dt:.1f} prompt_tokens={r.usage.prompt_tokens} completion_tokens={r.usage.completion_tokens} tok_per_s={r.usage.completion_tokens/dt:.1f}")
tools = [{"type": "function", "function": {"name": "web_search", "description": "Search the web.",
          "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}}}]
t = time.time()
r = c.chat.completions.create(model=mid, messages=[{"role": "system", "content": "You are a researcher. Use web_search."}, {"role": "user", "content": "Curling"}], tools=tools, max_tokens=200)
m = r.choices[0].message
print(f"tool: secs={time.time()-t:.1f} finish={r.choices[0].finish_reason} tool_calls={[ (tc.function.name, tc.function.arguments) for tc in (m.tool_calls or [])]} content={(m.content or '')[:120]!r}")
schema = {"type": "object", "properties": {"status": {"type": "string", "enum": ["pass", "fail"]}, "feedback": {"type": "string"}}, "required": ["status", "feedback"]}
t = time.time()
r = c.chat.completions.create(model=mid, messages=[{"role": "user", "content": "Judge this research on curling: 'Curling is a sport.' Is it sufficient for a course?"}],
                              response_format={"type": "json_schema", "json_schema": schema}, max_tokens=200)
txt = r.choices[0].message.content
print(f"json: secs={time.time()-t:.1f} parses={bool(json.loads(txt))} reply={txt[:200]!r}")
