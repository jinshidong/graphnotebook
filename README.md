# Notebook Graph

本地单人版有向图 TODO / 笔记 / threads 工作台。

## 运行

后端：

```bash
cd /home/shidongjin/notebook
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
cd backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

前端：

```bash
cd /home/shidongjin/notebook/frontend
npm install
npm run dev
```

浏览器打开 `http://127.0.0.1:5173`。

## CLI / 大模型接入

CLI 通过后端 HTTP API 访问系统，默认连接 `http://127.0.0.1:8000`。可以用 `NOTEBOOK_API_BASE` 或 `--base-url` 改地址。

普通命令：

```bash
cd /home/shidongjin/notebook/backend
source ../.venv/bin/activate

python -m app.cli workspaces
python -m app.cli nodes --workspace default
python -m app.cli add-node "复用中间模块" --type module --tag reusable
python -m app.cli link "复用中间模块" "某个项目标题" --type references
python -m app.cli append-thread "实验记录" "今天完成第一轮实验"
```

给大模型/agent 使用时，推荐分成读取和写入两个 JSON 接口：

```bash
cd /home/shidongjin/notebook/backend
source ../.venv/bin/activate

python -m app.cli read --schema
python -m app.cli write --schema

python -m app.cli read --input '{"action":"search_nodes","query":"ablation"}'

python -m app.cli write --input '{"action":"create_node","title":"跑 ablation","type":"task","status":"active","tags":["exp","paper"]}'

python -m app.cli write --input '[
  {"action":"create_node","title":"Project A","type":"project"},
  {"action":"create_node","title":"Shared module","type":"module","tags":["reusable"]},
  {"action":"create_edge","source":"Shared module","target":"Project A","type":"references"}
]'
```

`read` 只允许 `health`、`list_workspaces`、`get_graph`、`search_nodes`、`list_thread_entries`。`write` 只允许创建、更新、删除、追加 thread 等写入动作。旧的 `agent` 子命令仍保留兼容，但给大模型接入时优先使用 `read` / `write`，权限边界更清楚。

`node` / `source` / `target` 这些字段可以传完整节点 id、唯一 id 前缀，或精确标题。

## 验证

```bash
cd /home/shidongjin/notebook/backend
PYTHONPATH=. pytest

cd /home/shidongjin/notebook/frontend
npm run build
```
