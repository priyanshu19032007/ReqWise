import test from 'node:test'
import assert from 'node:assert/strict'
import sample from '../src/data/sample_response.json' with { type: 'json' }
import {
  auditHash,
  verifySnapshotHash,
  canonicalizeSnapshot,
  sanitizeFilenamePart,
  normalizePdfText,
  canonicalJsonString,
} from '../src/lib/pdf/auditHash.js'
import { buildDependencyMap, createGraphLayout, findUnresolvedBlockerCount } from '../src/components/graph/layoutHelpers.js'
import { generateAuditPdf } from '../src/lib/pdf/generateAuditPdf.js'

test('canonical JSON key-order stability and determinism', async () => {
  const first = await auditHash(sample)
  const reordered = structuredClone(sample)
  reordered.confirmed_items.forEach(item => {
    const entries = Object.entries(item).reverse()
    Object.keys(item).forEach(key => delete item[key])
    Object.assign(item, Object.fromEntries(entries))
  })
  const second = await auditHash(reordered)
  assert.equal(first, second)
  assert.equal(canonicalJsonString(sample), canonicalJsonString(JSON.parse(JSON.stringify(sample))))
})

test('tamper sensitivity and snapshot verification', async () => {
  const hash = await auditHash(sample)
  const tampered = structuredClone(sample)
  tampered.readiness_score = 69
  const tamperHash = await auditHash(tampered)
  assert.notEqual(hash, tamperHash)
  const result = await verifySnapshotHash({ canonical_snapshot: canonicalizeSnapshot(tampered) }, hash)
  assert.equal(result.valid, false)
})

test('filename sanitization blocks traversal and control characters', () => {
  assert.equal(sanitizeFilenamePart('../../scope / plan\n'), 'scope-plan')
  assert.equal(sanitizeFilenamePart('bad\\name:*?'), 'bad-name')
})

test('PDF text normalization', () => {
  assert.equal(normalizePdfText('₹25,000 — ﬁxed ﬂow'), 'INR 25,000 - fixed flow')
  assert.equal(normalizePdfText('hello\u0000world'), 'helloworld')
})

test('dense graph layout has no overlapping bounds and empty layout is valid', () => {
  const nodes = createGraphLayout(sample.impact_graph.nodes)
  assert.equal(nodes.length, sample.impact_graph.nodes.length)
  const blockerNodes = nodes.filter(node => node.data.kind !== 'deliverable')
  const deliverableNodes = nodes.filter(node => node.data.kind === 'deliverable')
  for (const [a, b] of [[blockerNodes, deliverableNodes]]) {
    assert.ok(a.every(node => node.position.x === 40))
    assert.ok(b.every(node => node.position.x === 690))
  }
  const blockerYs = blockerNodes.map(node => node.position.y)
  const deliverableYs = deliverableNodes.map(node => node.position.y)
  assert.equal(new Set(blockerYs).size, blockerYs.length)
  assert.equal(new Set(deliverableYs).size, deliverableYs.length)
  assert.equal(findUnresolvedBlockerCount([]), 0)
  assert.equal(findUnresolvedBlockerCount([{ data: { kind: 'deliverable' } }]), 0)
})

test('dependency map follows relationship labels and preserves dangling edge counts', () => {
  const nodes = [
    { id: 'issue-1', data: { kind: 'unclear', label: 'Issue' } },
    { id: 'deliverable-1', data: { kind: 'deliverable', label: 'Report' } },
    { id: 'issue-2', data: { kind: 'missing', label: 'Acceptance criteria' } },
  ]
  const edges = [
    { id: 'blocks-out', source: 'issue-1', target: 'deliverable-1', label: 'blocks', type: 'smoothstep' },
    { id: 'blocks-in', source: 'issue-2', target: 'issue-1', label: 'blocks', type: 'smoothstep' },
    { id: 'requires-out', source: 'issue-1', target: 'dangling', label: 'requires', type: 'smoothstep' },
  ]
  const dependencies = buildDependencyMap(nodes, edges).get('issue-1')
  assert.equal(dependencies.outgoing.length, 2)
  assert.equal(dependencies.outgoing[0].node.data.label, 'Report')
  assert.equal(dependencies.incoming.length, 1)
  assert.equal(dependencies.incoming[0].node.data.label, 'Acceptance criteria')
  assert.equal(dependencies.requires.length, 1)
  assert.equal(dependencies.outgoing[1].node, null)
  assert.equal(dependencies.requiredBy.length, 0)
})

test('dependency map is authoritative for every sample graph node', () => {
  const { nodes, edges } = sample.impact_graph
  const dependencyMap = buildDependencyMap(nodes, edges)
  assert.equal(dependencyMap.size, nodes.length)
  for (const node of nodes) {
    const dependencies = dependencyMap.get(node.id)
    assert.ok(dependencies)
    assert.equal(
      dependencies.outgoing.length,
      edges.filter(edge => edge.source === node.id).length,
    )
    assert.equal(
      dependencies.incoming.length,
      edges.filter(edge => edge.target === node.id).length,
    )
    assert.equal(
      dependencies.requires.length,
      edges.filter(edge => edge.source === node.id && String(edge.label || '').toLowerCase() === 'requires').length,
    )
    assert.equal(
      dependencies.requiredBy.length,
      edges.filter(edge => edge.target === node.id && String(edge.label || '').toLowerCase() === 'requires').length,
    )
    assert.ok(dependencies.outgoing.every(item => item.edge.source === node.id))
    assert.ok(dependencies.incoming.every(item => item.edge.target === node.id))
  }
  assert.ok(nodes.some(node => node.data?.blocks_count !== dependencyMap.get(node.id).outgoing.length))
})

test('dense sample generates a real multi-page PDF', async () => {
  const result = await generateAuditPdf(sample)
  assert.equal(result.blob.type, 'application/pdf')
  assert.equal(result.hash.length, 64)
  assert.ok(result.filename.endsWith('.pdf'))
  assert.ok(result.doc.getNumberOfPages() >= 2)
})
