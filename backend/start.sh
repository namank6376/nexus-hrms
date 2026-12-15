#!/bin/sh
set -eu

alembic upgrade head
python -m app.db.seed
if [ "${BOOTSTRAP_HR_ON_START:-false}" = "true" ]; then
    python -m app.db.bootstrap_hr
fi
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"
