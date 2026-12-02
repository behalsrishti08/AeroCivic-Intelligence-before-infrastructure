# AeroCivic Lab (experimental workbench) for Cloud Run. Build context = repository root (deploy/lab_cloudrun_deploy.sh builds it with deploy/cloudbuild_lab.yaml).
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
# Optional real LangGraph (otherwise the lab uses its local shim with the same API; /healthz and /api/lab/status say which one runs).
ARG WITH_LANGGRAPH=1
RUN if [ "$WITH_LANGGRAPH" = "1" ]; then pip install --no-cache-dir langgraph==1.2.24; fi
COPY aerocivic/ aerocivic/
COPY aam_baseline/ aam_baseline/
COPY results/ results/
RUN mkdir -p captured
COPY experimental/ experimental/
RUN useradd --create-home --uid 10001 app && chown -R app /app
USER app
# Stateless by design: investigations live in Cloud Storage (LAB_STORE). The regulatory evidence corpus (results/passages.jsonl) is OPTIONAL: the sanitized public release does not redistribute it, and without it the app reports 'evidence unavailable' instead of citing anything. If it is present at build time it is baked into the image,
# GIS answers are cached per instance only (/app/experimental/cache/geo is lost on restart; public services are simply re-queried, rate-limited).
# Vertex/Gemini settings are NOT part of this image. A model can be called only if deploy/lab_cloudrun_deploy.sh is run with LIVE=yes (guarded analyzer: ledger, daily USD cap, per-visitor limits, kill switch AEROCIVIC_LIVE=0); the default deployment is offline.
ENV LAB_ALLOWED_HOSTS=.run.app LAB_PUBLIC=1 LAB_LOG=json LAB_GEO_PER_MIN=60 LAB_MAX_INV_PER_VISITOR=20
EXPOSE 8080
CMD ["sh", "-c", "exec python3 experimental/lab_server.py --cloud --geo-live --naip"]
