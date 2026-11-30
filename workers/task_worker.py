"""Celery worker: runs queued tasks, retries on failure, stores results in Redis.

Start from the project root:
    celery -A workers.task_worker worker --loglevel=info
"""
import json
import os
import time

import redis
import yaml
from celery import Celery

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(_file_)))


def load_config() -> dict:
    with open(os.path.join(ROOT, "config.yaml")) as f:
        return yaml.safe_load(f)


config = load_config()
rcfg = config["redis"]
REDIS_URL = f"redis://{rcfg['host']}:{rcfg['port']}/{rcfg['db']}"
MAX_RETRIES = config["worker"]["max_retries"]
RETRY_DELAY = config["worker"]["retry_delay"]

# Redis priorities: 0 is highest
PRIORITY_MAP = {"high": 0, "medium": 5, "low": 9}

celery_app = Celery("automation", broker=REDIS_URL, backend=REDIS_URL)
celery_app.conf.task_serializer = "json"
celery_app.conf.result_serializer = "json"
celery_app.conf.accept_content = ["json"]

r = redis.Redis(host=rcfg["host"], port=rcfg["port"], db=rcfg["db"], decode_responses=True)


def now() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


# --- Task handlers (simulated, safe to run in a lab) ---
def do_backup(params: dict) -> dict:
    time.sleep(3)
    return {"message": f"Backup of {params['path']} completed"}


def do_deploy(params: dict) -> dict:
    time.sleep(4)
    return {"message": f"Deployed app '{params['app']}'"}


def do_cleanup(params: dict) -> dict:
    time.sleep(2)
    return {"message": f"Cleanup of {params['path']} completed"}


HANDLERS = {"backup": do_backup, "deploy": do_deploy, "cleanup": do_cleanup}


@celery_app.task(bind=True, name="run_task", max_retries=MAX_RETRIES)
def run_task(self, task_id: str, task_type: str, parameters: dict):
    key = f"task:{task_id}"
    r.hset(key, mapping={"status": "running", "started_at": now()})

    try:
        result = HANDLERS[task_type](parameters)
        r.hset(key, mapping={
            "status": "completed",
            "result": json.dumps(result),
            "finished_at": now(),
        })
        return result
    except Exception as exc:
        if self.request.retries < self.max_retries:
            r.hset(key, mapping={
                "status": "retrying",
                "error": str(exc),
                "retries": self.request.retries + 1,
            })
            raise self.retry(exc=exc, countdown=RETRY_DELAY)
        r.hset(key, mapping={
            "status": "failed",
            "error": str(exc),
            "finished_at": now(),
        })
        raise
