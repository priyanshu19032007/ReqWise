import { jsPDF } from 'jspdf'
import { auditHash, canonicalizeSnapshot, normalizePdfText, auditFilename } from './auditHash.js'

function drawFooter(doc, timestamp, pageCount, pageNumber) {
  const w = doc.internal.pageSize.getWidth()
  doc.setDrawColor(226, 232, 240)
  doc.setLineWidth(0.2)
  doc.line(14, 282, w - 14, 282)
  doc.setFont('helvetica', 'normal')
  doc.setFontSize(8)
  doc.setTextColor(71, 85, 105)
  doc.text(normalizePdfText(`ReqWise Audit Receipt | ${timestamp} | Page ${pageNumber} of ${pageCount}`), 14, 287)
}

export async function generateAuditPdf(analysis, options = {}) {
  if (!analysis) throw new Error('Analysis response is required.')
  const timestamp = options.timestamp || analysis.meta?.processed_at_utc || new Date().toISOString()
  const hash = await auditHash(analysis, timestamp)
  const doc = new jsPDF({ unit: 'mm', format: 'a4', compress: true })
  const w = doc.internal.pageSize.getWidth()
  let y = 16

  doc.setFillColor(15, 23, 42)
  doc.rect(0, 0, w, 34, 'F')
  doc.setTextColor(255, 255, 255)
  doc.setFont('helvetica', 'bold')
  doc.setFontSize(18)
  doc.text(normalizePdfText('ReqWise - Verified Scope Audit Brief'), 14, 17)
  doc.setFontSize(9)
  doc.text(normalizePdfText(`${analysis.project_type || 'Project'} | Readiness ${analysis.readiness_score ?? 0} / 100`), 14, 27)
  y = 43

  doc.setTextColor(71, 85, 105)
  doc.setFont('helvetica', 'normal')
  doc.setFontSize(9)
  doc.text(normalizePdfText(`Stateless Mode: No Server Storage`), 14, y)
  doc.text(normalizePdfText(timestamp), w - 14, y, { align: 'right' })
  y += 10

  doc.setTextColor(15, 23, 42)
  doc.setFont('helvetica', 'bold')
  doc.setFontSize(12)
  doc.text('Executive Summary', 14, y)
  y += 7
  const confirmed = analysis.confirmed_items?.length ?? 0
  const unclear = analysis.unclear_items?.length ?? 0
  const missing = analysis.missing_items?.length ?? 0
  const deliverables = analysis.deliverables_checklist?.length ?? 0
  const kpis = [['Confirmed', confirmed], ['Unclear', unclear], ['Missing', missing], ['Deliverables', deliverables]]
  kpis.forEach(([label, value], i) => {
    const x = 14 + i * 47
    doc.setFillColor(248, 250, 252)
    doc.setDrawColor(226, 232, 240)
    doc.roundedRect(x, y, 43, 19, 2, 2, 'FD')
    doc.setFontSize(14)
    doc.text(String(value), x + 4, y + 8)
    doc.setFontSize(8)
    doc.setTextColor(71, 85, 105)
    doc.text(label, x + 4, y + 15)
    doc.setTextColor(15, 23, 42)
  })
  y += 27

  doc.setFont('helvetica', 'bold')
  doc.setFontSize(12)
  doc.text('Verified Sections', 14, y)
  y += 7
  for (const section of analysis.draft_brief?.sections ?? []) {
    if (y > 260) { doc.addPage(); y = 18 }
    doc.setFontSize(10)
    doc.setTextColor(15, 23, 42)
    doc.text(normalizePdfText(section.heading || 'Section'), 14, y)
    y += 5
    doc.setFont('helvetica', 'normal')
    doc.setFontSize(9)
    for (const item of section.confirmed ?? []) {
      const text = normalizePdfText(typeof item === 'string' ? item : item?.title || item?.summary || '')
      const lines = doc.splitTextToSize(`[Confirmed] ${text}`, w - 28)
      if (y + lines.length * 4 > 278) { doc.addPage(); y = 18 }
      doc.setTextColor(4, 120, 87)
      doc.text(lines, 14, y)
      y += lines.length * 4 + 2
    }
    for (const item of section.to_be_confirmed ?? []) {
      const text = normalizePdfText(typeof item === 'string' ? item : item?.title || item?.summary || '')
      const lines = doc.splitTextToSize(`[To Be Confirmed] ${text}`, w - 28)
      if (y + lines.length * 4 > 278) { doc.addPage(); y = 18 }
      doc.setTextColor(190, 24, 93)
      doc.text(lines, 14, y)
      y += lines.length * 4 + 2
    }
  }

  doc.addPage()
  y = 18
  doc.setTextColor(15, 23, 42)
  doc.setFont('helvetica', 'bold')
  doc.setFontSize(12)
  doc.text('Deliverables Checklist', 14, y)
  y += 8
  doc.setFont('helvetica', 'normal')
  doc.setFontSize(8)
  for (const item of analysis.deliverables_checklist ?? []) {
    const status = item.status === 'confirmed' ? 'Confirmed' : 'To Be Confirmed'
    const lines = doc.splitTextToSize(normalizePdfText(`${item.title} | ${item.category || '-'} | ${status} | ${item.source || '-'}`), w - 28)
    if (y + lines.length * 4 + 3 > 278) { doc.addPage(); y = 18 }
    doc.setDrawColor(226, 232, 240)
    doc.rect(14, y - 3, w - 28, lines.length * 4 + 5)
    doc.text(lines, 17, y + 2)
    y += lines.length * 4 + 8
  }

  doc.addPage()
  y = 18
  doc.setTextColor(15, 23, 42)
  doc.setFont('helvetica', 'bold')
  doc.setFontSize(12)
  doc.text('Quick Client Questions', 14, y)
  y += 8
  doc.setFont('helvetica', 'normal')
  doc.setFontSize(9)
  for (const question of analysis.quick_questions ?? []) {
    if (y > 255) { doc.addPage(); y = 18 }
    const ranked = doc.splitTextToSize(normalizePdfText(question.question || ''), w - 28)
    doc.text(ranked, 14, y)
    y += ranked.length * 4 + 3
    doc.setTextColor(71, 85, 105)
    doc.setFontSize(8)
    for (const option of question.options ?? []) {
      doc.text(normalizePdfText(`${option.key}. ${option.label}: ${option.description || ''}`), 18, y)
      y += 4
    }
    doc.setTextColor(15, 23, 42)
    doc.setFontSize(9)
    doc.text(normalizePdfText(`Blocks ${question.blocks_count ?? 0} deliverable(s)`), w - 14, y - 2, { align: 'right' })
  }

  y += 8
  if (y > 240) { doc.addPage(); y = 18 }
  doc.setFillColor(248, 250, 252)
  doc.setDrawColor(226, 232, 240)
  doc.roundedRect(14, y, w - 28, 28, 2, 2, 'FD')
  doc.setFont('helvetica', 'bold')
  doc.setFontSize(10)
  doc.text('Copy-Ready Chat Message', 18, y + 7)
  doc.setFont('helvetica', 'normal')
  doc.setFontSize(8)
  const chatLines = doc.splitTextToSize(normalizePdfText(analysis.copy_ready_chat_message || ''), w - 36)
  doc.text(chatLines.slice(0, 5), 18, y + 13)
  y += 36

  if (y > 238) { doc.addPage(); y = 18 }
  doc.setDrawColor(148, 163, 184)
  doc.setLineWidth(0.5)
  doc.rect(14, y, w - 28, 34)
  doc.setFont('courier', 'bold')
  doc.setFontSize(9)
  doc.text('INTEGRITY SEAL', 18, y + 6)
  doc.setFont('courier', 'normal')
  doc.setFontSize(7)
  const hashLines = doc.splitTextToSize(`SHA-256 ${hash}`, w - 36)
  doc.text(hashLines, 18, y + 12)
  doc.text(normalizePdfText(timestamp), 18, y + 22)
  doc.setFont('helvetica', 'normal')
  doc.setFontSize(7)
  const meta = analysis.meta || {}
  doc.text(normalizePdfText(`source=${meta.source_type || '-'} | pii_masked=${meta.pii_masked_count ?? 0} | stateless_verified=${Boolean(meta.stateless_verified)}`), 18, y + 27)
  doc.text('Tamper-evident SHA-256 receipt generated client-side (not a legal e-signature).', 18, y + 31)

  const pageCount = doc.getNumberOfPages()
  for (let page = 1; page <= pageCount; page++) {
    doc.setPage(page)
    drawFooter(doc, timestamp, pageCount, page)
  }

  return {
    doc,
    blob: doc.output('blob'),
    filename: auditFilename(analysis, timestamp),
    hash,
    timestamp,
    normalized: true,
  }
}
