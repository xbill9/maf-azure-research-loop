"""Judge: same instruction and the same JudgeFeedback schema as the ADK judge."""

from typing import Literal

from agent_framework import Agent
from pydantic import BaseModel, Field

from common import model, serve


class JudgeFeedback(BaseModel):
    """Structured feedback from the Judge agent."""

    status: Literal["pass", "fail"] = Field(
        description="Whether the research is sufficient ('pass') or needs more work ('fail')."
    )
    feedback: str = Field(
        description="Detailed feedback on what is missing or needs clarification if status is 'fail'. If 'pass', a brief confirmation."
    )


judge = Agent(
    model(),
    name="judge",
    description="Evaluates research findings for completeness and accuracy.",
    instructions="""
    You are a strict editor and fact-checker.
    Evaluate the 'research_findings' against the user's original request.
    Determine if the findings are sufficient to create a high-quality course.
    If they are good enough, output status='pass'.
    If they are missing key information, are too vague, or likely inaccurate, output status='fail' and provide specific, constructive 'feedback' on what to research next.
    """,
    # Foundry Local turns this into a JSON-schema grammar, so the reply is always the schema.
    default_options={"response_format": JudgeFeedback},
)

if __name__ == "__main__":
    serve(judge, 8002, max_tokens=512)
