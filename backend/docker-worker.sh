#!/bin/sh
# Wait for Redis before starting the ARQ worker.
set -e

echo "Waiting for Redis..."
python - <<'PY'
import os, socket, sys, time
from urllib.parse import urlparse

url = urlparse(os.environ.get("REDIS_URL", "redis://redis:6379/0"))
host, port = url.hostname or "redis", url.port or 6379

for attempt in range(1, 61):
    try:
        socket.create_connection((host, port), timeout=3).close()
        print(f"redis reachable at {host}:{port}")
        break
    except OSError as exc:
        print(f"  {attempt}/60 {host}:{port} -> {exc.__class__.__name__}")
        time.sleep(2)
else:
    sys.exit("redis never became reachable - check the redis container and Docker DNS")
PY

exec arq app.tasks.worker.WorkerSettings
