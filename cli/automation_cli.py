"""Automation Platform CLI.

Examples:
    python3 cli/automation_cli.py submit --type backup --params '{"path":"/data"}' --priority high
    python3 cli/automation_cli.py status <task_id>
    python3 cli/automation_cli.py list --status completed
"""
import json
import os
import sys

import click
import requests
import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(_file_)))

with open(os.path.join(ROOT, "config.yaml")) as f:
    _cfg = yaml.safe_load(f)

API_BASE_URL = os.environ.get(
    "AUTOMATION_API_URL", f"http://localhost:{_cfg['api']['port']}/api"
)


def call_api(method: str, path: str, **kwargs):
    try:
        resp = requests.request(method, f"{API_BASE_URL}{path}", timeout=10, **kwargs)
    except requests.exceptions.ConnectionError:
        click.echo(f"Error: cannot reach API at {API_BASE_URL}. Is the platform running?", err=True)
        sys.exit(1)
    return resp


@click.group()
def cli():
    """Automation Platform CLI - Manage automation tasks."""
    pass


@cli.command()
@click.option("--type", "task_type", required=True,
              type=click.Choice(["backup", "deploy", "cleanup"]))
@click.option("--params", required=True, help="JSON parameters")
@click.option("--priority", default="medium",
              type=click.Choice(["high", "medium", "low"]))
def submit(task_type: str, params: str, priority: str):
    """Submit new automation task."""
    try:
        parameters = json.loads(params)
    except json.JSONDecodeError as e:
        click.echo(f"Error: --params is not valid JSON ({e})", err=True)
        sys.exit(1)

    resp = call_api("POST", "/tasks", json={
        "task_type": task_type,
        "parameters": parameters,
        "priority": priority,
    })
    data = resp.json()

    if resp.status_code == 202:
        click.echo(f"Task submitted: {data['task_id']} ({data['status']})")
    else:
        click.echo(f"Error {resp.status_code}: {data.get('error')} - {data.get('reason', '')}", err=True)
        sys.exit(1)


@cli.command()
@click.argument("task_id")
def status(task_id: str):
    """Check the status of a task by its ID."""
    resp = call_api("GET", f"/tasks/{task_id}")
    data = resp.json()

    if resp.status_code != 200:
        click.echo(f"Error: {data.get('error')}", err=True)
        sys.exit(1)

    click.echo(f"Task:     {data['task_id']}")
    click.echo(f"Type:     {data['task_type']}")
    click.echo(f"Priority: {data['priority']}")
    click.echo(f"Status:   {data['status']}")
    if "result" in data:
        click.echo(f"Result:   {data['result'].get('message')}")
    if "error" in data:
        click.echo(f"Error:    {data['error']}")


@cli.command(name="list")
@click.option("--status", "status_filter", default=None,
              type=click.Choice(["queued", "running", "retrying", "completed", "failed"]),
              help="Only show tasks with this status")
def list_tasks(status_filter):
    """List all tasks."""
    params = {"status": status_filter} if status_filter else {}
    resp = call_api("GET", "/tasks", params=params)
    data = resp.json()

    if not data["tasks"]:
        click.echo("No tasks found.")
        return

    for t in data["tasks"]:
        click.echo(f"{t['task_id']:<10}{t['task_type']:<10}{t['priority']:<8}{t['status']}")


if _name_ == "_main_":
    cli()
