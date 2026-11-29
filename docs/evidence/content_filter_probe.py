"""Six web_search queries through the Responses API; prints status and the incomplete reason per query."""
import os
from azure.identity import DefaultAzureCredential, get_bearer_token_provider
from openai import OpenAI
e = os.environ["FOUNDRY_PROJECT_ENDPOINT"]
c = OpenAI(base_url=f"{e}/openai/v1", api_key=get_bearer_token_provider(DefaultAzureCredential(), "https://ai.azure.com/.default")())
for q in ["Curling", "curling rules", "history of curling", "Photosynthesis", "Python programming language", "What are the rules of curling? Cite sources."]:
    r = c.responses.create(model="gpt-4.1-mini", input=q, tools=[{"type": "web_search"}], tool_choice="required")
    q2 = [i.action.query for i in r.output if i.type == "web_search_call"]
    print(f"{q!r:50} {r.status:10} {getattr(r.incomplete_details,'reason',None)} search={q2} chars={len(r.output_text)}")
