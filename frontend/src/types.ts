export const NODE_TYPES = ["project", "task", "note", "thread", "module"] as const;
export const NODE_STATUSES = ["backlog", "active", "blocked", "done", "archived"] as const;
export const EDGE_TYPES = ["depends_on", "references", "continues"] as const;

export type NodeType = (typeof NODE_TYPES)[number];
export type NodeStatus = (typeof NODE_STATUSES)[number];
export type EdgeType = (typeof EDGE_TYPES)[number];

export interface Workspace {
  id: string;
  name: string;
  created_at: string;
  updated_at: string;
}

export interface GraphNode {
  id: string;
  workspace_id: string;
  type: NodeType;
  title: string;
  body: string;
  status: NodeStatus;
  tags: string[];
  x: number;
  y: number;
  created_at: string;
  updated_at: string;
}

export interface GraphEdge {
  id: string;
  workspace_id: string;
  source_id: string;
  target_id: string;
  type: EdgeType;
  label: string;
  created_at: string;
}

export interface GraphPayload {
  workspace: Workspace;
  nodes: GraphNode[];
  edges: GraphEdge[];
}

export interface ThreadEntry {
  id: string;
  node_id: string;
  body: string;
  created_at: string;
}

export type NodeCreatePayload = Pick<
  GraphNode,
  "type" | "title" | "body" | "status" | "tags" | "x" | "y"
>;

export type NodePatchPayload = Partial<NodeCreatePayload>;

export interface EdgeCreatePayload {
  source_id: string;
  target_id: string;
  type: EdgeType;
  label?: string;
}

export interface EdgePatchPayload {
  type?: EdgeType;
  label?: string;
}
