"""Phi-4-mini tool calling on Foundry Local: three requests, each repeated, and what came back."""
import sys, time
from openai import OpenAI
c = OpenAI(base_url="http://127.0.0.1:5273/v1", api_key="x")
mid = "Phi-4-mini-instruct-generic-cpu:5"
tools = [{"type": "function", "function": {"name": "web_search", "description": "Search the web and return a grounded answer with its source URLs.",
          "parameters": {"type": "object", "properties": {"query": {"type": "string", "description": "What to look up."}}, "required": ["query"]}}}]
sysmsg = "You are an expert researcher. Your goal is to find comprehensive and accurate information on the user's topic."
cases = {"auto(default)": {}, "tool_choice=auto": {"tool_choice": "auto"}, "tool_choice=required": {"tool_choice": "required"}}
for name, extra in cases.items():
    for i in range(2):
        t = time.time()
        r = c.chat.completions.create(model=mid, messages=[{"role": "system", "content": sysmsg}, {"role": "user", "content": "Curling"}], tools=tools, max_tokens=200, **extra)
        m = r.choices[0].message
        print(f"{name:22} run{i} secs={time.time()-t:5.1f} finish={r.choices[0].finish_reason:10} tool_calls={[(tc.function.name, tc.function.arguments) for tc in (m.tool_calls or [])]} content={(m.content or '')[:90]!r}", flush=True)
