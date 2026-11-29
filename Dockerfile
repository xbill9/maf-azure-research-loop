# The three agents, the web app and the stand-in judge: Microsoft Agent Framework over A2A 1.x.
FROM python:3.14-slim
ENV PYTHONUNBUFFERED=1
RUN pip install --no-cache-dir \
      agent-framework-core==1.26.0 agent-framework-a2a==1.0.0b261112 agent-framework-openai==1.18.2 \
      "a2a-sdk[http-server]==1.3.1" openai==3.8.0 azure-identity==1.25.3 aiohttp==3.14.3 \
      fastapi==0.138.0 uvicorn==0.52.4
COPY agents /app/agents
COPY app /app/app
COPY tests /app/tests
WORKDIR /app/agents
