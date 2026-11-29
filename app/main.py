"""Web app: the ADK course-creator frontend, unchanged, over the MAF workflow.

Same protocol as the ADK app: POST /api/chat_stream returns NDJSON lines,
{"type": "progress", ...} while the workflow runs and one {"type": "result", ...}.
"""

import json
import logging
import os
import sys

from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "agents"))
from orchestrator import events

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("app")
app = FastAPI()

START = {
    "researcher": "🔍 Researcher is gathering information...",
    "judge": "⚖️ Judge is evaluating findings...",
    "content_builder": "✍️ Content Builder is writing the course...",
}


class SimpleChatRequest(BaseModel):
    message: str
    user_id: str = "test_user"
    session_id: str | None = None


def line(kind: str, text: str) -> str:
    return json.dumps({"type": kind, "text": text}) + "\n"


@app.get("/healthz")
def healthz():
    return {"ok": True}


@app.post("/api/chat_stream")
async def chat_stream(request: SimpleChatRequest):
    async def stream():
        rounds, course = 0, ""
        try:
            async for kind, payload in events(request.message):  # one workflow per request
                if kind == "start":
                    rounds += payload == "researcher"
                    suffix = f" (round {rounds})" if payload != "content_builder" else ""
                    yield line("progress", START.get(payload, payload) + suffix)
                elif kind == "verdict":
                    yield line("progress", f"⚖️ Judge verdict: {payload.status}")
                elif kind == "course":
                    course = payload.strip()
        except Exception as e:  # surface the failure in the UI instead of a hung spinner
            log.exception("workflow failed")
            yield line("result", f"# Error\n\nThe pipeline failed: `{type(e).__name__}: {e}`")
            return
        if not course:
            course = f"# No course\n\nThe judge did not pass the research in {rounds} round(s)."
        log.info("rounds=%d course_chars=%d", rounds, len(course))
        yield line("result", course)

    return StreamingResponse(stream(), media_type="application/x-ndjson")


app.mount("/", StaticFiles(directory=os.path.join(os.path.dirname(__file__), "frontend"), html=True), name="frontend")

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "8000")))
