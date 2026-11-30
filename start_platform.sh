#!/usr/bin/env bash
# Usage: ./start_platform.sh        start everything
#        ./start_platform.sh stop   stop worker and API
set -e
cd "$(dirname "$0")"
mkdir -p logs

if [ "$1" = "stop" ]; then
    for name in worker api; do
        if [ -f "logs/$name.pid" ]; then
            kill "$(cat logs/$name.pid)" 2>/dev/null || true
            rm -f "logs/$name.pid"
            echo "Stopped $name"
        fi
    done
    exit 0
fi

if ! redis-cli ping >/dev/null 2>&1; then
    echo "Starting Redis..."
    redis-server --daemonize yes >/dev/null
    sleep 1
fi
redis-cli ping >/dev/null || { echo "Redis failed to start"; exit 1; }
echo "Redis is running"

celery -A workers.task_worker worker --loglevel=info --concurrency=2 \
    > logs/worker.log 2>&1 &
echo $! > logs/worker.pid
echo "Worker started (pid $(cat logs/worker.pid))"

python3 api/automation_api.py > logs/api.log 2>&1 &
echo $! > logs/api.pid
echo "API started (pid $(cat logs/api.pid))"

sleep 2
echo "Platform is up. Try:"
echo "  python3 cli/automation_cli.py submit --type backup --params '{\"path\":\"/data\"}' --priority high"
