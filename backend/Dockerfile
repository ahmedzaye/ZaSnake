FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY main.py ./main.py
COPY tester_checkout.py ./tester_checkout.py
COPY purchase_validation.py ./purchase_validation.py
COPY wallet_rules.py wallet_repository.py atomic_wallet_settlement.py paid_item_entitlements.py legacy_ownership.py ./
# The same source image can be used for a separately configured, *manual*
# Cloud Run Job by overriding command/args. No scheduler is configured.
COPY play_refund_events.py voided_reconciliation.py reconcile_dry_run.py refund_worker.py play_auth_preflight.py ./
# The deployment must inject PORT, GOOGLE_CLOUD_PROJECT, PGS_WEB_CLIENT_ID and
# PGS_WEB_CLIENT_SECRET via Cloud Run + Secret Manager. No secrets are baked in.
CMD ["sh", "-c", "exec gunicorn --bind 0.0.0.0:${PORT:-8080} --workers 2 --threads 8 --timeout 60 main:app"]
