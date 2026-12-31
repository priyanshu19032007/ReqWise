import React, { useMemo } from 'react';
import { ImpactGraphView } from './graph/ImpactGraphView';

function buildGraphFromDependencies(dependencies = []) {
  if (!Array.isArray(dependencies) || dependencies.length === 0) {
    return { nodes: [], edges: [] };
  }

  const blockerMap = new Map();
  const deliverableMap = new Map();
  const edges = [];

  dependencies.forEach((dep, idx) => {
    const blockerLabel = dep.blocker || `Blocker ${idx + 1}`;
    const targetLabel = dep.blocks || `Deliverable ${idx + 1}`;

    if (!blockerMap.has(blockerLabel)) {
      blockerMap.set(blockerLabel, {
        id: `demo-blocker-${blockerMap.size}`,
        type: 'default',
        position: { x: 40, y: blockerMap.size * 130 },
        data: {
          label: blockerLabel,
          kind: dep.type === 'unclear' ? 'unclear' : 'missing',
          status: dep.type === 'unclear' ? 'Needs Clarification' : 'To Be Confirmed',
          category: 'Demo Scope',
          detail: 'Requires client clarification before finalizing scope.',
          blocks_count: 0,
          blocked_count: 0,
        },
      });
    }

    if (!deliverableMap.has(targetLabel)) {
      deliverableMap.set(targetLabel, {
        id: `demo-deliv-${deliverableMap.size}`,
        type: 'default',
        position: { x: 690, y: deliverableMap.size * 130 },
        data: {
          label: targetLabel,
          kind: 'deliverable',
          status: 'to_be_confirmed',
          category: 'Deliverable',
          detail: 'Source: client_text',
          blocks_count: 0,
          blocked_count: 0,
        },
      });
    }

    const src = blockerMap.get(blockerLabel);
    const tgt = deliverableMap.get(targetLabel);
    src.data.blocks_count += 1;
    tgt.data.blocked_count += 1;

    edges.push({
      id: `demo-edge-${idx}`,
      source: src.id,
      target: tgt.id,
      label: 'blocks',
      type: 'smoothstep',
      animated: true,
    });
  });

  return {
    nodes: [...blockerMap.values(), ...deliverableMap.values()],
    edges,
  };
}

export default function BlockerGraphTab({
  impactGraph,
  dependencies = [],
  quickQuestions = [],
  isDark = false,
  showBrief = false,
  onToggleBrief,
  onBackToAudit,
}) {
  const resolvedGraph = useMemo(() => {
    if (Array.isArray(impactGraph?.nodes) && impactGraph.nodes.length > 0) {
      return impactGraph;
    }
    return buildGraphFromDependencies(dependencies);
  }, [impactGraph, dependencies]);

  const normalizedQuestions = useMemo(
    () =>
      (Array.isArray(quickQuestions) ? quickQuestions : []).map((q) => ({
        ...q,
        target_item_id:
          q.target_item_id || (typeof q.id === 'string' && q.id.startsWith('qq_') ? q.id.slice(3) : ''),
      })),
    [quickQuestions]
  );

  return (
    <ImpactGraphView
      impactGraph={resolvedGraph}
      quickQuestions={normalizedQuestions}
      isDark={isDark}
      showBrief={showBrief}
      onToggleBrief={onToggleBrief}
      onBackToAudit={onBackToAudit}
      className="h-full min-h-0 flex-1"
    />
  );
}
