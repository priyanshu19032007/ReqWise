import { useEffect, useState } from 'react'
import { auditHash, canonicalizeSnapshot, verifySnapshotHash } from '../../lib/pdf/auditHash.js'
import { generateAuditPdf } from '../../lib/pdf/generateAuditPdf.js'

export function AuditPdfPanel({ analysis, className = '' }) {
  const [hash, setHash] = useState('')
  const [hashError, setHashError] = useState('')
  const [busy, setBusy] = useState(false)
  const [pdfError, setPdfError] = useState('')
  const [copied, setCopied] = useState(false)
  const [verifyOpen, setVerifyOpen] = useState(false)
  const [verifyText, setVerifyText] = useState('')
  const [verifyResult, setVerifyResult] = useState(null)
  const timestamp = analysis?.meta?.processed_at_utc || new Date().toISOString()

  useEffect(() => {
    if (!analysis) return
    auditHash(analysis, timestamp).then(setHash).catch(error => setHashError(error.message))
  }, [analysis, timestamp])

  const copyHash = async () => {
    await navigator.clipboard?.writeText(hash)
    setCopied(true)
    setTimeout(() => setCopied(false), 1400)
  }

  const downloadPdf = async () => {
    setBusy(true)
    setPdfError('')
    try {
      const result = await generateAuditPdf(analysis, { timestamp })
      const url = URL.createObjectURL(result.blob)
      const link = document.createElement('a')
      link.href = url
      link.download = result.filename
      link.click()
      setTimeout(() => URL.revokeObjectURL(url), 1000)
    } catch (error) {
      setPdfError(error?.message || 'Unable to generate the audit PDF.')
    } finally {
      setBusy(false)
    }
  }

  const downloadSnapshot = () => {
    const snapshot = {
      canonical_snapshot: canonicalizeSnapshot(analysis, timestamp),
      locked_receipt_sha256: hash,
    }
    const blob = new Blob([JSON.stringify(snapshot, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = 'reqwise-audit-snapshot.json'
    link.click()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  }

  const runVerify = async text => {
    setVerifyText(text)
    if (!text.trim()) { setVerifyResult(null); return }
    setVerifyResult(await verifySnapshotHash(text, hash))
  }

  const uploadJson = async event => {
    const file = event.target.files?.[0]
    if (!file) return
    if (file.size > 2_000_000) {
      setVerifyResult({ valid: false, computedHash: null, error: 'Snapshot file exceeds 2 MB.' })
      return
    }
    const text = await file.text()
    await runVerify(text)
  }

  if (!analysis) return <div className={`rounded-lg border border-[#E2E8F0] bg-white p-6 text-sm text-[#475569] ${className}`}>No analysis data available.</div>

  return (
    <div className={`rounded-lg border border-[#E2E8F0] bg-white p-5 ${className}`}>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="text-xs text-[#64748B]">Verified Scope Audit</div>
          <h2 className="mt-1 text-lg font-semibold text-[#0F172A]">{analysis.project_type || 'Project'}</h2>
          <div className="mt-2 font-mono text-[11px] text-[#334155]">{timestamp}</div>
        </div>
        <div className="rounded-full border border-[#A7F3D0] bg-[#ECFDF5] px-3 py-1.5 font-mono text-sm text-[#065F46]">
          {analysis.readiness_score ?? 0} / 100
        </div>
      </div>
      <div className="mt-5 border-t border-[#E2E8F0] pt-4">
        <div className="text-[11px] text-[#64748B]">Locked SHA-256 receipt</div>
        <div className="mt-1 flex items-center gap-2">
          <code className="min-w-0 flex-1 break-all rounded-md border border-[#E2E8F0] bg-[#F1F5F9] px-3 py-2 font-mono text-[11px] text-[#334155]">{hash || 'Generating...'}</code>
          <button type="button" aria-label="Copy SHA-256 hash" onClick={copyHash} disabled={!hash} className="rounded-md border border-[#E2E8F0] bg-white px-3 py-2 text-xs text-[#0F172A] hover:bg-[#F8FAFC] disabled:opacity-40">{copied ? 'Copied' : 'Copy'}</button>
        </div>
        {hashError && <div className="mt-2 rounded-md border border-[#FECDD3] bg-[#FFF1F2] px-3 py-2 text-xs text-[#9F1239]">{hashError}</div>}
      </div>
      <div className="mt-4 flex flex-wrap gap-2">
        <button type="button" onClick={downloadPdf} disabled={busy || !hash} className="rounded-md border border-[#0F172A] bg-[#0F172A] px-4 py-2 text-xs font-semibold text-white hover:bg-[#1E293B] disabled:opacity-50">
          {busy ? 'Generating...' : 'Download Locked Audit PDF'}
        </button>
        <button type="button" onClick={downloadSnapshot} disabled={!hash} className="rounded-md border border-[#E2E8F0] bg-white px-4 py-2 text-xs text-[#0F172A] hover:bg-[#F8FAFC] disabled:opacity-50">Download Snapshot JSON</button>
      </div>
      {pdfError && <div className="mt-3 rounded-md border border-[#FECDD3] bg-[#FFF1F2] px-3 py-2 text-xs text-[#9F1239]">{pdfError}</div>}
      <div className="mt-5 border-t border-[#E2E8F0] pt-4">
        <button type="button" aria-expanded={verifyOpen} onClick={() => setVerifyOpen(value => !value)} className="flex w-full items-center justify-between text-sm font-medium text-[#0F172A]">
          <span>Verify Integrity</span><span>{verifyOpen ? '−' : '+'}</span>
        </button>
        {verifyOpen && (
          <div className="mt-3">
            <textarea aria-label="Paste snapshot JSON" value={verifyText} onChange={event => runVerify(event.target.value)} placeholder="Paste snapshot JSON..." className="h-28 w-full resize-y rounded-md border border-[#E2E8F0] bg-white p-3 font-mono text-[11px] text-[#334155] outline-none focus:ring-1 focus:ring-[#94A3B8]" />
            <input aria-label="Upload snapshot JSON" type="file" accept=".json,application/json" onChange={uploadJson} className="mt-2 block text-xs text-[#475569]" />
            {verifyResult && (
              <div className={`mt-3 rounded-md border px-3 py-2 text-xs ${verifyResult.valid ? 'border-[#A7F3D0] bg-[#ECFDF5] text-[#065F46]' : 'border-[#FECDD3] bg-[#FFF1F2] text-[#9F1239]'}`}>
                {verifyResult.valid ? 'Hash Match — Unmodified' : verifyResult.error ? `Invalid JSON — ${verifyResult.error}` : 'Mismatch — Snapshot Modified'}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
