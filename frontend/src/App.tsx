import {
  Background,
  Controls,
  Handle,
  MarkerType,
  MiniMap,
  Position,
  ReactFlow,
  ReactFlowProvider,
  useReactFlow,
  type Connection,
  type Edge,
  type Node,
  type NodeChange,
  type NodeProps
} from "@xyflow/react";
import {
  Archive,
  CheckCircle2,
  Circle,
  GitBranch,
  Layers3,
  Link2,
  MessageSquarePlus,
  Plus,
  RefreshCw,
  Save,
  Search,
  Trash2,
  X
} from "lucide-react";
import {
  memo,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type Dispatch,
  type FormEvent,
  type SetStateAction
} from "react";
import { api } from "./api";
import {
  EDGE_TYPES,
  NODE_STATUSES,
  NODE_TYPES,
  type EdgePatchPayload,
  type EdgeType,
  type GraphEdge,
  type GraphNode,
  type NodePatchPayload,
  type NodeStatus,
  type NodeType,
  type ThreadEntry,
  type Workspace
} from "./types";

const NODE_META: Record<NodeType, { label: string; className: string }> = {
  project: { label: "项目", className: "typeProject" },
  task: { label: "TODO", className: "typeTask" },
  note: { label: "笔记", className: "typeNote" },
  thread: { label: "Thread", className: "typeThread" },
  module: { label: "复用模块", className: "typeModule" }
};

const STATUS_META: Record<NodeStatus, { label: string; className: string }> = {
  backlog: { label: "待整理", className: "statusBacklog" },
  active: { label: "进行中", className: "statusActive" },
  blocked: { label: "阻塞", className: "statusBlocked" },
  done: { label: "完成", className: "statusDone" },
  archived: { label: "归档", className: "statusArchived" }
};

const EDGE_META: Record<EdgeType, { label: string; color: string }> = {
  depends_on: { label: "依赖", color: "#2563eb" },
  references: { label: "引用", color: "#0f766e" },
  continues: { label: "延续", color: "#c2410c" }
};

type NotebookNodeData = {
  node: GraphNode;
  onInlineSave: (nodeId: string, payload: Pick<NodePatchPayload, "title" | "body">) => Promise<void>;
};

type NotebookEdgeData = {
  edge: GraphEdge;
};

type FlowNode = Node<NotebookNodeData, "notebook">;
type FlowEdge = Edge<NotebookEdgeData>;

const nodeTypes = {
  notebook: memo(function NotebookNode({ data, selected }: NodeProps<FlowNode>) {
    const node = data.node;
    const [draftTitle, setDraftTitle] = useState(node.title);
    const [draftBody, setDraftBody] = useState(node.body);

    useEffect(() => {
      setDraftTitle(node.title);
      setDraftBody(node.body);
    }, [node.id, node.title, node.body]);

    const saveInlineText = () => {
      const title = draftTitle.trim() || "未命名";
      if (title === node.title && draftBody === node.body) {
        return;
      }
      void data.onInlineSave(node.id, { title, body: draftBody });
    };

    return (
      <div className={`graphNode ${selected ? "isSelected" : ""}`}>
        <Handle type="target" position={Position.Top} className="nodeHandle nodeHandleTop" />
        <div className="nodeHeader">
          <span className={`badge ${NODE_META[node.type].className}`}>{NODE_META[node.type].label}</span>
          <span className={`badge ${STATUS_META[node.status].className}`}>
            {STATUS_META[node.status].label}
          </span>
        </div>
        <input
          className="nodeTitleInput nodrag nopan"
          value={draftTitle}
          onBlur={saveInlineText}
          onChange={(event) => setDraftTitle(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter") {
              event.currentTarget.blur();
            }
          }}
          onPointerDown={(event) => event.stopPropagation()}
          placeholder="未命名"
        />
        <textarea
          className="nodeBodyInput nodrag nopan"
          value={draftBody}
          onBlur={saveInlineText}
          onChange={(event) => setDraftBody(event.target.value)}
          onPointerDown={(event) => event.stopPropagation()}
          placeholder="添加正文"
          rows={3}
        />
        {node.tags.length ? (
          <div className="tagRow">
            {node.tags.slice(0, 3).map((tag) => (
              <span key={tag} className="tag">
                {tag}
              </span>
            ))}
          </div>
        ) : null}
        <Handle type="source" position={Position.Bottom} className="nodeHandle nodeHandleBottom" />
      </div>
    );
  })
};

function App() {
  return (
    <ReactFlowProvider>
      <NotebookBoard />
    </ReactFlowProvider>
  );
}

function NotebookBoard() {
  const { screenToFlowPosition, fitView } = useReactFlow();
  const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
  const [workspaceId, setWorkspaceId] = useState("default");
  const [apiNodes, setApiNodes] = useState<GraphNode[]>([]);
  const [apiEdges, setApiEdges] = useState<GraphEdge[]>([]);
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [selectedEdgeId, setSelectedEdgeId] = useState<string | null>(null);
  const [visibleTypes, setVisibleTypes] = useState<NodeType[]>([...NODE_TYPES]);
  const [visibleStatuses, setVisibleStatuses] = useState<NodeStatus[]>([...NODE_STATUSES]);
  const [tagFilter, setTagFilter] = useState("");
  const [newWorkspaceName, setNewWorkspaceName] = useState("");
  const [newNodeType, setNewNodeType] = useState<NodeType>("task");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const positionTimers = useRef<Record<string, number>>({});
  const showError = useCallback((message: string) => {
    setError(message || null);
  }, []);

  const selectedNode = useMemo(
    () => apiNodes.find((node) => node.id === selectedNodeId) ?? null,
    [apiNodes, selectedNodeId]
  );
  const selectedEdge = useMemo(
    () => apiEdges.find((edge) => edge.id === selectedEdgeId) ?? null,
    [apiEdges, selectedEdgeId]
  );

  const loadWorkspaces = useCallback(async () => {
    try {
      const list = await api.listWorkspaces();
      setWorkspaces(list);
      if (!list.some((workspace) => workspace.id === workspaceId) && list[0]) {
        setWorkspaceId(list[0].id);
      }
    } catch (err) {
      setError(toErrorMessage(err));
    }
  }, [workspaceId]);

  const loadGraph = useCallback(async (id: string) => {
    setLoading(true);
    try {
      const graph = await api.getGraph(id);
      setApiNodes(graph.nodes);
      setApiEdges(graph.edges);
      setSelectedNodeId(null);
      setSelectedEdgeId(null);
      setError(null);
      window.requestAnimationFrame(() => {
        void fitView({ duration: 300, padding: 0.2 });
      });
    } catch (err) {
      setError(toErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [fitView]);

  useEffect(() => {
    void loadWorkspaces();
  }, [loadWorkspaces]);

  useEffect(() => {
    if (workspaceId) {
      void loadGraph(workspaceId);
    }
  }, [workspaceId, loadGraph]);

  useEffect(() => {
    return () => {
      Object.values(positionTimers.current).forEach((timer) => window.clearTimeout(timer));
    };
  }, []);

  const filteredNodes = useMemo(() => {
    const wantedTag = tagFilter.trim().toLowerCase();
    return apiNodes.filter((node) => {
      const typeVisible = visibleTypes.includes(node.type);
      const statusVisible = visibleStatuses.includes(node.status);
      const tagVisible =
        !wantedTag || node.tags.some((tag) => tag.toLowerCase().includes(wantedTag));
      return typeVisible && statusVisible && tagVisible;
    });
  }, [apiNodes, tagFilter, visibleStatuses, visibleTypes]);

  const visibleNodeIds = useMemo(
    () => new Set(filteredNodes.map((node) => node.id)),
    [filteredNodes]
  );

  const saveInlineNodeText = useCallback(
    async (nodeId: string, payload: Pick<NodePatchPayload, "title" | "body">) => {
      const nextTitle = payload.title?.trim() || "未命名";
      const nextBody = payload.body ?? "";
      setApiNodes((current) =>
        current.map((node) =>
          node.id === nodeId ? { ...node, title: nextTitle, body: nextBody } : node
        )
      );
      try {
        const updated = await api.updateNode(nodeId, { title: nextTitle, body: nextBody });
        setApiNodes((current) =>
          current.map((node) => (node.id === updated.id ? updated : node))
        );
        setError(null);
      } catch (err) {
        setError(toErrorMessage(err));
      }
    },
    []
  );

  const flowNodes = useMemo<FlowNode[]>(
    () =>
      filteredNodes.map((node) => ({
        id: node.id,
        type: "notebook",
        position: { x: node.x, y: node.y },
        data: { node, onInlineSave: saveInlineNodeText },
        selected: selectedNodeId === node.id
      })),
    [filteredNodes, saveInlineNodeText, selectedNodeId]
  );

  const flowEdges = useMemo<FlowEdge[]>(
    () =>
      apiEdges
        .filter((edge) => visibleNodeIds.has(edge.source_id) && visibleNodeIds.has(edge.target_id))
        .map((edge) => {
          const meta = EDGE_META[edge.type];
          const selected = selectedEdgeId === edge.id;
          return {
            id: edge.id,
            source: edge.source_id,
            target: edge.target_id,
            type: "smoothstep",
            label: edge.label || meta.label,
            markerEnd: { type: MarkerType.ArrowClosed, color: meta.color },
            data: { edge },
            selected,
            animated: edge.type === "continues",
            style: {
              stroke: meta.color,
              strokeWidth: selected ? 2.6 : 1.7
            },
            labelStyle: {
              fill: "#111827",
              fontSize: 12,
              fontWeight: 600
            },
            labelBgStyle: {
              fill: "#ffffff",
              fillOpacity: 0.9
            },
            labelBgPadding: [8, 4] as [number, number]
          };
        }),
    [apiEdges, selectedEdgeId, visibleNodeIds]
  );

  const schedulePositionSave = useCallback((nodeId: string, x: number, y: number) => {
    const previous = positionTimers.current[nodeId];
    if (previous) {
      window.clearTimeout(previous);
    }
    positionTimers.current[nodeId] = window.setTimeout(async () => {
      try {
        const updated = await api.updateNode(nodeId, { x, y });
        setApiNodes((current) =>
          current.map((node) => (node.id === updated.id ? updated : node))
        );
        setError(null);
      } catch (err) {
        setError(toErrorMessage(err));
      } finally {
        delete positionTimers.current[nodeId];
      }
    }, 500);
  }, []);

  const handleNodesChange = useCallback(
    (changes: NodeChange<FlowNode>[]) => {
      changes.forEach((change) => {
        if (change.type !== "position" || !change.position) {
          return;
        }
        const { x, y } = change.position;
        setApiNodes((current) =>
          current.map((node) => (node.id === change.id ? { ...node, x, y } : node))
        );
        schedulePositionSave(change.id, x, y);
      });
    },
    [schedulePositionSave]
  );

  const handleConnect = useCallback(
    async (connection: Connection) => {
      if (!connection.source || !connection.target || connection.source === connection.target) {
        return;
      }
      try {
        const edge = await api.createEdge(workspaceId, {
          source_id: connection.source,
          target_id: connection.target,
          type: "depends_on",
          label: ""
        });
        setApiEdges((current) => [...current, edge]);
        setSelectedNodeId(null);
        setSelectedEdgeId(edge.id);
        setError(null);
      } catch (err) {
        setError(toErrorMessage(err));
      }
    },
    [workspaceId]
  );

  const createWorkspace = async (event: FormEvent) => {
    event.preventDefault();
    const name = newWorkspaceName.trim();
    if (!name) {
      return;
    }
    try {
      const workspace = await api.createWorkspace(name);
      setWorkspaces((current) => [...current, workspace]);
      setWorkspaceId(workspace.id);
      setNewWorkspaceName("");
      setError(null);
    } catch (err) {
      setError(toErrorMessage(err));
    }
  };

  const createNode = async () => {
    const position = screenToFlowPosition({
      x: window.innerWidth / 2,
      y: window.innerHeight / 2
    });
    try {
      const node = await api.createNode(workspaceId, {
        type: newNodeType,
        title: `新${NODE_META[newNodeType].label}`,
        body: "",
        status: "backlog",
        tags: [],
        x: position.x,
        y: position.y
      });
      setApiNodes((current) => [...current, node]);
      setSelectedNodeId(node.id);
      setSelectedEdgeId(null);
      setError(null);
    } catch (err) {
      setError(toErrorMessage(err));
    }
  };

  const saveNode = async (nodeId: string, payload: NodePatchPayload) => {
    try {
      const updated = await api.updateNode(nodeId, payload);
      setApiNodes((current) => current.map((node) => (node.id === nodeId ? updated : node)));
      setError(null);
    } catch (err) {
      setError(toErrorMessage(err));
      throw err;
    }
  };

  const deleteNode = async (nodeId: string) => {
    try {
      await api.deleteNode(nodeId);
      setApiNodes((current) => current.filter((node) => node.id !== nodeId));
      setApiEdges((current) =>
        current.filter((edge) => edge.source_id !== nodeId && edge.target_id !== nodeId)
      );
      setSelectedNodeId(null);
      setError(null);
    } catch (err) {
      setError(toErrorMessage(err));
      throw err;
    }
  };

  const saveEdge = async (edgeId: string, payload: EdgePatchPayload) => {
    try {
      const updated = await api.updateEdge(edgeId, payload);
      setApiEdges((current) => current.map((edge) => (edge.id === edgeId ? updated : edge)));
      setError(null);
    } catch (err) {
      setError(toErrorMessage(err));
      throw err;
    }
  };

  const deleteEdge = async (edgeId: string) => {
    try {
      await api.deleteEdge(edgeId);
      setApiEdges((current) => current.filter((edge) => edge.id !== edgeId));
      setSelectedEdgeId(null);
      setError(null);
    } catch (err) {
      setError(toErrorMessage(err));
      throw err;
    }
  };

  return (
    <div className="appShell">
      <aside className="sidebar">
        <div className="brandBlock">
          <GitBranch size={22} />
          <div>
            <h1>Notebook Graph</h1>
            <span>{apiNodes.length} nodes · {apiEdges.length} edges</span>
          </div>
        </div>

        <section className="panelSection">
          <label className="fieldLabel" htmlFor="workspace-select">
            Workspace
          </label>
          <select
            id="workspace-select"
            value={workspaceId}
            onChange={(event) => setWorkspaceId(event.target.value)}
          >
            {workspaces.map((workspace) => (
              <option key={workspace.id} value={workspace.id}>
                {workspace.name}
              </option>
            ))}
          </select>
          <form className="inlineForm" onSubmit={createWorkspace}>
            <input
              value={newWorkspaceName}
              onChange={(event) => setNewWorkspaceName(event.target.value)}
              placeholder="新 workspace"
            />
            <button type="submit" className="iconButton" title="新建 workspace">
              <Plus size={18} />
            </button>
          </form>
        </section>

        <section className="panelSection">
          <label className="fieldLabel" htmlFor="node-type-select">
            新节点
          </label>
          <div className="inlineForm">
            <select
              id="node-type-select"
              value={newNodeType}
              onChange={(event) => setNewNodeType(event.target.value as NodeType)}
            >
              {NODE_TYPES.map((type) => (
                <option key={type} value={type}>
                  {NODE_META[type].label}
                </option>
              ))}
            </select>
            <button type="button" className="primaryIconButton" onClick={createNode} title="新建节点">
              <Plus size={18} />
            </button>
          </div>
        </section>

        <section className="panelSection">
          <div className="sectionTitle">类型</div>
          <div className="toggleGrid">
            {NODE_TYPES.map((type) => (
              <label key={type} className="checkRow">
                <input
                  type="checkbox"
                  checked={visibleTypes.includes(type)}
                  onChange={() => toggleValue(type, setVisibleTypes)}
                />
                <span className={`badge ${NODE_META[type].className}`}>{NODE_META[type].label}</span>
              </label>
            ))}
          </div>
        </section>

        <section className="panelSection">
          <div className="sectionTitle">状态</div>
          <div className="toggleGrid">
            {NODE_STATUSES.map((status) => (
              <label key={status} className="checkRow">
                <input
                  type="checkbox"
                  checked={visibleStatuses.includes(status)}
                  onChange={() => toggleValue(status, setVisibleStatuses)}
                />
                <span className={`badge ${STATUS_META[status].className}`}>
                  {STATUS_META[status].label}
                </span>
              </label>
            ))}
          </div>
        </section>

        <section className="panelSection">
          <label className="fieldLabel" htmlFor="tag-filter">
            标签
          </label>
          <div className="searchBox">
            <Search size={16} />
            <input
              id="tag-filter"
              value={tagFilter}
              onChange={(event) => setTagFilter(event.target.value)}
              placeholder="搜索标签"
            />
          </div>
        </section>
      </aside>

      <main className="canvasShell">
        <div className="topbar">
          <div className="topbarTitle">
            <Layers3 size={18} />
            <span>{workspaces.find((workspace) => workspace.id === workspaceId)?.name ?? "Default"}</span>
          </div>
          <div className="topbarActions">
            {error ? <span className="errorText">{error}</span> : null}
            <button
              type="button"
              className="iconButton"
              onClick={() => void loadGraph(workspaceId)}
              title="刷新"
            >
              <RefreshCw size={17} />
            </button>
          </div>
        </div>

        <div className="flowArea">
          <ReactFlow
            nodes={flowNodes}
            edges={flowEdges}
            nodeTypes={nodeTypes}
            onNodesChange={handleNodesChange}
            onConnect={handleConnect}
            onNodeClick={(_, node) => {
              setSelectedNodeId(node.id);
              setSelectedEdgeId(null);
            }}
            onEdgeClick={(_, edge) => {
              setSelectedEdgeId(edge.id);
              setSelectedNodeId(null);
            }}
            onPaneClick={() => {
              setSelectedNodeId(null);
              setSelectedEdgeId(null);
            }}
            fitView
            minZoom={0.2}
            maxZoom={1.8}
            snapToGrid
            snapGrid={[12, 12]}
          >
            <Background gap={24} size={1} color="#d4d8df" />
            <MiniMap
              pannable
              zoomable
              nodeColor={(node) => {
                const graphNode = (node.data as NotebookNodeData).node;
                return miniMapColor(graphNode.type);
              }}
            />
            <Controls position="bottom-left" />
          </ReactFlow>
          {loading ? <div className="loadingOverlay">加载中</div> : null}
        </div>
      </main>

      <aside className="editorPanel">
        {selectedNode ? (
          <NodeEditor
            node={selectedNode}
            onSave={saveNode}
            onDelete={deleteNode}
            onClose={() => setSelectedNodeId(null)}
            onError={showError}
          />
        ) : selectedEdge ? (
          <EdgeEditor
            edge={selectedEdge}
            onSave={saveEdge}
            onDelete={deleteEdge}
            onClose={() => setSelectedEdgeId(null)}
          />
        ) : (
          <div className="emptyPanel">
            <Circle size={28} />
            <h2>未选择</h2>
          </div>
        )}
      </aside>
    </div>
  );
}

function NodeEditor({
  node,
  onSave,
  onDelete,
  onClose,
  onError
}: {
  node: GraphNode;
  onSave: (nodeId: string, payload: NodePatchPayload) => Promise<void>;
  onDelete: (nodeId: string) => Promise<void>;
  onClose: () => void;
  onError: (message: string) => void;
}) {
  const [draft, setDraft] = useState({
    title: node.title,
    body: node.body,
    type: node.type,
    status: node.status,
    tags: node.tags.join(", ")
  });
  const [saving, setSaving] = useState(false);
  const [entries, setEntries] = useState<ThreadEntry[]>([]);
  const [entryBody, setEntryBody] = useState("");

  useEffect(() => {
    setDraft({
      title: node.title,
      body: node.body,
      type: node.type,
      status: node.status,
      tags: node.tags.join(", ")
    });
    setEntryBody("");
  }, [node.id]);

  useEffect(() => {
    let cancelled = false;
    if (node.type !== "thread") {
      setEntries([]);
      return;
    }
    api
      .listThreadEntries(node.id)
      .then((result) => {
        if (!cancelled) {
          setEntries(result);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          onError(toErrorMessage(err));
        }
      });
    return () => {
      cancelled = true;
    };
  }, [node.id, node.type, onError]);

  const save = async (event: FormEvent) => {
    event.preventDefault();
    setSaving(true);
    try {
      await onSave(node.id, {
        title: draft.title.trim() || "未命名",
        body: draft.body,
        type: draft.type,
        status: draft.status,
        tags: parseTags(draft.tags)
      });
    } finally {
      setSaving(false);
    }
  };

  const addEntry = async () => {
    const body = entryBody.trim();
    if (!body) {
      return;
    }
    try {
      const entry = await api.createThreadEntry(node.id, body);
      setEntries((current) => [...current, entry]);
      setEntryBody("");
      onError("");
    } catch (err) {
      onError(toErrorMessage(err));
    }
  };

  return (
    <div className="editorContent">
      <div className="editorHeader">
        <div>
          <span className={`badge ${NODE_META[node.type].className}`}>{NODE_META[node.type].label}</span>
          <h2>{node.title || "未命名"}</h2>
        </div>
        <button type="button" className="iconButton" onClick={onClose} title="关闭">
          <X size={17} />
        </button>
      </div>

      <form className="editorForm" onSubmit={save}>
        <label>
          标题
          <input
            value={draft.title}
            onChange={(event) => setDraft((current) => ({ ...current, title: event.target.value }))}
          />
        </label>
        <label>
          正文
          <textarea
            value={draft.body}
            onChange={(event) => setDraft((current) => ({ ...current, body: event.target.value }))}
            rows={8}
          />
        </label>
        <div className="twoColumnFields">
          <label>
            类型
            <select
              value={draft.type}
              onChange={(event) =>
                setDraft((current) => ({ ...current, type: event.target.value as NodeType }))
              }
            >
              {NODE_TYPES.map((type) => (
                <option key={type} value={type}>
                  {NODE_META[type].label}
                </option>
              ))}
            </select>
          </label>
          <label>
            状态
            <select
              value={draft.status}
              onChange={(event) =>
                setDraft((current) => ({ ...current, status: event.target.value as NodeStatus }))
              }
            >
              {NODE_STATUSES.map((status) => (
                <option key={status} value={status}>
                  {STATUS_META[status].label}
                </option>
              ))}
            </select>
          </label>
        </div>
        <label>
          标签
          <input
            value={draft.tags}
            onChange={(event) => setDraft((current) => ({ ...current, tags: event.target.value }))}
            placeholder="paper, reusable"
          />
        </label>
        <div className="buttonRow">
          <button type="submit" className="primaryButton" disabled={saving}>
            <Save size={16} />
            保存
          </button>
          <button type="button" className="dangerButton" onClick={() => void onDelete(node.id)}>
            <Trash2 size={16} />
            删除
          </button>
        </div>
      </form>

      {node.type === "thread" ? (
        <section className="threadSection">
          <div className="sectionTitle">时间线</div>
          <div className="entryList">
            {entries.map((entry) => (
              <article key={entry.id} className="entryItem">
                <time>{formatDate(entry.created_at)}</time>
                <p>{entry.body}</p>
              </article>
            ))}
          </div>
          <div className="entryComposer">
            <textarea
              value={entryBody}
              onChange={(event) => setEntryBody(event.target.value)}
              rows={4}
              placeholder="追加记录"
            />
            <button type="button" className="primaryButton" onClick={addEntry}>
              <MessageSquarePlus size={16} />
              追加
            </button>
          </div>
        </section>
      ) : null}
    </div>
  );
}

function EdgeEditor({
  edge,
  onSave,
  onDelete,
  onClose
}: {
  edge: GraphEdge;
  onSave: (edgeId: string, payload: EdgePatchPayload) => Promise<void>;
  onDelete: (edgeId: string) => Promise<void>;
  onClose: () => void;
}) {
  const [draft, setDraft] = useState({ type: edge.type, label: edge.label });
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setDraft({ type: edge.type, label: edge.label });
  }, [edge.id]);

  const save = async (event: FormEvent) => {
    event.preventDefault();
    setSaving(true);
    try {
      await onSave(edge.id, { type: draft.type, label: draft.label });
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="editorContent">
      <div className="editorHeader">
        <div>
          <span className="badge edgeBadge">边</span>
          <h2>{EDGE_META[edge.type].label}</h2>
        </div>
        <button type="button" className="iconButton" onClick={onClose} title="关闭">
          <X size={17} />
        </button>
      </div>

      <form className="editorForm" onSubmit={save}>
        <label>
          类型
          <select
            value={draft.type}
            onChange={(event) =>
              setDraft((current) => ({ ...current, type: event.target.value as EdgeType }))
            }
          >
            {EDGE_TYPES.map((type) => (
              <option key={type} value={type}>
                {EDGE_META[type].label}
              </option>
            ))}
          </select>
        </label>
        <label>
          Label
          <input
            value={draft.label}
            onChange={(event) => setDraft((current) => ({ ...current, label: event.target.value }))}
            placeholder={EDGE_META[draft.type].label}
          />
        </label>
        <div className="edgePreview" style={{ borderColor: EDGE_META[draft.type].color }}>
          <Link2 size={16} />
          <span>{EDGE_META[draft.type].label}</span>
        </div>
        <div className="buttonRow">
          <button type="submit" className="primaryButton" disabled={saving}>
            <Save size={16} />
            保存
          </button>
          <button type="button" className="dangerButton" onClick={() => void onDelete(edge.id)}>
            <Trash2 size={16} />
            删除
          </button>
        </div>
      </form>
    </div>
  );
}

function toggleValue<T extends string>(
  value: T,
  setter: Dispatch<SetStateAction<T[]>>
) {
  setter((current) =>
    current.includes(value) ? current.filter((item) => item !== value) : [...current, value]
  );
}

function parseTags(value: string): string[] {
  return Array.from(
    new Set(
      value
        .split(/[,，\n]/)
        .map((tag) => tag.trim())
        .filter(Boolean)
    )
  );
}

function formatDate(value: string): string {
  return new Intl.DateTimeFormat("zh-CN", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit"
  }).format(new Date(value));
}

function miniMapColor(type: NodeType): string {
  switch (type) {
    case "project":
      return "#2563eb";
    case "task":
      return "#7c3aed";
    case "note":
      return "#0f766e";
    case "thread":
      return "#c2410c";
    case "module":
      return "#4d7c0f";
  }
}

function toErrorMessage(err: unknown): string {
  if (err instanceof Error) {
    return err.message;
  }
  return "请求失败";
}

export default App;
