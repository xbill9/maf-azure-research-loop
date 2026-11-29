"""Hosted Phi-4-mini-instruct on Azure AI Foundry (GlobalStandard): speed, tool calling, JSON-schema output."""
import json, sys, time
from azure.identity import DefaultAzureCredential, get_bearer_token_provider
from openai import OpenAI
base = sys.argv[1]  # https://<account>.services.ai.azure.com/openai/v1
tok = get_bearer_token_provider(DefaultAzureCredential(), "https://cognitiveservices.azure.com/.default")
c = OpenAI(base_url=base, api_key=tok(), max_retries=6, timeout=120)
mid = "Phi-4-mini-instruct"
t = time.time()
r = c.chat.completions.create(model=mid, messages=[{"role": "user", "content": "Write 200 words about curling."}], max_tokens=400)
dt = time.time() - t
print(f"plain: secs={dt:.1f} completion_tokens={r.usage.completion_tokens} tok_per_s={r.usage.completion_tokens/dt:.1f}")
tools = [{"type": "function", "function": {"name": "web_search", "description": "Search the web.",
          "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}}}]
for choice in [None, "auto", "required"]:
    for i in range(2):
        kw = {"tool_choice": choice} if choice else {}
        t = time.time()
        try:
            r = c.chat.completions.create(model=mid, messages=[{"role": "system", "content": "You are a researcher. Use web_search."}, {"role": "user", "content": "Curling"}], tools=tools, max_tokens=200, **kw)
            m = r.choices[0].message
            print(f"tool_choice={choice!s:9} run{i} secs={time.time()-t:.1f} finish={r.choices[0].finish_reason} tool_calls={[(x.function.name, x.function.arguments) for x in (m.tool_calls or [])]} content={(m.content or '')[:80]!r}")
        except Exception as e:
            print(f"tool_choice={choice!s:9} run{i} ERROR {type(e).__name__}: {str(e)[:200]}")
schema = {"type": "object", "properties": {"status": {"type": "string", "enum": ["pass", "fail"]}, "feedback": {"type": "string"}}, "required": ["status", "feedback"], "additionalProperties": False}
for fmt in [{"type": "json_schema", "json_schema": {"name": "JudgeFeedback", "schema": schema, "strict": True}}, {"type": "json_object"}]:
    t = time.time()
    try:
        r = c.chat.completions.create(model=mid, messages=[{"role": "user", "content": "Judge this research on curling as JSON with status pass|fail and feedback: 'Curling is a sport.'"}], response_format=fmt, max_tokens=200)
        txt = r.choices[0].message.content
        try: ok = bool(json.loads(txt))
        except ValueError: ok = False
        print(f"json {fmt['type']}: secs={time.time()-t:.1f} parses={ok} reply={txt[:120]!r}")
    except Exception as e:
        print(f"json {fmt['type']}: ERROR {type(e).__name__}: {str(e)[:200]}")
