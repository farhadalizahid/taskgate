"""Flask REST API for the automation platform."""
import json
import os
import sys
import time
import uuid

from celery.result import AsyncResult
from flask import Flask, jsonify, request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(_file_)))
sys.path.insert(0, ROOT)

from policies.policy_engine import PolicyEngine  # noqa: E402
from workers.task_worker import PRIORITY_MAP, celery_app, config, r, run_task  # noqa: E402

app = Flask(_name_)
policy = PolicyEngine(config)


def now() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def load_task(task_id: str):
    data = r.hgetall(f"task:{task_id}")
    if not data:
        return None
    data["parameters"] = json.loads(data.get("parameters", "{}"))
    if "result" in data:
        data["result"] = json.loads(data["result"])
    return data


@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "redis": r.ping()})


@app.route("/api/tasks", methods=["POST"])
def submit_task():
    """Submit a new task.

    Expected JSON body:
    {
        "task_type": "backup|deploy|cleanup",
        "parameters": {...},
        "priority": "high|medium|low"
    }
    """
    body = request.get_json(silent=True)
    if not body:
        return jsonify({"error": "request body must be valid JSON"}), 400

    task_type = body.get("task_type")
    parameters = body.get("parameters", {})
    priority = body.get("priority", "medium")

    approved, reason = policy.validate(task_type, parameters, priority)
    if not approved:
        return jsonify({"error": "rejected by policy", "reason": reason}), 403

    task_id = str(uuid.uuid4())[:8]
    key = f"task:{task_id}"
    r.hset(key, mapping={
        "task_id": task_id,
        "task_type": task_type,
        "parameters": json.dumps(parameters),
        "priority": priority,
        "status": "queued",
        "created_at": now(),
    })
    r.zadd("tasks:index", {task_id: time.time()})

    run_task.apply_async(
        args=[task_id, task_type, parameters],
        task_id=task_id,
        priority=PRIORITY_MAP[priority],
    )

    return jsonify({"task_id": task_id, "status": "queued"}), 202


@app.route("/api/tasks/<task_id>", methods=["GET"])
def get_task_status(task_id: str):
    """Retrieve task status and results."""
    task = load_task(task_id)
    if task is None:
        return jsonify({"error": f"task '{task_id}' not found"}), 404
    task["celery_state"] = AsyncResult(task_id, app=celery_app).state
    return jsonify(task)


@app.route("/api/tasks", methods=["GET"])
def list_tasks():
    """List all tasks with optional filtering (?status=, ?type=, ?limit=)."""
    status = request.args.get("status")
    task_type = request.args.get("type")
    limit = request.args.get("limit", default=50, type=int)

    tasks = []
    for task_id in r.zrevrange("tasks:index", 0, -1):
        task = load_task(task_id)
        if not task:
            continue
        if status and task.get("status") != status:
            continue
        if task_type and task.get("task_type") != task_type:
            continue
        tasks.append(task)
        if len(tasks) >= limit:
            break

    return jsonify({"count": len(tasks), "tasks": tasks})


if _name_ == "_main_":
    api_cfg = config["api"]
    app.run(host=api_cfg["host"], port=api_cfg["port"])
