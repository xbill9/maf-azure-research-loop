# Foundry Local serving Phi-4-mini (CPU build) with the weights baked in.
FROM python:3.14-slim
ENV PYTHONUNBUFFERED=1 MODEL_CACHE=/models PORT=5273
# The Foundry Local native library links libatomic, which the slim image leaves out.
RUN apt-get update && apt-get install -y --no-install-recommends libatomic1 && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir foundry-local-sdk==2.5.0
COPY serve.py /srv/serve.py
ARG PHI_MODEL=phi-4-mini
ENV PHI_MODEL=${PHI_MODEL}
# BAKE=0 (make local) skips this and mounts the host's model cache at /models instead.
ARG BAKE=1
RUN if [ "$BAKE" = 1 ]; then python /srv/serve.py --download-only; fi
EXPOSE 5273
CMD ["python", "/srv/serve.py"]
