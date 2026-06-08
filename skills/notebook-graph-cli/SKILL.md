---
name: notebook-graph-cli
description: Use this skill when Codex needs to read, search, create, update, or connect items in the local `/home/shidongjin/notebook` directed-graph TODO/notes/threads system, especially when a user mentions notebook graph data, project/task/note/thread/module nodes, edge links, the read/write CLI, or LLM/agent access to that notebook system.
---

# Notebook Graph CLI

## Overview

Use the local Notebook Graph CLI to access the user's directed-graph TODO / notes / threads system. Prefer the bundled wrapper script so commands run from the correct project directory and virtualenv.

Wrapper:

```bash
/home/shidongjin/.codex/skills/notebook-graph-cli/scripts/notebook-cli <subcommand> ...
```

Default API target: `http://127.0.0.1:8000`. Override with `NOTEBOOK_API_BASE` or `--base-url` when needed.

## Workflow

1. Check API health before relying on the system:

```bash
/home/shidongjin/.codex/skills/notebook-graph-cli/scripts/notebook-cli read --input '{"action":"health"}'
```

2. Use `read` for all inspection. It is JSON-in/JSON-out and cannot mutate data.
3. Use `write` only when the user asks to create, update, delete, link, or append.
4. For ambiguous node references, search/read first. Fields named `node`, `source`, and `target` accept a full node id, a unique id prefix, or an exact node title.

## Read Interface

Get the allowed read contract:

```bash
/home/shidongjin/.codex/skills/notebook-graph-cli/scripts/notebook-cli read --schema
```

Common read calls:

```bash
/home/shidongjin/.codex/skills/notebook-graph-cli/scripts/notebook-cli read --input '{"action":"list_workspaces"}'
/home/shidongjin/.codex/skills/notebook-graph-cli/scripts/notebook-cli read --input '{"action":"get_graph","workspace_id":"default"}'
/home/shidongjin/.codex/skills/notebook-graph-cli/scripts/notebook-cli read --input '{"action":"search_nodes","query":"ablation"}'
/home/shidongjin/.codex/skills/notebook-graph-cli/scripts/notebook-cli read --input '{"action":"list_thread_entries","node":"实验记录"}'
```

Allowed read actions: `health`, `list_workspaces`, `get_graph`, `search_nodes`, `list_thread_entries`.

## Write Interface

Get the allowed write contract:

```bash
/home/shidongjin/.codex/skills/notebook-graph-cli/scripts/notebook-cli write --schema
```

Common write calls:

```bash
/home/shidongjin/.codex/skills/notebook-graph-cli/scripts/notebook-cli write --input '{"action":"create_node","title":"跑 ablation","type":"task","status":"active","tags":["exp","paper"]}'
/home/shidongjin/.codex/skills/notebook-graph-cli/scripts/notebook-cli write --input '{"action":"create_edge","source":"Shared module","target":"Project A","type":"references"}'
/home/shidongjin/.codex/skills/notebook-graph-cli/scripts/notebook-cli write --input '{"action":"append_thread","node":"实验记录","body":"今天完成第一轮实验"}'
```

Allowed write actions: `create_workspace`, `create_node`, `update_node`, `delete_node`, `create_edge`, `update_edge`, `delete_edge`, `append_thread`.

Batch writes are allowed by passing an array of action objects. Execute batch writes only when all actions are intentionally part of one user request.

## Safety

- Never use `write` for exploratory reads.
- Read before writing when target nodes might be ambiguous.
- If a destructive action (`delete_node`, `delete_edge`) is requested by the user, resolve and mention the target clearly.
- Do not access `backend/notebook.db` directly; use the CLI so the API remains the source of truth.
- If health fails because the backend is not running, start or ask to start the backend with:

```bash
cd /home/shidongjin/notebook/backend
source ../.venv/bin/activate
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```
