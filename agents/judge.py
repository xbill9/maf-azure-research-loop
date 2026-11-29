"""Judge: same instruction and the same JudgeFeedback schema (common.py) as the ADK judge."""

from common import agent, serve

judge = agent(
    name="judge",
    description="Evaluates research findings for completeness and accuracy.",
    instructions="""
    You are a strict editor and fact-checker.
    Evaluate the 'research_findings' against the user's original request.
    Determine if the findings are sufficient to create a high-quality course.
    If they are good enough, output status='pass'.
    If they are missing key information, are too vague, or likely inaccurate, output status='fail' and provide specific, constructive 'feedback' on what to research next.
    Reply with one JSON object with exactly two keys: "status" ("pass" or "fail") and "feedback".
    """,
    # Hosted Phi-4-mini takes JSON mode but not a JSON schema, so the instruction names the keys
    # and the orchestrator reads the reply as JudgeFeedback.
    default_options={"response_format": {"type": "json_object"}},
)

if __name__ == "__main__":
    serve(judge, 8002, max_tokens=512)
