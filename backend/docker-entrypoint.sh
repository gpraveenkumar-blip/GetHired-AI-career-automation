#!/bin/sh
# Wait for PostgreSQL before running migrations, so a slow database start does
# not crash the container. Retries for ~2 minutes.
set -e

echo "Waiting for the database..."
python - <<'PY'
import os, socket, sys, time
from urllib.parse import urlparse

url = os.environ.get("DATABASE_URL", "").replace("postgresql+asyncpg", "postgresql")
parsed = urlparse(url)
host, port = parsed.hostname or "db", parsed.port or 5432

for attempt in range(1, 61):
    try:
        socket.create_connection((host, port), timeout=3).close()
        print(f"database reachable at {host}:{port}")
        break
    except OSError as exc:
        print(f"  {attempt}/60 {host}:{port} -> {exc.__class__.__name__}")
        time.sleep(2)
else:
    sys.exit("database never became reachable - check the db container and Docker DNS")
PY

alembic upgrade head
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers
