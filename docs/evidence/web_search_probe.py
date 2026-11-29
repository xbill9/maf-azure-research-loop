"""One Responses API call with the Foundry web_search tool, timed, sources counted in code."""
import os, sys, time
from azure.identity import DefaultAzureCredential, get_bearer_token_provider
from openai import OpenAI

endpoint = os.environ["FOUNDRY_PROJECT_ENDPOINT"]
token = get_bearer_token_provider(DefaultAzureCredential(), "https://ai.azure.com/.default")
client = OpenAI(base_url=f"{endpoint}/openai/v1", api_key=token())
t0 = time.time()
r = client.responses.create(model=os.environ.get("SEARCH_DEPLOYMENT", "gpt-4.1-mini"),
                            input=" ".join(sys.argv[1:]) or "Curling", tools=[{"type": "web_search"}], tool_choice="required")
urls = []
for item in r.output:
    for c in getattr(item, "content", None) or []:
        for a in getattr(c, "annotations", None) or []:
            if a.type == "url_citation" and a.url not in urls:
                urls.append(a.url)
print(f"secs={time.time()-t0:.1f} sources={len(urls)} chars={len(r.output_text)} types={[i.type for i in r.output]}")
print(r.output_text[:600]); print(urls)
