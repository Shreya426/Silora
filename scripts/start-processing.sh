#!/bin/sh
set -eu
cd "$(dirname "$0")/../services/api"
: "${WORKER_DATABASE_URL:?Provide the restricted database URL}"
: "${WORKER_STORAGE_SOCKET:?Provide an absolute private socket path}"
case "$WORKER_STORAGE_SOCKET" in /*) ;; *) exit 2 ;; esac
case "${APP_ENV:-}" in production|staging) ;; *) exit 2 ;; esac
case "${1:-}" in
  broker)
    : "${SUPABASE_SECRET_KEY:?Storage credential required}"
    umask 007
    exec python -m uvicorn app.workers.storage_broker:create_broker --factory --uds "$WORKER_STORAGE_SOCKET" --no-access-log ;;
  worker)
    test -S "$WORKER_STORAGE_SOCKET"
    test "$(id -u)" != 0
    test -x /usr/bin/bwrap && test -x /usr/bin/prlimit || exit 1
    test -x /opt/silora-converter/bin/python
    exec python -m app.workers.run_processing ;;
  *) echo "Usage: sh scripts/start-processing.sh broker|worker" >&2; exit 2 ;;
esac
