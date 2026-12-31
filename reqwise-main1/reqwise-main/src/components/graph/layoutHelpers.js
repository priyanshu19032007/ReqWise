export function createGraphLayout(nodes = []) {
  const blockers = nodes.filter(node => node.data?.kind !== 'deliverable')
  const deliverables = nodes.filter(node => node.data?.kind === 'deliverable')
  const blockerGap = 136
  const deliverableGap = 136
  const blockerX = 40
  const deliverableX = 690
  return [
    ...blockers.map((node, index) => ({
      ...node,
      position: { x: blockerX, y: 88 + index * blockerGap },
    })),
    ...deliverables.map((node, index) => ({
      ...node,
      position: { x: deliverableX, y: 88 + index * deliverableGap },
    })),
  ]
}

export function findUnresolvedBlockerCount(nodes = []) {
  return nodes.filter(node => node.data?.kind !== 'deliverable').length
}

export function buildDependencyMap(nodes = [], edges = []) {
  const nodeById = new Map(nodes.map(node => [node.id, node]))
  const dependencies = new Map(nodes.map(node => {
    const outgoing = []
    const incoming = []
    return [node.id, {
      outgoing,
      incoming,
      requires: [],
      requiredBy: [],
    }]
  }))

  for (const edge of edges) {
    const relation = getGraphRelationship(edge)
    const sourceDependencies = dependencies.get(edge.source)
    const targetDependencies = dependencies.get(edge.target)
    const outgoing = {
      edge,
      node: nodeById.get(edge.target) || null,
      nodeId: edge.target,
    }
    const incoming = {
      edge,
      node: nodeById.get(edge.source) || null,
      nodeId: edge.source,
    }

    if (sourceDependencies) {
      sourceDependencies.outgoing.push(outgoing)
      if (relation === 'requires') sourceDependencies.requires.push(outgoing)
    }
    if (targetDependencies) {
      targetDependencies.incoming.push(incoming)
      if (relation === 'requires') targetDependencies.requiredBy.push(incoming)
    }
  }

  return dependencies
}

export function getGraphRelationship(edge) {
  const relation = edge?.label ?? edge?.data?.relationship ?? edge?.relation
  if (relation) return String(relation).trim().toLowerCase()
  return edge?.type === 'blocks' ? 'blocks' : ''
}
