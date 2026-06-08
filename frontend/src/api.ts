import type {
  EdgeCreatePayload,
  EdgePatchPayload,
  GraphEdge,
  GraphNode,
  GraphPayload,
  NodeCreatePayload,
  NodePatchPayload,
  ThreadEntry,
  Workspace
} from "./types";

const API_BASE = import.meta.env.VITE_API_BASE ?? "";

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init.headers ?? {})
    }
  });

  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `${response.status} ${response.statusText}`);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return response.json() as Promise<T>;
}

export const api = {
  listWorkspaces: () => request<Workspace[]>("/api/workspaces"),
  createWorkspace: (name: string) =>
    request<Workspace>("/api/workspaces", {
      method: "POST",
      body: JSON.stringify({ name })
    }),
  getGraph: (workspaceId: string) => request<GraphPayload>(`/api/workspaces/${workspaceId}/graph`),
  createNode: (workspaceId: string, payload: NodeCreatePayload) =>
    request<GraphNode>(`/api/workspaces/${workspaceId}/nodes`, {
      method: "POST",
      body: JSON.stringify(payload)
    }),
  updateNode: (nodeId: string, payload: NodePatchPayload) =>
    request<GraphNode>(`/api/nodes/${nodeId}`, {
      method: "PATCH",
      body: JSON.stringify(payload)
    }),
  deleteNode: (nodeId: string) =>
    request<void>(`/api/nodes/${nodeId}`, {
      method: "DELETE"
    }),
  createEdge: (workspaceId: string, payload: EdgeCreatePayload) =>
    request<GraphEdge>(`/api/workspaces/${workspaceId}/edges`, {
      method: "POST",
      body: JSON.stringify(payload)
    }),
  updateEdge: (edgeId: string, payload: EdgePatchPayload) =>
    request<GraphEdge>(`/api/edges/${edgeId}`, {
      method: "PATCH",
      body: JSON.stringify(payload)
    }),
  deleteEdge: (edgeId: string) =>
    request<void>(`/api/edges/${edgeId}`, {
      method: "DELETE"
    }),
  listThreadEntries: (nodeId: string) =>
    request<ThreadEntry[]>(`/api/nodes/${nodeId}/thread-entries`),
  createThreadEntry: (nodeId: string, body: string) =>
    request<ThreadEntry>(`/api/nodes/${nodeId}/thread-entries`, {
      method: "POST",
      body: JSON.stringify({ body })
    })
};
