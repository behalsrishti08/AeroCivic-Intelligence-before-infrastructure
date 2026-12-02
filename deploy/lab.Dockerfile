# AeroCivic Lab (experimental workbench) for Cloud Run. PLAN ONLY: not built, pushed or deployed. Build context = repository root.
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
# Optional real LangGraph (otherwise the lab uses its local shim with the same API; /healthz and /api/lab/status say which one runs).
ARG WITH_LANGGRAPH=1
RUN if [ "$WITH_LANGGRAPH" = "1" ]; then pip install --no-cache-dir langgraph==1.2.24; fi
COPY aerocivic/ aerocivic/
COPY aam_baseline/ aam_baseline/
COPY results/ results/
COPY captured/ captured/
COPY experimental/ experimental/
RUN useradd --create-home --uid 10001 app && chown -R app /app
USER app
# Stateless by design: the evidence corpus is baked into the image (a rollback restores the matching corpus), investigations live in Cloud Storage (LAB_STORE),
# GIS answers are cached per instance only (/app/experimental/cache/geo is lost on restart; public services are simply re-queried, rate-limited).
# No Vertex/Gemini settings are present: the lab makes no model call from this image.
ENV LAB_ALLOWED_HOSTS=.run.app LAB_PUBLIC=1 LAB_LOG=json LAB_GEO_PER_MIN=60 LAB_MAX_INV_PER_VISITOR=20
EXPOSE 8080
CMD ["sh", "-c", "exec python3 experimental/lab_server.py --cloud --geo-live --naip"]
