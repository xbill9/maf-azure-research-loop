import sys, time
sys.path.insert(0, "/home/xbill/maf-azure-research-loop/agents")
import common
from azure.identity import DefaultAzureCredential, get_bearer_token_provider
from openai import OpenAI
c = OpenAI(base_url=common.MODEL_ENDPOINT, api_key=get_bearer_token_provider(DefaultAzureCredential(), "https://cognitiveservices.azure.com/.default")(), max_retries=3, timeout=90)
base = """You are a strict editor and fact-checker.
Evaluate the 'research_findings' against the user's original request.
Determine if the findings are sufficient to create a high-quality course.
If they are good enough, output status='pass'.
If they are missing key information, are too vague, or likely inaccurate, output status='fail' and provide specific, constructive 'feedback' on what to research next."""
variants = {
  "keys named": base + '\nReply with one JSON object with exactly two keys: "status" ("pass" or "fail") and "feedback".',
  "with example": base + '\nReply with one JSON object and nothing else, in exactly this shape:\n{"status": "pass", "feedback": "The findings cover the rules, history and equipment."}\nor\n{"status": "fail", "feedback": "Add the scoring rules and the size of the house."}',
}
researches = {"thin": "Curling is a sport on ice.", "full": open("/home/xbill/maf-azure-research-loop/.run/hosted-local.txt").read()[-3000:] if False else ("Curling is a team sport played on ice. Two teams of four slide granite stones (17-20 kg) toward the house, a target of 12-, 8- and 4-foot rings. Sweepers change the stone's speed and curl. A game has 8 or 10 ends; a team scores one point per stone closer to the button than the opponent's best stone. World Curling governs it; it is an Olympic sport since 1998. " * 3)}
import json
for vname, instr in variants.items():
    for rname, research in researches.items():
        for i in range(3):
            r = c.chat.completions.create(model="Phi-4-mini-instruct", response_format={"type": "json_object"}, max_tokens=300,
                messages=[{"role": "system", "content": instr}, {"role": "user", "content": f"User's original request: Curling\n\nresearch_findings:\n{research}"}])
            txt = r.choices[0].message.content
            try:
                fb = common.JudgeFeedback.model_validate_json(txt[txt.index("{"): txt.rindex("}") + 1]); verdict = fb.status
            except ValueError:
                verdict = "INVALID"
            print(f"{vname:13} {rname:5} run{i} {verdict:8} {txt[:90]!r}", flush=True)
