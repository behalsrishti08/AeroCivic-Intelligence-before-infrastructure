# AeroCivic for Google Cloud Run. PLAN ONLY: not built, pushed or deployed in Sprint D9.
# Build and deploy with deploy/cloudrun_deploy.sh (dry run by default). The app needs only the Python standard library.
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY aerocivic/ aerocivic/
COPY aam_baseline/ aam_baseline/
COPY results/ results/
COPY captured/ captured/
RUN useradd --create-home --uid 10001 app && chown -R app /app
USER app
# Safe defaults: live analysis stays OFF unless the deploy script sets AEROCIVIC_LIVE=1 AND a persistent GCS quota store.
ENV AEROCIVIC_ALLOWED_HOSTS=.run.app,localhost AEROCIVIC_STORE=file:/tmp/aerocivic_state AEROCIVIC_TRUST_XFF=1
EXPOSE 8080
CMD ["sh", "-c", "exec python3 aerocivic/server.py --host 0.0.0.0 --allow-network-bind --port ${PORT:-8080}"]
