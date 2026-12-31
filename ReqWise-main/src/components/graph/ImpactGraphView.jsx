import { useMemo, useState, useEffect, useCallback, useRef } from 'react'
import { ReactFlow, Background, MiniMap, Controls, Handle, Position, MarkerType, useNodesState, useEdgesState } from '@xyflow/react'
import { ArrowLeft, PanelLeftClose, PanelLeftOpen } from 'lucide-react'
import { buildDependencyMap, createGraphLayout, findUnresolvedBlockerCount, getGraphRelationship } from './layoutHelpers.js'

const nodeBase =
  'w-[270px] rounded-lg border border-[#E2E8F0] bg-white p-3 text-[#0F172A] transition-all dark:border-[#1F1F24] dark:bg-[#0B0B0D] dark:text-[#F4F4F5]'

function BlockerNode({ data, selected }) {
  const unclear = data.kind === 'unclear'
  const label = unclear ? 'Needs Clarification' : 'Missing'
  const color = unclear
    ? 'text-[#92400E] border-[#FDE68A] bg-[#FFFBEB] dark:border-amber-800/70 dark:bg-amber-950/60 dark:text-amber-200'
    : 'text-[#9F1239] border-[#FECDD3] bg-[#FFF1F2] dark:border-rose-800/70 dark:bg-rose-950/60 dark:text-rose-200'
  return (
    <div
      className={`${nodeBase} ${
        data.highlighted
          ? 'ring-2 ring-[#D97706]/50 dark:ring-amber-400/50'
          : selected
          ? 'ring-1 ring-[#94A3B8] dark:ring-zinc-500'
          : ''
      }`}
    >
      <Handle
        type="source"
        position={Position.Right}
        className="!h-2 !w-2 !border-0 !bg-[#64748B] dark:!bg-[#A1A1AA]"
      />
      <div className="mb-2 flex items-center justify-between gap-2">
        <span className={`rounded-full border px-2 py-0.5 text-[10px] ${color}`}>
          <span className="mr-1 inline-block h-1.5 w-1.5 rounded-full bg-current" />
          {label}
        </span>
      </div>
      <div className="line-clamp-3 text-sm font-semibold">{data.label || 'Untitled blocker'}</div>
      <div className="mt-2 truncate text-[11px] text-[#64748B] dark:text-[#A1A1AA]">
        {data.category === 'definition_of_done' ? 'Deployment / DoD' : data.category || 'General'}
      </div>
      <div className="mt-2 flex gap-3 font-mono text-[10px] text-[#475569] dark:text-[#A1A1AA]">
        <span>Blocks {data.blocks_count ?? 0}</span>
        <span>Blocked by {data.blocked_count ?? 0}</span>
      </div>
    </div>
  )
}

function DeliverableNode({ data, selected }) {
  const confirmed = data.status === 'confirmed'
  const color = confirmed
    ? 'text-[#065F46] border-[#A7F3D0] bg-[#ECFDF5] dark:border-emerald-800/70 dark:bg-emerald-950/60 dark:text-emerald-200'
    : 'text-[#1E40AF] border-[#BFDBFE] bg-[#EFF6FF] dark:border-blue-800/70 dark:bg-blue-950/60 dark:text-blue-200'
  const source = /baseline/i.test(data.detail || '') ? 'Baseline' : 'Client'
  return (
    <div
      className={`${nodeBase} ${
        data.highlighted
          ? 'ring-2 ring-[#2563EB]/45 dark:ring-blue-400/50'
          : selected
          ? 'ring-1 ring-[#94A3B8] dark:ring-zinc-500'
          : ''
      }`}
    >
      <Handle
        type="target"
        position={Position.Left}
        className="!h-2 !w-2 !border-0 !bg-[#3B82F6] dark:!bg-[#60A5FA]"
      />
      <div className="mb-2 flex items-center justify-between gap-2">
        <span className={`rounded-full border px-2 py-0.5 text-[10px] ${color}`}>
          {confirmed ? 'Confirmed' : 'To Be Confirmed'}
        </span>
        <span className="font-mono text-[10px] text-[#475569] dark:text-[#A1A1AA]">{source}</span>
      </div>
      <div className="line-clamp-3 text-sm font-semibold">{data.label || 'Untitled deliverable'}</div>
      <div className="mt-2 flex gap-3 font-mono text-[10px] text-[#475569] dark:text-[#A1A1AA]">
        <span>Blocks {data.blocks_count ?? 0}</span>
        <span>
          {(data.blocked_count ?? 0) > 0 ? `Blocked by ${data.blocked_count}` : 'Blocked by 0'}
        </span>
      </div>
    </div>
  )
}

const nodeTypes = { blocker: BlockerNode, deliverable: DeliverableNode }

function ColumnHeaderNode({ data }) {
  return (
    <div className="w-[270px] select-none pb-2">
      <div className="text-xs font-semibold tracking-wide text-[#334155] dark:text-[#E4E4E7]">
        {data.title}
      </div>
      <div className="mt-0.5 text-[10px] text-[#64748B] dark:text-[#A1A1AA]">{data.subtitle}</div>
    </div>
  )
}

const columnHeaders = [
  {
    id: 'impact-graph-open-issues-header',
    type: 'columnHeader',
    position: { x: 40, y: 0 },
    draggable: false,
    selectable: false,
    focusable: false,
    data: {
      kind: 'columnHeader',
      title: 'Open Issues & Blockers',
      subtitle: 'Items needing clarification',
    },
  },
  {
    id: 'impact-graph-deliverables-header',
    type: 'columnHeader',
    position: { x: 690, y: 0 },
    draggable: false,
    selectable: false,
    focusable: false,
    data: {
      kind: 'columnHeader',
      title: 'Deliverables',
      subtitle: 'Affected scope items',
    },
  },
]

function nodeBadge(node) {
  if (!node) {
    return {
      label: 'Unavailable',
      style:
        'border-[#E2E8F0] bg-[#F1F5F9] text-[#64748B] dark:border-[#1F1F24] dark:bg-[#111114] dark:text-[#A1A1AA]',
    }
  }
  if (node.data?.kind === 'unclear') {
    return {
      label: 'Needs Clarification',
      style:
        'border-[#FDE68A] bg-[#FFFBEB] text-[#92400E] dark:border-amber-800/70 dark:bg-amber-950/60 dark:text-amber-200',
    }
  }
  if (node.data?.kind === 'missing') {
    return {
      label: 'Missing',
      style:
        'border-[#FECDD3] bg-[#FFF1F2] text-[#9F1239] dark:border-rose-800/70 dark:bg-rose-950/60 dark:text-rose-200',
    }
  }
  if (node.data?.kind === 'deliverable') {
    const confirmed = String(node.data?.status || '').toLowerCase() === 'confirmed'
    return confirmed
      ? {
          label: 'Confirmed',
          style:
            'border-[#A7F3D0] bg-[#ECFDF5] text-[#065F46] dark:border-emerald-800/70 dark:bg-emerald-950/60 dark:text-emerald-200',
        }
      : {
          label: 'Deliverable',
          style:
            'border-[#BFDBFE] bg-[#EFF6FF] text-[#1E40AF] dark:border-blue-800/70 dark:bg-blue-950/60 dark:text-blue-200',
        }
  }
  return {
    label: node.data?.status || 'Item',
    style:
      'border-[#E2E8F0] bg-[#F1F5F9] text-[#475569] dark:border-[#1F1F24] dark:bg-[#111114] dark:text-[#A1A1AA]',
  }
}

function DependencySection({ title, items, onSelect, initiallyOpen = false }) {
  return (
    <details
      open={initiallyOpen}
      className="mt-2 rounded-md border border-[#E2E8F0] bg-white dark:border-[#1F1F24] dark:bg-[#111114]"
    >
      <summary className="cursor-pointer list-none px-2.5 py-2 text-[11px] font-medium text-[#334155] dark:text-[#E4E4E7]">
        {title} <span className="ml-1 font-mono text-[#64748B] dark:text-[#A1A1AA]">({items.length})</span>
      </summary>
      <div className="max-h-40 space-y-1.5 overflow-y-auto border-t border-[#E2E8F0] p-2 dark:border-[#1F1F24]">
        {items.length === 0 && (
          <div className="px-1 py-1 text-[11px] text-[#64748B] dark:text-[#A1A1AA]">None</div>
        )}
        {items.map(({ edge, node, nodeId }, index) => {
          const badge = nodeBadge(node)
          const titleText = node?.data?.label || (nodeId ? `Unknown node (${nodeId})` : 'Unknown node')
          return (
            <button
              key={edge.id || `${nodeId}-${index}`}
              type="button"
              disabled={!node}
              onClick={() => onSelect(nodeId)}
              className="flex w-full items-start justify-between gap-2 rounded px-2 py-1.5 text-left hover:bg-[#F8FAFC] disabled:cursor-not-allowed disabled:opacity-70 dark:hover:bg-[#18181B]"
              aria-label={node ? `Open ${titleText}` : `${titleText} is unavailable`}
            >
              <span className="min-w-0 flex-1">
                <span className="block truncate text-[11px] font-medium text-[#0F172A] dark:text-[#F4F4F5]">
                  {titleText}
                </span>
                <span className="mt-1 flex flex-wrap gap-1">
                  <span className={`rounded-full border px-1.5 py-0.5 text-[9px] ${badge.style}`}>
                    {badge.label}
                  </span>
                  {node?.data?.category && (
                    <span className="rounded-full border border-[#E2E8F0] bg-[#F1F5F9] px-1.5 py-0.5 text-[9px] text-[#475569] dark:border-[#1F1F24] dark:bg-[#0B0B0D] dark:text-[#A1A1AA]">
                      {node.data.category === 'definition_of_done'
                        ? 'Deployment / DoD'
                        : node.data.category}
                    </span>
                  )}
                </span>
              </span>
              <span className="shrink-0 rounded-full border border-[#E2E8F0] bg-[#F8FAFC] px-1.5 py-0.5 text-[9px] text-[#64748B] dark:border-[#1F1F24] dark:bg-[#0B0B0D] dark:text-[#A1A1AA]">
                {getGraphRelationship(edge) || 'related'}
              </span>
            </button>
          )
        })}
      </div>
    </details>
  )
}

export function ImpactGraphView({
  impactGraph,
  quickQuestions = [],
  onNodeSelect,
  selectedNodeId,
  isDark = false,
  showBrief = false,
  onToggleBrief,
  onBackToAudit,
  className = '',
}) {
  const [selectedId, setSelectedId] = useState(selectedNodeId || null)
  const [filter, setFilter] = useState('All')
  const [showMiniMap, setShowMiniMap] = useState(false)
  const [copied, setCopied] = useState(false)
  const [flowInstance, setFlowInstance] = useState(null)
  const [hoveredNodeId, setHoveredNodeId] = useState(null)
  const [hoveredEdgeId, setHoveredEdgeId] = useState(null)
  const [nodeHistory, setNodeHistory] = useState([])
  const canvasContainerRef = useRef(null)

  const rawNodes = impactGraph?.nodes ?? []
  const rawEdges = impactGraph?.edges ?? []
  const laidOutNodes = useMemo(() => createGraphLayout(rawNodes), [rawNodes])
  const dependencyMap = useMemo(() => buildDependencyMap(rawNodes, rawEdges), [rawNodes, rawEdges])
  const [nodes, setNodes, onNodesChange] = useNodesState([])
  const [edges, setEdges, onEdgesChange] = useEdgesState([])

  useEffect(() => setSelectedId(selectedNodeId || null), [selectedNodeId])

  useEffect(() => {
    if (!flowInstance) return
    const timer = window.setTimeout(() => {
      flowInstance.fitView({ padding: 0.24, duration: 220 })
    }, 80)
    return () => window.clearTimeout(timer)
  }, [filter, showBrief, rawNodes.length, flowInstance])

  useEffect(() => {
    if (!flowInstance || !canvasContainerRef.current || typeof ResizeObserver === 'undefined') {
      return undefined
    }
    let resizeTimer = null
    const observer = new ResizeObserver(() => {
      if (resizeTimer) window.clearTimeout(resizeTimer)
      resizeTimer = window.setTimeout(() => {
        flowInstance.fitView({ padding: 0.24, duration: 180 })
      }, 90)
    })
    observer.observe(canvasContainerRef.current)
    return () => {
      if (resizeTimer) window.clearTimeout(resizeTimer)
      observer.disconnect()
    }
  }, [flowInstance])

  useEffect(() => {
    const visibleNodes = laidOutNodes.filter((node) => {
      if (filter === 'Blockers Only') return node.data?.kind !== 'deliverable'
      if (filter === 'Confirmed') {
        const status = String(node.data?.status || '').trim().toLowerCase()
        return node.data?.kind === 'deliverable' && status === 'confirmed'
      }
      if (filter === 'Blocked Deliverables') {
        return (
          node.data?.kind === 'deliverable' &&
          (dependencyMap.get(node.id)?.incoming.length ?? 0) > 0
        )
      }
      return true
    })
    const visibleIds = new Set(visibleNodes.map((node) => node.id))
    setNodes([
      ...columnHeaders,
      ...visibleNodes.map((node) => {
        const dependencies = dependencyMap.get(node.id)
        return {
          ...node,
          type: node.data?.kind === 'deliverable' ? 'deliverable' : 'blocker',
          data: {
            ...node.data,
            blocks_count: dependencies?.outgoing.length ?? 0,
            blocked_count: dependencies?.incoming.length ?? 0,
            requires_count: dependencies?.requires.length ?? 0,
            required_by_count: dependencies?.requiredBy.length ?? 0,
          },
        }
      }),
    ])
    setEdges(
      rawEdges
        .filter((edge) => visibleIds.has(edge.source) && visibleIds.has(edge.target))
        .map((edge) => ({
          ...edge,
          type: 'default',
          animated: false,
          data: {
            labelVisible: false,
          },
          markerEnd: {
            type: MarkerType.ArrowClosed,
            width: 12,
            height: 12,
            color: isDark ? '#71717A' : '#94A3B8',
          },
        }))
    )
  }, [laidOutNodes, rawEdges, dependencyMap, filter, isDark, setNodes, setEdges])

  const focusedNodeId = selectedId || hoveredNodeId
  const activeRelations = useMemo(() => {
    if (!focusedNodeId) return null
    const selected = nodes.find((node) => node.id === focusedNodeId)
    if (!selected) return null
    if (selected.data?.kind === 'deliverable') {
      const incoming = edges.filter((edge) => edge.target === focusedNodeId)
      return {
        nodeIds: new Set([focusedNodeId, ...incoming.map((edge) => edge.source)]),
        edgeIds: new Set(incoming.map((edge) => edge.id)),
      }
    }
    const outgoing = edges.filter((edge) => edge.source === focusedNodeId)
    return {
      nodeIds: new Set([focusedNodeId, ...outgoing.map((edge) => edge.target)]),
      edgeIds: new Set(outgoing.map((edge) => edge.id)),
    }
  }, [focusedNodeId, nodes, edges])

  const hoveredEdge = edges.find((edge) => edge.id === hoveredEdgeId)
  const edgeHoverNodeIds = hoveredEdge ? new Set([hoveredEdge.source, hoveredEdge.target]) : null

  const onSelect = useCallback(
    (event, node) => {
      setSelectedId(node.id)
      setNodeHistory([])
      onNodeSelect?.(node)
    },
    [onNodeSelect]
  )

  useEffect(() => {
    const escape = (event) => {
      if (event.key === 'Escape') {
        setSelectedId(null)
        setNodeHistory([])
        setHoveredNodeId(null)
        setHoveredEdgeId(null)
      }
    }
    window.addEventListener('keydown', escape)
    return () => window.removeEventListener('keydown', escape)
  }, [])

  const reset = () => {
    setSelectedId(null)
    setNodeHistory([])
    setHoveredNodeId(null)
    setHoveredEdgeId(null)
    setFilter('All')
    window.requestAnimationFrame(() => {
      flowInstance?.fitView({ padding: 0.24, duration: 220 })
    })
  }

  const selectedNode = nodes.find((node) => node.id === selectedId)
  const dependencyLists = selectedNode ? dependencyMap.get(selectedNode.id) : null
  const previousNode = nodeHistory.length
    ? rawNodes.find((node) => node.id === nodeHistory[nodeHistory.length - 1])
    : null

  const selectDependency = (targetId) => {
    const target = rawNodes.find((node) => node.id === targetId)
    if (!target) return
    if (selectedId && selectedId !== targetId) {
      setNodeHistory((history) => [...history, selectedId])
    }
    if (filter !== 'All') setFilter('All')
    setSelectedId(targetId)
    setHoveredNodeId(null)
    setHoveredEdgeId(null)
    onNodeSelect?.(target)
    window.setTimeout(() => {
      flowInstance?.fitView({ nodes: [{ id: targetId }], padding: 0.4, duration: 220 })
    }, 80)
  }

  const goBack = () => {
    const previousId = nodeHistory[nodeHistory.length - 1]
    const target = rawNodes.find((node) => node.id === previousId)
    if (!target) return
    setNodeHistory((history) => history.slice(0, -1))
    if (filter !== 'All') setFilter('All')
    setSelectedId(previousId)
    setHoveredNodeId(null)
    setHoveredEdgeId(null)
    onNodeSelect?.(target)
    window.setTimeout(() => {
      flowInstance?.fitView({ nodes: [{ id: previousId }], padding: 0.4, duration: 220 })
    }, 80)
  }

  const linkedQuestions = selectedNode
    ? quickQuestions.filter(
        (question) =>
          question.target_item_id === selectedNode.id ||
          selectedNode.data?.detail?.includes(question.target_item_id)
      )
    : []
  const blockerCount = findUnresolvedBlockerCount(rawNodes)

  if (!impactGraph || rawNodes.length === 0) {
    return (
      <div
        className={`flex h-full min-h-0 flex-col overflow-hidden rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] dark:border-[#1F1F24] dark:bg-[#050505] ${className}`}
      >
        {(onToggleBrief || onBackToAudit) && (
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#E2E8F0] bg-white px-3 py-2 dark:border-[#1F1F24] dark:bg-[#0B0B0D]">
            <span className="text-xs font-medium text-[#64748B] dark:text-[#A1A1AA]">
              0 nodes · 0 edges
            </span>
            <div className="flex items-center gap-1.5">
              {onToggleBrief && (
                <button
                  type="button"
                  onClick={onToggleBrief}
                  className="flex items-center gap-1 rounded-md border border-[#E2E8F0] bg-white px-2.5 py-1 text-[11px] font-medium text-[#0F172A] hover:bg-[#F8FAFC] dark:border-[#1F1F24] dark:bg-[#111114] dark:text-[#F4F4F5] dark:hover:bg-[#18181B]"
                >
                  {showBrief ? 'Hide Brief' : 'Show Brief'}
                </button>
              )}
              {onBackToAudit && (
                <button
                  type="button"
                  onClick={onBackToAudit}
                  className="flex items-center gap-1 rounded-md border border-[#E2E8F0] bg-white px-2.5 py-1 text-[11px] font-medium text-[#0F172A] hover:bg-[#F8FAFC] dark:border-[#1F1F24] dark:bg-[#111114] dark:text-[#F4F4F5] dark:hover:bg-[#18181B]"
                >
                  <ArrowLeft className="h-3 w-3" />
                  Back to Audit
                </button>
              )}
            </div>
          </div>
        )}
        <div className="flex flex-1 items-center justify-center p-4">
          <div className="flex items-center gap-2 rounded-lg border border-[#A7F3D0] bg-white px-5 py-4 text-sm text-[#475569] dark:border-emerald-900/70 dark:bg-[#0B0B0D] dark:text-[#E4E4E7]">
            <span
              className="flex h-5 w-5 items-center justify-center rounded-full bg-[#ECFDF5] text-[#10B981] dark:bg-emerald-950 dark:text-[#34D399]"
              aria-hidden="true"
            >
              ✓
            </span>
            No unresolved blockers — ready to proceed
          </div>
        </div>
      </div>
    )
  }

  return (
    <div
      className={`flex h-full min-h-0 flex-col overflow-hidden rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] dark:border-[#1F1F24] dark:bg-[#050505] ${className}`}
    >
      {/* Compact Top Toolbar */}
      <div className="flex shrink-0 flex-wrap items-center justify-between gap-2 border-b border-[#E2E8F0] bg-white px-3 py-2 dark:border-[#1F1F24] dark:bg-[#0B0B0D]">
        <div className="flex flex-wrap items-center gap-1.5">
          {['All', 'Blockers Only', 'Confirmed', 'Blocked Deliverables'].map((label) => (
            <button
              key={label}
              type="button"
              aria-label={`Filter ${label}`}
              onClick={() => setFilter(label)}
              className={`rounded-md border px-2 py-1 text-[11px] font-medium transition ${
                filter === label
                  ? 'border-[#0B132B] bg-[#0B132B] text-white dark:border-[#F4F4F5] dark:bg-[#F4F4F5] dark:text-[#050505]'
                  : 'border-[#E2E8F0] bg-white text-[#0F172A] hover:bg-[#F8FAFC] dark:border-[#1F1F24] dark:bg-[#111114] dark:text-[#D4D4D8] dark:hover:bg-[#18181B]'
              }`}
            >
              {label}
            </button>
          ))}
          <button
            type="button"
            aria-label="Reset graph selection"
            onClick={reset}
            className="rounded-md border border-[#E2E8F0] bg-white px-2 py-1 text-[11px] font-medium text-[#0F172A] hover:bg-[#F8FAFC] dark:border-[#1F1F24] dark:bg-[#111114] dark:text-[#D4D4D8] dark:hover:bg-[#18181B]"
          >
            Reset
          </button>
          <button
            type="button"
            aria-label="Toggle mini map"
            onClick={() => setShowMiniMap((value) => !value)}
            className={`rounded-md border px-2 py-1 text-[11px] font-medium transition ${
              showMiniMap
                ? 'border-blue-500 bg-blue-50 text-blue-700 dark:border-emerald-500/70 dark:bg-emerald-950/60 dark:text-emerald-300'
                : 'border-[#E2E8F0] bg-white text-[#0F172A] hover:bg-[#F8FAFC] dark:border-[#1F1F24] dark:bg-[#111114] dark:text-[#D4D4D8] dark:hover:bg-[#18181B]'
            }`}
          >
            MiniMap
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <span className="rounded-md border border-[#E2E8F0] bg-[#F8FAFC] px-2 py-1 font-mono text-[10px] text-[#334155] dark:border-[#1F1F24] dark:bg-[#111114] dark:text-[#A1A1AA]">
            {rawNodes.length} nodes · {rawEdges.length} edges
          </span>

          {onToggleBrief && (
            <button
              type="button"
              onClick={onToggleBrief}
              className="flex items-center gap-1 rounded-md border border-[#E2E8F0] bg-white px-2.5 py-1 text-[11px] font-medium text-[#0F172A] hover:bg-[#F8FAFC] dark:border-[#1F1F24] dark:bg-[#111114] dark:text-[#F4F4F5] dark:hover:bg-[#18181B]"
            >
              {showBrief ? (
                <>
                  <PanelLeftClose className="h-3.5 w-3.5" />
                  Hide Brief
                </>
              ) : (
                <>
                  <PanelLeftOpen className="h-3.5 w-3.5" />
                  Show Brief
                </>
              )}
            </button>
          )}

          {onBackToAudit && (
            <button
              type="button"
              onClick={onBackToAudit}
              className="flex items-center gap-1 rounded-md border border-[#E2E8F0] bg-white px-2.5 py-1 text-[11px] font-medium text-[#0F172A] hover:bg-[#F8FAFC] dark:border-[#1F1F24] dark:bg-[#111114] dark:text-[#F4F4F5] dark:hover:bg-[#18181B]"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Back to Audit
            </button>
          )}
        </div>
      </div>

      {/* Isolated Scroll Canvas */}
      <div
        ref={canvasContainerRef}
        className="relative min-h-0 flex-1 overflow-hidden overscroll-contain"
        style={{ overscrollBehavior: 'contain' }}
      >
        {blockerCount === 0 && (
          <div className="absolute left-1/2 top-3 z-20 -translate-x-1/2 rounded-lg border border-[#A7F3D0] bg-white px-3 py-1.5 text-xs text-[#475569] dark:border-emerald-900/70 dark:bg-[#0B0B0D] dark:text-[#E4E4E7]">
            ✓ No unresolved blockers — ready to proceed
          </div>
        )}
        <ReactFlow
          panOnScroll
          zoomOnScroll={false}
          zoomOnPinch
          className="overscroll-contain"
          nodes={nodes.map((node) => {
            const highlighted = Boolean(
              activeRelations?.nodeIds.has(node.id) ||
                (!activeRelations && edgeHoverNodeIds?.has(node.id))
            )
            const dim =
              Boolean(activeRelations && !activeRelations.nodeIds.has(node.id)) ||
              Boolean(!activeRelations && edgeHoverNodeIds && !edgeHoverNodeIds.has(node.id))
            return {
              ...node,
              type: node.data?.kind === 'columnHeader' ? 'columnHeader' : node.type,
              data: { ...node.data, highlighted },
              style: node.data?.kind !== 'columnHeader' && dim ? { opacity: 0.15 } : undefined,
            }
          })}
          edges={edges.map((edge) => {
            const connected = Boolean(activeRelations?.edgeIds.has(edge.id))
            const edgeHovered = edge.id === hoveredEdgeId
            const emphasized = connected || edgeHovered
            const isBlocks = String(edge.label || '').toLowerCase() === 'blocks'
            const normalStroke = isDark
              ? isBlocks
                ? '#71717A'
                : '#52525B'
              : isBlocks
              ? '#64748B'
              : '#94A3B8'
            const activeStroke = isBlocks
              ? isDark
                ? '#F59E0B'
                : '#D97706'
              : isDark
              ? '#60A5FA'
              : '#2563EB'
            const dim =
              Boolean(activeRelations && !connected) ||
              Boolean(!activeRelations && hoveredEdgeId && !edgeHovered)
            return {
              ...edge,
              type: 'default',
              animated: Boolean(emphasized),
              label: edgeHovered ? edge.label : undefined,
              labelStyle: {
                fill: isDark ? '#E4E4E7' : '#475569',
                fontSize: 10,
                fontWeight: 500,
              },
              labelBgStyle: {
                fill: isDark ? '#0B0B0D' : '#FFFFFF',
                fillOpacity: 1,
                stroke: isDark ? '#27272A' : '#CBD5E1',
                strokeWidth: 1,
              },
              labelBgPadding: [5, 3],
              labelBgBorderRadius: 10,
              data: {
                ...edge.data,
                labelVisible: edgeHovered,
              },
              markerEnd: { ...edge.markerEnd, color: emphasized ? activeStroke : normalStroke },
              style: emphasized
                ? {
                    stroke: activeStroke,
                    strokeWidth: 2.5,
                    strokeDasharray: undefined,
                    opacity: 1,
                  }
                : {
                    stroke: normalStroke,
                    strokeWidth: 1.5,
                    strokeDasharray: isBlocks ? undefined : '5 4',
                    opacity: dim ? 0.15 : 0.82,
                  },
            }
          })}
          nodeTypes={{ ...nodeTypes, columnHeader: ColumnHeaderNode }}
          onNodesChange={onNodesChange}
          onEdgesChange={onEdgesChange}
          onNodeClick={onSelect}
          onNodeMouseEnter={(event, node) => setHoveredNodeId(node.id)}
          onNodeMouseLeave={() => setHoveredNodeId(null)}
          onEdgeMouseEnter={(event, edge) => setHoveredEdgeId(edge.id)}
          onEdgeMouseLeave={() => setHoveredEdgeId(null)}
          onPaneClick={() => {
            setSelectedId(null)
            setHoveredNodeId(null)
            setHoveredEdgeId(null)
          }}
          onInit={setFlowInstance}
          fitView
          fitViewOptions={{ padding: 0.24, duration: 220 }}
          minZoom={0.25}
          maxZoom={1.5}
          proOptions={{ hideAttribution: true }}
        >
          <Background color={isDark ? '#18181B' : '#E8EDF4'} gap={18} size={1} />
          <Controls showInteractive={false} position="bottom-right" />
          {showMiniMap && (
            <MiniMap
              pannable
              zoomable
              className="!rounded-lg !border !border-[#E2E8F0] !bg-white dark:!border-[#1F1F24] dark:!bg-[#0B0B0D]"
              bgColor={isDark ? '#0B0B0D' : '#FFFFFF'}
              maskColor={isDark ? 'rgba(0, 0, 0, 0.55)' : 'rgba(15, 23, 42, 0.08)'}
              nodeColor={(node) =>
                node.data?.kind === 'deliverable'
                  ? '#3B82F6'
                  : node.data?.kind === 'missing'
                  ? '#E11D48'
                  : '#F59E0B'
              }
            />
          )}
        </ReactFlow>

        <div className="absolute bottom-4 left-4 z-20 flex max-w-[calc(100%-32px)] flex-wrap items-center gap-x-3 gap-y-1 rounded-md border border-[#E2E8F0] bg-white px-3 py-1.5 text-[10px] text-[#475569] dark:border-[#1F1F24] dark:bg-[#0B0B0D] dark:text-[#A1A1AA]">
          <span>
            <i className="mr-1 inline-block h-1.5 w-1.5 rounded-full bg-[#F59E0B]" />
            Unclear
          </span>
          <span>
            <i className="mr-1 inline-block h-1.5 w-1.5 rounded-full bg-[#E11D48]" />
            Missing
          </span>
          <span>
            <i className="mr-1 inline-block h-1.5 w-1.5 rounded-full bg-[#3B82F6]" />
            Deliverable
          </span>
          <span className="flex items-center gap-1">
            <i className="inline-block w-4 border-t border-[#64748B] dark:border-[#71717A]" />
            Blocks
          </span>
          <span className="flex items-center gap-1">
            <i className="inline-block w-4 border-t border-dashed border-[#94A3B8] dark:border-[#52525B]" />
            Requires
          </span>
          <span className="hidden border-l border-[#E2E8F0] pl-2.5 text-[#64748B] sm:inline dark:border-[#1F1F24] dark:text-[#A1A1AA]">
            Click a node to inspect connections
          </span>
        </div>

        {selectedNode && (
          <aside
            aria-label="Node inspector"
            className="absolute right-3 top-3 z-30 max-h-[calc(100%-24px)] w-[300px] overflow-auto rounded-lg border border-[#E2E8F0] bg-white p-4 shadow-sm dark:border-[#1F1F24] dark:bg-[#0B0B0D]"
          >
            {previousNode && (
              <button
                type="button"
                onClick={goBack}
                className="mb-3 text-[11px] font-medium text-[#2563EB] hover:underline dark:text-blue-400"
              >
                ← Back to {previousNode.data?.label || previousNode.id}
              </button>
            )}
            <div className="mb-3 flex items-start justify-between">
              <h3 className="text-sm font-semibold text-[#0F172A] dark:text-[#F4F4F5]">
                {selectedNode.data.label}
              </h3>
              <button
                type="button"
                aria-label="Close node inspector"
                onClick={() => setSelectedId(null)}
                className="text-[#64748B] hover:text-[#0F172A] dark:text-[#A1A1AA] dark:hover:text-white"
              >
                ×
              </button>
            </div>
            <dl className="space-y-2 text-xs">
              <div>
                <dt className="text-[#64748B] dark:text-[#A1A1AA]">Status</dt>
                <dd className="text-[#0F172A] dark:text-[#F4F4F5]">
                  {selectedNode.data.status || 'needs clarification'}
                </dd>
              </div>
              <div>
                <dt className="text-[#64748B] dark:text-[#A1A1AA]">Category</dt>
                <dd className="text-[#0F172A] dark:text-[#F4F4F5]">
                  {selectedNode.data.category === 'definition_of_done'
                    ? 'Deployment / DoD'
                    : selectedNode.data.category || 'General'}
                </dd>
              </div>
              <div>
                <dt className="text-[#64748B] dark:text-[#A1A1AA]">Detail</dt>
                <dd className="text-[#475569] dark:text-[#D4D4D8]">
                  {selectedNode.data.detail || 'No additional detail.'}
                </dd>
              </div>
              <div className="flex gap-3 font-mono text-[#475569] dark:text-[#A1A1AA]">
                <span>
                  Blocks {dependencyLists?.outgoing.length ?? selectedNode.data.blocks_count ?? 0}
                </span>
                <span>
                  Blocked by {dependencyLists?.incoming.length ?? selectedNode.data.blocked_count ?? 0}
                </span>
              </div>
            </dl>
            {dependencyLists && (
              <div className="mt-3 border-t border-[#E2E8F0] pt-2 dark:border-[#1F1F24]">
                <DependencySection
                  title="Blocks / Affects"
                  items={dependencyLists.outgoing}
                  onSelect={selectDependency}
                  initiallyOpen
                />
                <DependencySection
                  title="Blocked by"
                  items={dependencyLists.incoming}
                  onSelect={selectDependency}
                  initiallyOpen
                />
              </div>
            )}
            {linkedQuestions.map((question) => (
              <div
                key={question.id}
                className="mt-3 rounded-md border border-[#E2E8F0] p-2 dark:border-[#1F1F24] dark:bg-[#111114]"
              >
                <div className="text-xs text-[#475569] dark:text-[#D4D4D8]">{question.question}</div>
                {(question.options ?? []).length === 0 && (
                  <div className="mt-1 text-[10px] text-[#64748B] dark:text-[#A1A1AA]">
                    No choices provided
                  </div>
                )}
                <button
                  type="button"
                  onClick={async () => {
                    await navigator.clipboard?.writeText(question.question || '')
                    setCopied(true)
                    setTimeout(() => setCopied(false), 1400)
                  }}
                  className="mt-2 rounded border border-[#E2E8F0] bg-white px-2 py-1 text-[10px] text-[#0F172A] dark:border-[#1F1F24] dark:bg-[#0B0B0D] dark:text-[#F4F4F5]"
                >
                  Copy Question
                </button>
                {copied && (
                  <span className="ml-2 text-[10px] text-[#065F46] dark:text-[#34D399]">Copied</span>
                )}
              </div>
            ))}
          </aside>
        )}
      </div>
    </div>
  )
}
