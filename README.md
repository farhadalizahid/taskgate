<p align="center">
  <img src="https://capsule-render.vercel.app/api?type=waving&color=0f172a&height=260&section=header&text=TaskGate&fontSize=80&fontColor=22d3ee&fontAlignY=38&desc=Policy-gated%20task%20automation%20platform&descAlignY=58&descSize=22&descColor=cbd5e1" alt="TaskGate banner" width="100%">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/Flask-REST_API-000000?style=for-the-badge&logo=flask&logoColor=white" alt="Flask">
  <img src="https://img.shields.io/badge/Celery-Workers-37814A?style=for-the-badge&logo=celery&logoColor=white" alt="Celery">
  <img src="https://img.shields.io/badge/Redis-Queue-DC382D?style=for-the-badge&logo=redis&logoColor=white" alt="Redis">
  <img src="https://img.shields.io/badge/Click-CLI-4B8BBE?style=for-the-badge" alt="Click">
  <img src="https://img.shields.io/badge/Ubuntu-Tested-E95420?style=for-the-badge&logo=ubuntu&logoColor=white" alt="Ubuntu">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/DevSecOps-Policy_as_Code-6C47FF?style=flat-square" alt="DevSecOps">
  <img src="https://img.shields.io/badge/Architecture-Async_Queue-0EA5E9?style=flat-square" alt="Async">
  <img src="https://img.shields.io/badge/Status-Active-22C55E?style=flat-square" alt="Status">
  <img src="https://img.shields.io/badge/PRs-Welcome-F59E0B?style=flat-square" alt="PRs Welcome">
  <img src="https://img.shields.io/github/stars/YOUR_USERNAME/taskgate?style=flat-square&logo=github" alt="Stars">
  <img src="https://img.shields.io/github/last-commit/YOUR_USERNAME/taskgate?style=flat-square" alt="Last commit">
  <img src="https://img.shields.io/github/repo-size/YOUR_USERNAME/taskgate?style=flat-square" alt="Repo size">
</p>

<p align="center">
  <b>Submit a task. Pass the policy gate. Let a worker run it in the background.</b>
</p>

---

## Overview

**TaskGate** is a small DevOps automation platform. You submit a task (backup, deploy, or cleanup) through a command-line tool or a REST API. A **policy engine** checks the request first. If it is approved, the task goes into a **Redis queue** and a **Celery worker** runs it asynchronously, with automatic retries.

It demonstrates the core patterns behind real automation systems:

- Task queuing and asynchronous execution
- Policy enforcement before any work runs
- API-driven workflows
- Separation of the API, the queue, and the workers

> **Note:** the task handlers (backup, deploy, cleanup) are **simulated** so the project is safe to run anywhere. Replace them in `workers/task_worker.py` with real logic to use it for real work.

---

## Architecture

```mermaid
flowchart LR
    CLI["CLI<br/>(Click)"] -->|POST /api/tasks| API["Flask API"]
    API -->|validate| PE{"Policy<br/>Engine"}
    PE -->|rejected: 403| CLI
    PE -->|approved| API
    API -->|enqueue job| R[("Redis")]
    R -->|worker pulls job| W["Celery<br/>Worker"]
    W -->|save status + result| R
    CLI -->|GET /api/tasks/id| API
    API -->|read result| R
```

The API and the worker never talk to each other directly. **Redis is the only link between them**, which is what makes the system asynchronous. The API replies with a task ID immediately, and you check the result later.

---

## Features

| Feature | Description |
|---|---|
| **Policy gate** | Every task is validated before it is queued: allowed types, priorities, and safe paths |
| **Async workers** | Celery workers run tasks in the background, so the API never blocks |
| **Automatic retries** | Failed tasks retry with a configurable limit and delay |
| **Priorities** | `high`, `medium`, and `low` tasks are queued in order of importance |
| **REST API** | Submit, check, and list tasks over HTTP |
| **CLI tool** | Friendly commands built with Click |
| **Central config** | All settings live in one `config.yaml` |
| **One-command start** | `start_platform.sh` launches Redis, the worker, and the API |

---

## Project structure

```
taskgate/
├── api/
│   └── automation_api.py      # Flask REST API
├── cli/
│   └── automation_cli.py      # Click command-line tool
├── policies/
│   └── policy_engine.py       # Validates tasks against rules
├── workers/
│   └── task_worker.py         # Celery worker, retries, Redis results
├── logs/                      # Runtime logs (git-ignored)
├── config.yaml                # All settings
├── requirements.txt           # Python dependencies
└── start_platform.sh          # Start / stop everything
```

---

## Quick start

### 1. Requirements

- Python 3.10+
- Redis server
- Ubuntu / Linux (tested on Ubuntu)

### 2. Install

```bash
git clone https://github.com/YOUR_USERNAME/taskgate.git
cd taskgate

sudo apt install -y redis-server
pip install -r requirements.txt
chmod +x start_platform.sh
```

### 3. Start the platform

```bash
./start_platform.sh
```

This starts Redis (if it is not running), the Celery worker, and the API on port `5000`.

To stop the worker and API:

```bash
./start_platform.sh stop
```

---

## Usage

### Submit a task

```bash
python3 cli/automation_cli.py submit --type backup --params '{"path":"/data"}' --priority high
```
```
Task submitted: a3f9c21b (queued)
```

### Check a task

```bash
python3 cli/automation_cli.py status a3f9c21b
```
```
Task:     a3f9c21b
Type:     backup
Priority: high
Status:   completed
Result:   Backup of /data completed
```

### List tasks

```bash
python3 cli/automation_cli.py list
python3 cli/automation_cli.py list --status failed
```

### Try the policy gate

```bash
python3 cli/automation_cli.py submit --type backup --params '{"path":"/etc"}'
```
```
Error 403: rejected by policy - path '/etc' is protected
```

---

## API reference

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | Check that the API and Redis are up |
| `POST` | `/api/tasks` | Submit a new task |
| `GET` | `/api/tasks/<task_id>` | Get status and result of one task |
| `GET` | `/api/tasks` | List tasks (`?status=`, `?type=`, `?limit=`) |

**Request body for `POST /api/tasks`:**

```json
{
  "task_type": "backup",
  "parameters": { "path": "/data" },
  "priority": "high"
}
```

**Responses:** `202` accepted, `400` invalid JSON, `403` rejected by policy, `404` task not found.

Example with `curl`:

```bash
curl -X POST http://localhost:5000/api/tasks \
  -H "Content-Type: application/json" \
  -d '{"task_type":"deploy","parameters":{"app":"shop"},"priority":"medium"}'
```

---

## Policy rules

Defined in `config.yaml` and enforced by `policies/policy_engine.py`:

- `task_type` must be `backup`, `deploy`, or `cleanup`
- `priority` must be `high`, `medium`, or `low`
- `backup` and `cleanup` need an absolute `path` with no `..`
- Protected paths (such as `/`, `/etc`, `/boot`, `/usr`) are blocked
- `deploy` needs an `app` parameter

---

## Configuration

All settings are in `config.yaml`:

```yaml
redis:
  host: localhost
  port: 6379
api:
  port: 5000
worker:
  max_retries: 3
  retry_delay: 5
policies:
  blocked_paths: [/, /etc, /boot, /bin, /usr, /var, /root]
```

---

## How a task flows

1. **Submit:** the CLI sends the task to the API.
2. **Gate:** the policy engine approves or rejects it.
3. **Queue:** if approved, the API saves it in Redis and queues the job.
4. **Reply:** the API returns a task ID immediately.
5. **Run:** the worker takes the job, runs it, and retries on failure.
6. **Result:** the worker writes the status and result to Redis.
7. **Check:** `status` reads the result back through the API.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `cannot reach API` | Run `./start_platform.sh` and check `logs/api.log` |
| Task stays `queued` | The worker is not running, check `logs/worker.log` |
| Redis connection error | Run `redis-cli ping`, it should answer `PONG` |

---

## Roadmap

- [ ] Docker Compose setup (API, worker, Redis)
- [ ] API authentication (API keys or JWT)
- [ ] Scheduled tasks
- [ ] Monitoring with Prometheus and Grafana
- [ ] Policy rules with Open Policy Agent
- [ ] Unit tests with pytest

---

## Author

**Farhad Ali Zahid**
Building toward DevSecOps and AI Ops.

[

![LinkedIn](https://img.shields.io/badge/LinkedIn-Connect-0A66C2?style=for-the-badge&logo=linkedin&logoColor=white)

](https://www.linkedin.com/in/farhad-ali-zahid-99a846446)

<p align="center">If you found this useful, give it a star.</p>

<p align="center">
  <img src="https://capsule-render.vercel.app/api?type=waving&color=0f172a&height=120&section=footer" width="100%" alt="footer">
</p>
