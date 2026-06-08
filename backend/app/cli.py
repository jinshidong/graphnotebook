from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any

import httpx

from .models import EdgeType, NodeStatus, NodeType

DEFAULT_BASE_URL = "http://127.0.0.1:8000"
READ_ACTIONS = {
    "health",
    "list_workspaces",
    "get_graph",
    "search_nodes",
    "list_thread_entries",
}
WRITE_ACTIONS = {
    "create_workspace",
    "create_node",
    "update_node",
    "delete_node",
    "create_edge",
    "update_edge",
    "delete_edge",
    "append_thread",
}


class CliError(Exception):
    pass


class NotebookClient:
    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.rstrip("/")

    def request(self, method: str, path: str, payload: dict[str, Any] | None = None) -> Any:
        try:
            response = httpx.request(
                method,
                f"{self.base_url}{path}",
                json=payload,
                timeout=10,
                trust_env=False,
            )
        except httpx.RequestError as exc:
            raise CliError(f"Cannot reach notebook API at {self.base_url}: {exc}") from exc

        if response.status_code >= 400:
            raise CliError(f"{response.status_code}: {read_error_detail(response)}")
        if response.status_code == 204:
            return None
        return response.json()

    def get(self, path: str) -> Any:
        return self.request("GET", path)

    def post(self, path: str, payload: dict[str, Any]) -> Any:
        return self.request("POST", path, payload)

    def patch(self, path: str, payload: dict[str, Any]) -> Any:
        return self.request("PATCH", path, payload)

    def delete(self, path: str) -> Any:
        return self.request("DELETE", path)


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    client = NotebookClient(args.base_url or os.environ.get("NOTEBOOK_API_BASE", DEFAULT_BASE_URL))

    try:
        result = args.handler(client, args)
    except CliError as exc:
        print(f"notebook-cli: {exc}", file=sys.stderr)
        return 1

    if result is not None:
        emit(result, args.json)
    return 0


def build_parser() -> argparse.ArgumentParser:
    output_parent = argparse.ArgumentParser(add_help=False)
    output_parent.add_argument("--json", action="store_true", help="print raw JSON")

    parser = argparse.ArgumentParser(
        prog="python -m app.cli",
        description="CLI client for the local Notebook Graph API.",
    )
    parser.add_argument(
        "--base-url",
        default=None,
        help=f"API base URL, or NOTEBOOK_API_BASE. Default: {DEFAULT_BASE_URL}",
    )
    parser.set_defaults(json=False)
    subparsers = parser.add_subparsers(dest="command", required=True)

    health = subparsers.add_parser("health", parents=[output_parent], help="check API health")
    health.set_defaults(handler=cmd_health)

    workspaces = subparsers.add_parser(
        "workspaces",
        aliases=["ws"],
        parents=[output_parent],
        help="list workspaces",
    )
    workspaces.set_defaults(handler=cmd_workspaces)

    create_workspace = subparsers.add_parser(
        "create-workspace",
        parents=[output_parent],
        help="create a workspace",
    )
    create_workspace.add_argument("name")
    create_workspace.set_defaults(handler=cmd_create_workspace)

    graph = subparsers.add_parser("graph", parents=[output_parent], help="show graph summary")
    add_workspace_arg(graph)
    graph.set_defaults(handler=cmd_graph)

    nodes = subparsers.add_parser("nodes", parents=[output_parent], help="list nodes")
    add_workspace_arg(nodes)
    nodes.add_argument("--type", choices=enum_values(NodeType))
    nodes.add_argument("--status", choices=enum_values(NodeStatus))
    nodes.add_argument("--tag")
    nodes.add_argument("--search")
    nodes.set_defaults(handler=cmd_nodes)

    add_node = subparsers.add_parser(
        "add-node",
        aliases=["add"],
        parents=[output_parent],
        help="create a node",
    )
    add_workspace_arg(add_node)
    add_node.add_argument("title")
    add_node.add_argument("--body", default="")
    add_node.add_argument("--type", choices=enum_values(NodeType), default=NodeType.task.value)
    add_node.add_argument("--status", choices=enum_values(NodeStatus), default=NodeStatus.backlog.value)
    add_node.add_argument("--tag", action="append", default=[])
    add_node.add_argument("--x", type=float, default=0)
    add_node.add_argument("--y", type=float, default=0)
    add_node.set_defaults(handler=cmd_add_node)

    update_node = subparsers.add_parser(
        "update-node",
        parents=[output_parent],
        help="update a node by full id, id prefix, or exact title",
    )
    add_workspace_arg(update_node)
    update_node.add_argument("node")
    update_node.add_argument("--title")
    update_node.add_argument("--body")
    update_node.add_argument("--type", choices=enum_values(NodeType))
    update_node.add_argument("--status", choices=enum_values(NodeStatus))
    update_node.add_argument("--tag", action="append")
    update_node.add_argument("--clear-tags", action="store_true")
    update_node.add_argument("--x", type=float)
    update_node.add_argument("--y", type=float)
    update_node.set_defaults(handler=cmd_update_node)

    delete_node = subparsers.add_parser(
        "delete-node",
        parents=[output_parent],
        help="delete a node by full id, id prefix, or exact title",
    )
    add_workspace_arg(delete_node)
    delete_node.add_argument("node")
    delete_node.set_defaults(handler=cmd_delete_node)

    edges = subparsers.add_parser("edges", parents=[output_parent], help="list edges")
    add_workspace_arg(edges)
    edges.set_defaults(handler=cmd_edges)

    link = subparsers.add_parser(
        "link",
        aliases=["add-edge"],
        parents=[output_parent],
        help="create an edge between two nodes",
    )
    add_workspace_arg(link)
    link.add_argument("source")
    link.add_argument("target")
    link.add_argument("--type", choices=enum_values(EdgeType), default=EdgeType.depends_on.value)
    link.add_argument("--label", default="")
    link.set_defaults(handler=cmd_link)

    update_edge = subparsers.add_parser("update-edge", parents=[output_parent], help="update an edge")
    update_edge.add_argument("edge_id")
    update_edge.add_argument("--type", choices=enum_values(EdgeType))
    update_edge.add_argument("--label")
    update_edge.set_defaults(handler=cmd_update_edge)

    delete_edge = subparsers.add_parser("delete-edge", parents=[output_parent], help="delete an edge")
    delete_edge.add_argument("edge_id")
    delete_edge.set_defaults(handler=cmd_delete_edge)

    thread = subparsers.add_parser(
        "thread",
        parents=[output_parent],
        help="list entries for a thread node",
    )
    add_workspace_arg(thread)
    thread.add_argument("node")
    thread.set_defaults(handler=cmd_thread)

    append_thread = subparsers.add_parser(
        "append-thread",
        aliases=["append"],
        parents=[output_parent],
        help="append an entry to a thread node",
    )
    add_workspace_arg(append_thread)
    append_thread.add_argument("node")
    append_thread.add_argument("body", nargs="?")
    append_thread.add_argument("--stdin", action="store_true", help="read entry body from stdin")
    append_thread.set_defaults(handler=cmd_append_thread)

    read = subparsers.add_parser(
        "read",
        parents=[output_parent],
        help="run read-only JSON actions for LLM/agent integrations",
    )
    read.add_argument("--input", "-i", help="JSON read action object, or array of objects")
    read.add_argument("--schema", action="store_true", help="print the read JSON contract")
    read.set_defaults(handler=cmd_read)

    write = subparsers.add_parser(
        "write",
        parents=[output_parent],
        help="run write JSON actions for LLM/agent integrations",
    )
    write.add_argument("--input", "-i", help="JSON write action object, or array of objects")
    write.add_argument("--schema", action="store_true", help="print the write JSON contract")
    write.set_defaults(handler=cmd_write)

    agent = subparsers.add_parser(
        "agent",
        parents=[output_parent],
        help="run any JSON action for LLM/agent integrations; prefer read/write",
    )
    agent.add_argument("--input", "-i", help="JSON action object, or array of action objects")
    agent.add_argument("--schema", action="store_true", help="print the JSON action contract")
    agent.set_defaults(handler=cmd_agent)

    return parser


def add_workspace_arg(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--workspace", "-w", default="default", help="workspace id, default: default")


def cmd_health(client: NotebookClient, _args: argparse.Namespace) -> dict[str, Any]:
    return client.get("/api/health")


def cmd_workspaces(client: NotebookClient, args: argparse.Namespace) -> Any:
    workspaces = client.get("/api/workspaces")
    if args.json:
        return workspaces
    return table(
        ["id", "name", "created"],
        [[workspace["id"], workspace["name"], workspace["created_at"]] for workspace in workspaces],
    )


def cmd_create_workspace(client: NotebookClient, args: argparse.Namespace) -> dict[str, Any]:
    return client.post("/api/workspaces", {"name": args.name})


def cmd_graph(client: NotebookClient, args: argparse.Namespace) -> Any:
    graph = get_graph(client, args.workspace)
    if args.json:
        return graph
    lines = [
        f"workspace: {graph['workspace']['name']} ({graph['workspace']['id']})",
        f"nodes: {len(graph['nodes'])}",
        f"edges: {len(graph['edges'])}",
    ]
    return "\n".join(lines)


def cmd_nodes(client: NotebookClient, args: argparse.Namespace) -> Any:
    graph = get_graph(client, args.workspace)
    nodes = filter_nodes(graph["nodes"], args)
    if args.json:
        return nodes
    return format_nodes(nodes)


def cmd_add_node(client: NotebookClient, args: argparse.Namespace) -> dict[str, Any]:
    return client.post(
        f"/api/workspaces/{args.workspace}/nodes",
        {
            "title": args.title,
            "body": args.body,
            "type": args.type,
            "status": args.status,
            "tags": parse_tags(args.tag),
            "x": args.x,
            "y": args.y,
        },
    )


def cmd_update_node(client: NotebookClient, args: argparse.Namespace) -> dict[str, Any]:
    node_id = resolve_node_ref(client, args.workspace, args.node)
    payload: dict[str, Any] = {}
    for key in ["title", "body", "type", "status", "x", "y"]:
        value = getattr(args, key)
        if value is not None:
            payload[key] = value
    if args.clear_tags:
        payload["tags"] = []
    elif args.tag is not None:
        payload["tags"] = parse_tags(args.tag)
    if not payload:
        raise CliError("No node updates provided.")
    return client.patch(f"/api/nodes/{node_id}", payload)


def cmd_delete_node(client: NotebookClient, args: argparse.Namespace) -> str:
    node_id = resolve_node_ref(client, args.workspace, args.node)
    client.delete(f"/api/nodes/{node_id}")
    return f"deleted node {node_id}"


def cmd_edges(client: NotebookClient, args: argparse.Namespace) -> Any:
    graph = get_graph(client, args.workspace)
    if args.json:
        return graph["edges"]
    nodes_by_id = {node["id"]: node for node in graph["nodes"]}
    rows = []
    for edge in graph["edges"]:
        rows.append(
            [
                short_id(edge["id"]),
                edge["type"],
                node_label(nodes_by_id, edge["source_id"]),
                node_label(nodes_by_id, edge["target_id"]),
                edge["label"],
            ]
        )
    return table(["id", "type", "source", "target", "label"], rows)


def cmd_link(client: NotebookClient, args: argparse.Namespace) -> dict[str, Any]:
    source_id = resolve_node_ref(client, args.workspace, args.source)
    target_id = resolve_node_ref(client, args.workspace, args.target)
    return client.post(
        f"/api/workspaces/{args.workspace}/edges",
        {
            "source_id": source_id,
            "target_id": target_id,
            "type": args.type,
            "label": args.label,
        },
    )


def cmd_update_edge(client: NotebookClient, args: argparse.Namespace) -> dict[str, Any]:
    payload: dict[str, Any] = {}
    if args.type is not None:
        payload["type"] = args.type
    if args.label is not None:
        payload["label"] = args.label
    if not payload:
        raise CliError("No edge updates provided.")
    return client.patch(f"/api/edges/{args.edge_id}", payload)


def cmd_delete_edge(client: NotebookClient, args: argparse.Namespace) -> str:
    client.delete(f"/api/edges/{args.edge_id}")
    return f"deleted edge {args.edge_id}"


def cmd_thread(client: NotebookClient, args: argparse.Namespace) -> Any:
    node_id = resolve_node_ref(client, args.workspace, args.node)
    entries = client.get(f"/api/nodes/{node_id}/thread-entries")
    if args.json:
        return entries
    return table(
        ["id", "created", "body"],
        [[short_id(entry["id"]), entry["created_at"], entry["body"]] for entry in entries],
    )


def cmd_append_thread(client: NotebookClient, args: argparse.Namespace) -> dict[str, Any]:
    node_id = resolve_node_ref(client, args.workspace, args.node)
    if args.stdin:
        body = sys.stdin.read().strip()
    else:
        body = (args.body or "").strip()
    if not body:
        raise CliError("Thread entry body is required.")
    return client.post(f"/api/nodes/{node_id}/thread-entries", {"body": body})


def cmd_agent(client: NotebookClient, args: argparse.Namespace) -> dict[str, Any]:
    args.json = True
    if args.schema:
        return agent_schema()

    return run_agent_payload(client, args, allowed_actions=None, interface_name="agent")


def cmd_read(client: NotebookClient, args: argparse.Namespace) -> dict[str, Any]:
    args.json = True
    if args.schema:
        return scoped_schema("read", READ_ACTIONS, read_action_schema())

    return run_agent_payload(client, args, allowed_actions=READ_ACTIONS, interface_name="read")


def cmd_write(client: NotebookClient, args: argparse.Namespace) -> dict[str, Any]:
    args.json = True
    if args.schema:
        return scoped_schema("write", WRITE_ACTIONS, write_action_schema())

    return run_agent_payload(client, args, allowed_actions=WRITE_ACTIONS, interface_name="write")


def run_agent_payload(
    client: NotebookClient,
    args: argparse.Namespace,
    allowed_actions: set[str] | None,
    interface_name: str,
) -> dict[str, Any]:
    raw_input = args.input if args.input is not None else sys.stdin.read()
    if not raw_input.strip():
        raise CliError(f"{interface_name} input JSON is required. Use --schema to inspect the contract.")
    try:
        payload = json.loads(raw_input)
    except json.JSONDecodeError as exc:
        raise CliError(f"Invalid JSON input: {exc}") from exc

    if isinstance(payload, list):
        results = [
            run_agent_action(client, action, allowed_actions, interface_name)
            for action in payload
        ]
        return {"ok": True, "results": results}
    if isinstance(payload, dict):
        return {
            "ok": True,
            "result": run_agent_action(client, payload, allowed_actions, interface_name),
        }
    raise CliError("Agent input must be a JSON object or array of objects.")


def run_agent_action(
    client: NotebookClient,
    payload: dict[str, Any],
    allowed_actions: set[str] | None,
    interface_name: str,
) -> Any:
    action = payload.get("action")
    if not isinstance(action, str):
        raise CliError("Agent action must include a string 'action' field.")
    if allowed_actions is not None and action not in allowed_actions:
        raise CliError(f"Action '{action}' is not allowed through the {interface_name} interface.")

    workspace_id = str(payload.get("workspace_id") or "default")

    if action == "health":
        return client.get("/api/health")
    if action == "list_workspaces":
        return client.get("/api/workspaces")
    if action == "create_workspace":
        return client.post("/api/workspaces", {"name": require_str(payload, "name")})
    if action == "get_graph":
        return get_graph(client, workspace_id)
    if action == "search_nodes":
        graph = get_graph(client, workspace_id)
        args = argparse.Namespace(
            type=payload.get("type"),
            status=payload.get("status"),
            tag=payload.get("tag"),
            search=payload.get("query"),
        )
        return filter_nodes(graph["nodes"], args)
    if action == "create_node":
        return client.post(
            f"/api/workspaces/{workspace_id}/nodes",
            {
                "title": require_str(payload, "title"),
                "body": str(payload.get("body") or ""),
                "type": str(payload.get("type") or NodeType.task.value),
                "status": str(payload.get("status") or NodeStatus.backlog.value),
                "tags": agent_tags(payload.get("tags", [])),
                "x": float(payload.get("x", 0)),
                "y": float(payload.get("y", 0)),
            },
        )
    if action == "update_node":
        node_id = resolve_node_ref(client, workspace_id, require_str(payload, "node"))
        patch = pick_present(payload, ["title", "body", "type", "status", "x", "y"])
        if "tags" in payload:
            patch["tags"] = agent_tags(payload["tags"])
        if not patch:
            raise CliError("update_node requires at least one mutable field.")
        return client.patch(f"/api/nodes/{node_id}", patch)
    if action == "delete_node":
        node_id = resolve_node_ref(client, workspace_id, require_str(payload, "node"))
        client.delete(f"/api/nodes/{node_id}")
        return {"deleted_node_id": node_id}
    if action == "create_edge":
        source_id = resolve_node_ref(client, workspace_id, require_str(payload, "source"))
        target_id = resolve_node_ref(client, workspace_id, require_str(payload, "target"))
        return client.post(
            f"/api/workspaces/{workspace_id}/edges",
            {
                "source_id": source_id,
                "target_id": target_id,
                "type": str(payload.get("type") or EdgeType.depends_on.value),
                "label": str(payload.get("label") or ""),
            },
        )
    if action == "update_edge":
        patch = pick_present(payload, ["type", "label"])
        if not patch:
            raise CliError("update_edge requires type or label.")
        return client.patch(f"/api/edges/{require_str(payload, 'edge_id')}", patch)
    if action == "delete_edge":
        edge_id = require_str(payload, "edge_id")
        client.delete(f"/api/edges/{edge_id}")
        return {"deleted_edge_id": edge_id}
    if action == "list_thread_entries":
        node_id = resolve_node_ref(client, workspace_id, require_str(payload, "node"))
        return client.get(f"/api/nodes/{node_id}/thread-entries")
    if action == "append_thread":
        node_id = resolve_node_ref(client, workspace_id, require_str(payload, "node"))
        return client.post(
            f"/api/nodes/{node_id}/thread-entries",
            {"body": require_str(payload, "body")},
        )

    raise CliError(f"Unknown agent action: {action}")


def agent_schema() -> dict[str, Any]:
    return {
        "purpose": "Stable JSON-in/JSON-out CLI contract for LLM or agent access.",
        "recommended_commands": {
            "read": "cd /home/shidongjin/notebook/backend && source ../.venv/bin/activate && python -m app.cli read --input '<json>'",
            "write": "cd /home/shidongjin/notebook/backend && source ../.venv/bin/activate && python -m app.cli write --input '<json>'",
        },
        "legacy_any_action_command": "cd /home/shidongjin/notebook/backend && source ../.venv/bin/activate && python -m app.cli agent --input '<json>'",
        "base_url": {
            "default": DEFAULT_BASE_URL,
            "override": "NOTEBOOK_API_BASE or --base-url",
        },
        "defaults": {
            "workspace_id": "default",
            "node_type": NodeType.task.value,
            "node_status": NodeStatus.backlog.value,
            "edge_type": EdgeType.depends_on.value,
        },
        "node_ref": "Fields named node/source/target accept a full node id, a unique id prefix, or an exact node title.",
        "interfaces": {
            "read": scoped_schema("read", READ_ACTIONS, read_action_schema()),
            "write": scoped_schema("write", WRITE_ACTIONS, write_action_schema()),
        },
        "batching": "Pass an array of action objects to execute multiple actions in order.",
    }


def scoped_schema(
    interface_name: str,
    allowed_actions: set[str],
    actions: dict[str, Any],
) -> dict[str, Any]:
    return {
        "interface": interface_name,
        "allowed_actions": sorted(allowed_actions),
        "command": f"python -m app.cli {interface_name} --input '<json>'",
        "schema_command": f"python -m app.cli {interface_name} --schema",
        "actions": actions,
        "batching": "Input can be a single action object or an array of action objects.",
    }


def read_action_schema() -> dict[str, Any]:
    return {
        "health": {},
        "list_workspaces": {},
        "get_graph": {"workspace_id": "optional string"},
        "search_nodes": {
            "workspace_id": "optional string",
            "query": "optional title/body substring",
            "type": enum_values(NodeType),
            "status": enum_values(NodeStatus),
            "tag": "optional substring",
        },
        "list_thread_entries": {"workspace_id": "optional string", "node": "thread node ref"},
    }


def write_action_schema() -> dict[str, Any]:
    return {
        "create_workspace": {"name": "string"},
        "create_node": {
            "workspace_id": "optional string",
            "title": "string",
            "body": "optional string",
            "type": enum_values(NodeType),
            "status": enum_values(NodeStatus),
            "tags": "optional string or string[]",
            "x": "optional number",
            "y": "optional number",
        },
        "update_node": {
            "workspace_id": "optional string",
            "node": "node ref",
            "title": "optional string",
            "body": "optional string",
            "type": enum_values(NodeType),
            "status": enum_values(NodeStatus),
            "tags": "optional string or string[]",
            "x": "optional number",
            "y": "optional number",
        },
        "delete_node": {"workspace_id": "optional string", "node": "node ref"},
        "create_edge": {
            "workspace_id": "optional string",
            "source": "node ref",
            "target": "node ref",
            "type": enum_values(EdgeType),
            "label": "optional string",
        },
        "update_edge": {
            "edge_id": "full edge id",
            "type": enum_values(EdgeType),
            "label": "optional string",
        },
        "delete_edge": {"edge_id": "full edge id"},
        "append_thread": {
            "workspace_id": "optional string",
            "node": "thread node ref",
            "body": "string",
        },
    }


def get_graph(client: NotebookClient, workspace_id: str) -> dict[str, Any]:
    return client.get(f"/api/workspaces/{workspace_id}/graph")


def resolve_node_ref(client: NotebookClient, workspace_id: str, ref: str) -> str:
    graph = get_graph(client, workspace_id)
    nodes = graph["nodes"]

    exact_id = [node for node in nodes if node["id"] == ref]
    if exact_id:
        return exact_id[0]["id"]

    prefix = [node for node in nodes if node["id"].startswith(ref)]
    if len(prefix) == 1:
        return prefix[0]["id"]
    if len(prefix) > 1:
        raise CliError(f"Node id prefix '{ref}' matches multiple nodes.")

    title = [node for node in nodes if node["title"] == ref]
    if len(title) == 1:
        return title[0]["id"]
    if len(title) > 1:
        raise CliError(f"Node title '{ref}' matches multiple nodes.")

    raise CliError(f"Node not found in workspace '{workspace_id}': {ref}")


def filter_nodes(nodes: list[dict[str, Any]], args: argparse.Namespace) -> list[dict[str, Any]]:
    filtered = nodes
    if args.type:
        filtered = [node for node in filtered if node["type"] == args.type]
    if args.status:
        filtered = [node for node in filtered if node["status"] == args.status]
    if args.tag:
        wanted_tag = args.tag.lower()
        filtered = [
            node
            for node in filtered
            if any(wanted_tag in tag.lower() for tag in node.get("tags", []))
        ]
    if args.search:
        needle = args.search.lower()
        filtered = [
            node
            for node in filtered
            if needle in node["title"].lower() or needle in node.get("body", "").lower()
        ]
    return filtered


def format_nodes(nodes: list[dict[str, Any]]) -> str:
    return table(
        ["id", "type", "status", "title", "tags"],
        [
            [
                short_id(node["id"]),
                node["type"],
                node["status"],
                node["title"],
                ", ".join(node.get("tags", [])),
            ]
            for node in nodes
        ],
    )


def parse_tags(values: list[str]) -> list[str]:
    tags: list[str] = []
    seen: set[str] = set()
    for value in values:
        for tag in value.replace("，", ",").split(","):
            tag = tag.strip()
            if tag and tag not in seen:
                tags.append(tag)
                seen.add(tag)
    return tags


def agent_tags(value: Any) -> list[str]:
    if isinstance(value, str):
        return parse_tags([value])
    if isinstance(value, list):
        return parse_tags([str(item) for item in value])
    raise CliError("tags must be a string or array of strings.")


def require_str(payload: dict[str, Any], key: str) -> str:
    value = payload.get(key)
    if value is None or str(value).strip() == "":
        raise CliError(f"Missing required field: {key}")
    return str(value)


def pick_present(payload: dict[str, Any], keys: list[str]) -> dict[str, Any]:
    return {key: payload[key] for key in keys if key in payload}


def enum_values(enum_type: Any) -> list[str]:
    return [item.value for item in enum_type]


def emit(result: Any, as_json: bool) -> None:
    if as_json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(result)


def table(headers: list[str], rows: list[list[Any]]) -> str:
    rendered_rows = [[clip(str(value)) for value in row] for row in rows]
    widths = [
        max(len(header), *(len(row[index]) for row in rendered_rows)) if rendered_rows else len(header)
        for index, header in enumerate(headers)
    ]
    header_line = "  ".join(header.ljust(widths[index]) for index, header in enumerate(headers))
    divider = "  ".join("-" * width for width in widths)
    body = [
        "  ".join(value.ljust(widths[index]) for index, value in enumerate(row))
        for row in rendered_rows
    ]
    return "\n".join([header_line, divider, *body])


def short_id(value: str) -> str:
    return value[:10]


def node_label(nodes_by_id: dict[str, dict[str, Any]], node_id: str) -> str:
    node = nodes_by_id.get(node_id)
    if not node:
        return short_id(node_id)
    return f"{short_id(node_id)} {node['title']}"


def clip(value: str, limit: int = 42) -> str:
    value = value.replace("\n", " ")
    if len(value) <= limit:
        return value
    return value[: limit - 1] + "…"


def read_error_detail(response: httpx.Response) -> str:
    try:
        body = response.json()
    except ValueError:
        return response.text
    detail = body.get("detail") if isinstance(body, dict) else body
    return json.dumps(detail, ensure_ascii=False) if not isinstance(detail, str) else detail


if __name__ == "__main__":
    raise SystemExit(main())
