import { useEffect, useState } from 'react'
import sampleResponse from './data/sample_response.json'
import { ImpactGraphView } from './components/graph/ImpactGraphView.jsx'
import { AuditPdfPanel } from './components/pdf/AuditPdfPanel.jsx'

export default function App({ snapshot: initialSnapshot = sampleResponse }) {
  const [tab, setTab] = useState('graph')
  const [selectedNodeId, setSelectedNodeId] = useState(null)
  const [snapshot, setSnapshot] = useState(initialSnapshot)
  const [isSamplePreview, setIsSamplePreview] = useState(initialSnapshot === sampleResponse)
  const [loaderOpen, setLoaderOpen] = useState(false)
  const [jsonText, setJsonText] = useState('')
  const [loadError, setLoadError] = useState('')
  const graph = snapshot?.impact_graph ?? null

  useEffect(() => {
    setSnapshot(initialSnapshot)
    setIsSamplePreview(initialSnapshot === sampleResponse)
  }, [initialSnapshot])

  useEffect(() => {
    if (!loaderOpen) return
    const closeOnEscape = event => {
      if (event.key === 'Escape') setLoaderOpen(false)
    }
    window.addEventListener('keydown', closeOnEscape)
    return () => window.removeEventListener('keydown', closeOnEscape)
  }, [loaderOpen])

  const parseAndLoad = () => {
    setLoadError('')
    if (!jsonText.trim()) {
      setLoadError('Paste JSON or choose a .json file first.')
      return
    }
    try {
      const parsed = JSON.parse(jsonText)
      if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
        throw new Error('Snapshot must be a JSON object.')
      }
      const loaded = parsed.canonical_snapshot
        ? parsed.canonical_snapshot
        : parsed
      if (!loaded || typeof loaded !== 'object' || Array.isArray(loaded)) {
        throw new Error('Snapshot must contain a JSON object.')
      }
      setSnapshot(loaded)
      setIsSamplePreview(false)
      setSelectedNodeId(null)
      setLoaderOpen(false)
    } catch (error) {
      setLoadError(error?.message || 'Invalid JSON snapshot.')
    }
  }

  const uploadJson = async event => {
    const file = event.target.files?.[0]
    if (!file) return
    setLoadError('')
    if (file.size > 2_000_000) {
      setLoadError('Snapshot file exceeds 2 MB.')
      return
    }
    try {
      setJsonText(await file.text())
    } catch {
      setLoadError('Could not read the selected JSON file.')
    }
  }

  const clearSnapshot = () => {
    setSnapshot(null)
    setIsSamplePreview(false)
    setSelectedNodeId(null)
    setJsonText('')
    setLoadError('')
  }

  const graphIsEmpty = !snapshot?.impact_graph?.nodes?.length

  return (
    <main className="h-screen min-h-0 overflow-hidden bg-[#F8FAFC] text-[#0F172A]">
      <header className="border-b border-[#E2E8F0] bg-white px-4 py-3 md:px-6">
        <div className="mx-auto flex max-w-[1500px] flex-wrap items-center justify-between gap-3">
          <div>
            <div className="text-[10px] font-semibold uppercase tracking-[0.18em] text-[#64748B]">ReqWise / Preview</div>
            <h1 className="text-base font-semibold text-[#0F172A]">Scope Verification Workspace</h1>
          </div>
          <div className="flex gap-1 rounded-lg border border-[#E2E8F0] bg-[#F1F5F9] p-1">
            {[['graph', 'Impact Graph'], ['pdf', 'Audit PDF']].map(([key, label]) => (
              <button key={key} type="button" onClick={() => setTab(key)} className={`rounded-md px-3 py-1.5 text-xs ${tab === key ? 'bg-[#0F172A] text-white' : 'text-[#475569] hover:bg-white hover:text-[#0F172A]'}`}>{label}</button>
            ))}
          </div>
          <div className="flex gap-2">
            <button type="button" onClick={() => setLoaderOpen(true)} className="rounded-md border border-[#E2E8F0] bg-white px-3 py-1.5 text-xs text-[#0F172A] hover:bg-[#F8FAFC]">Load JSON</button>
            {snapshot && (
              <button type="button" onClick={clearSnapshot} className="rounded-md border border-[#E2E8F0] bg-white px-3 py-1.5 text-xs text-[#0F172A] hover:bg-[#F8FAFC]">Clear</button>
            )}
          </div>
          {loaderOpen && (
            <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#0F172A]/20 p-4" role="presentation" onMouseDown={event => {
              if (event.target === event.currentTarget) setLoaderOpen(false)
            }}>
              <section role="dialog" aria-modal="true" aria-labelledby="snapshot-loader-title" className="w-full max-w-xl rounded-lg border border-[#E2E8F0] bg-white p-5 shadow-lg">
                <div className="flex items-start justify-between gap-4">
                  <div>
                    <h2 id="snapshot-loader-title" className="text-sm font-semibold text-[#0F172A]">Load JSON Snapshot</h2>
                    <p className="mt-1 text-xs text-[#64748B]">Paste a raw snapshot or a downloaded snapshot JSON file.</p>
                  </div>
                  <button type="button" aria-label="Close JSON loader" onClick={() => setLoaderOpen(false)} className="text-lg leading-none text-[#64748B] hover:text-[#0F172A]">×</button>
                </div>
                <label className="mt-4 block text-[11px] font-medium text-[#475569]" htmlFor="snapshot-json">Paste JSON</label>
                <textarea
                  id="snapshot-json"
                  value={jsonText}
                  onChange={event => {
                    setJsonText(event.target.value)
                    if (loadError) setLoadError('')
                  }}
                  placeholder={'{\n  "project_type": "...",\n  "impact_graph": { "nodes": [], "edges": [] }\n}'}
                  className="mt-2 h-48 w-full resize-y rounded-md border border-[#E2E8F0] bg-white p-3 font-mono text-[11px] text-[#334155] outline-none focus:ring-1 focus:ring-[#94A3B8]"
                />
                <label className="mt-3 block text-[11px] font-medium text-[#475569]" htmlFor="snapshot-file">Upload .json file</label>
                <input id="snapshot-file" type="file" accept=".json,application/json" onChange={uploadJson} className="mt-2 block w-full text-xs text-[#475569]" />
                {loadError && (
                  <div role="alert" className="mt-3 rounded-md border border-[#FECDD3] bg-[#FFF1F2] px-3 py-2 text-xs text-[#9F1239]">{loadError}</div>
                )}
                <div className="mt-4 flex justify-end gap-2">
                  <button type="button" onClick={() => {
                    setJsonText('')
                    setLoadError('')
                  }} className="rounded-md border border-[#E2E8F0] bg-white px-3 py-2 text-xs text-[#0F172A] hover:bg-[#F8FAFC]">Reset Text</button>
                  <button type="button" onClick={parseAndLoad} className="rounded-md border border-[#0F172A] bg-[#0F172A] px-3 py-2 text-xs font-medium text-white hover:bg-[#1E293B]">Load Snapshot</button>
                </div>
              </section>
            </div>
          )}
        </div>
      </header>
      <div className="mx-auto h-[calc(100vh-64px)] max-w-[1500px] min-h-0 p-3 md:p-5">
        {tab === 'graph' && (
          <div className="relative flex h-full min-h-0 flex-col">
            {snapshot?.impact_graph && (
              <div className="mb-3 flex items-center justify-between">
                <div className="text-xs text-[#475569]">{isSamplePreview ? 'Sample Preview Data' : (snapshot.project_type || 'Loaded Snapshot')}</div>
                <div className="rounded-md border border-[#E2E8F0] bg-[#F1F5F9] px-2 py-1 font-mono text-[10px] text-[#334155]">
                  {snapshot.impact_graph.nodes?.length ?? 0} nodes · {snapshot.impact_graph.edges?.length ?? 0} edges
                </div>
              </div>
            )}
            <ImpactGraphView impactGraph={graph} quickQuestions={snapshot?.quick_questions ?? []} selectedNodeId={selectedNodeId} onNodeSelect={node => setSelectedNodeId(node.id)} className="min-h-0 flex-1" />
            {graphIsEmpty && (
              <button type="button" onClick={() => setLoaderOpen(true)} className="absolute right-4 top-4 z-20 rounded-md border border-[#E2E8F0] bg-white px-3 py-1.5 text-xs text-[#0F172A] hover:bg-[#F8FAFC]">Load Snapshot</button>
            )}
          </div>
        )}
        {tab === 'pdf' && (
          <div className="grid h-full overflow-y-auto gap-4 lg:grid-cols-[minmax(0,1fr)_420px]">
            <AuditPdfPanel analysis={snapshot} className="min-h-[520px]" />
            <aside className="rounded-lg border border-[#E2E8F0] bg-white p-4 text-xs text-[#475569]">
              <h2 className="text-sm font-semibold text-[#0F172A]">Tamper Test</h2>
              <ol className="mt-3 list-decimal space-y-2 pl-4">
                <li>Download the Snapshot JSON.</li>
                <li>Change one character, such as readiness_score.</li>
                <li>Open Verify Integrity and upload or paste the modified JSON.</li>
                <li>Confirm the rose “Mismatch — Snapshot Modified” result.</li>
              </ol>
            </aside>
          </div>
        )}
      </div>
    </main>
  )
}
