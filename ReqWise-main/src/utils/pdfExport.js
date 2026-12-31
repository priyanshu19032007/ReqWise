import { jsPDF } from 'jspdf';

const SECTION_LABELS = {
  project_goal: 'Project Goal',
  pages_and_scope: 'Pages & Scope',
  key_features: 'Key Features',
  content_and_assets: 'Content & Assets Owner',
  timeline_and_deadline: 'Timeline & Deadline',
  budget_and_constraints: 'Budget & Constraints',
  definition_of_done: 'Definition of Done',
};

const PAGE_TOP_Y = 56;
const PAGE_BOTTOM_LIMIT = 780;
const CONTENT_WIDTH = 500;

const COLOR_HEADING = [15, 23, 42];
const COLOR_SUBHEADING = [30, 41, 59];
const COLOR_NEUTRAL = [30, 41, 59];
const COLOR_MUTED = [100, 116, 139];
const COLOR_TBC = [217, 119, 6];
const COLOR_APPROVED = [22, 163, 74];
const COLOR_DRAFT = [37, 99, 235];

function formatUtcIso(dateInput) {
  const date = dateInput ? new Date(dateInput) : new Date();
  if (Number.isNaN(date.getTime())) {
    return new Date().toISOString().replace(/\.\d{3}Z$/, 'Z');
  }
  return date.toISOString().replace(/\.\d{3}Z$/, 'Z');
}

function toPdfSafeText(val) {
  return String(val ?? '')
    .replace(/₹/g, 'Rs. ')
    .replace(/—|–/g, '-')
    .replace(/[“”]/g, '"')
    .replace(/[‘’]/g, "'");
}

function hasEvidenceSuffix(line) {
  const trimmed = String(line || '').trim();
  const idx = trimmed.toLowerCase().lastIndexOf('(evidence:');
  return idx !== -1 && trimmed.endsWith(')');
}

function stripEvidenceSuffix(line) {
  const trimmed = String(line || '').trim();
  const idx = trimmed.toLowerCase().lastIndexOf('(evidence:');
  if (idx !== -1 && trimmed.endsWith(')')) {
    return trimmed.slice(0, idx).trim();
  }
  return trimmed;
}

function deduplicateSectionLines(rawVal) {
  const rawLines = String(rawVal || 'To be confirmed')
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean);

  if (rawLines.length === 0) {
    return ['To be confirmed'];
  }

  const deduped = [];
  const keyToIndex = new Map();

  rawLines.forEach((line) => {
    const baseText = stripEvidenceSuffix(line)
      .replace(/\s+/g, ' ')
      .replace(/[.\s]+$/, '')
      .toLowerCase();
    const key = baseText || line.toLowerCase();

    if (!keyToIndex.has(key)) {
      keyToIndex.set(key, deduped.length);
      deduped.push(line);
      return;
    }

    const existingIdx = keyToIndex.get(key);
    if (!hasEvidenceSuffix(deduped[existingIdx]) && hasEvidenceSuffix(line)) {
      deduped[existingIdx] = line;
    }
  });

  return deduped;
}

function isUnresolvedLine(line) {
  const trimmed = String(line || '').trim();
  const low = trimmed.toLowerCase();
  if (/^\(?\s*(-\s*)?\[?(to be confirmed|needs clarification|unresolved|ambiguous|tbc\b)/i.test(trimmed)) {
    return true;
  }
  if (hasEvidenceSuffix(trimmed)) {
    return false;
  }
  return /\b(to be confirmed|needs clarification)\b/.test(low);
}

async function computeSha256Hex(payloadText) {
  const encoded = new TextEncoder().encode(payloadText);
  const hashBuffer = await globalThis.crypto.subtle.digest('SHA-256', encoded);
  const bytes = Array.from(new Uint8Array(hashBuffer));
  return bytes.map((b) => b.toString(16).padStart(2, '0')).join('');
}

export async function exportSignedPdf({
  brief = {},
  deliverables = [],
  readinessScore = 0,
  clientName = 'Client',
  approvedAt,
  analysis = null,
}) {
  const doc = new jsPDF({ unit: 'pt', format: 'a4' });
  const margin = 48;
  let y = PAGE_TOP_Y;

  const generatedUtc = formatUtcIso();
  const footerUtc = approvedAt ? formatUtcIso(approvedAt) : generatedUtc;
  const clampedScore = Math.min(100, Math.max(0, Math.round(Number(readinessScore) || 0)));

  const normalizedSections = Object.entries(SECTION_LABELS).map(([key, label]) => ({
    key,
    label,
    lines: deduplicateSectionLines(brief?.[key] || 'To be confirmed'),
  }));

  const confirmedForHash = Array.isArray(analysis?.confirmed)
    ? analysis.confirmed.map((c) => ({
        id: c.id || '',
        category: c.category || '',
        point: c.point || c.title || '',
        exact_quote: c.exact_quote || '',
      }))
    : normalizedSections.flatMap((sec) =>
        sec.lines
          .filter((line) => !isUnresolvedLine(line))
          .map((line) => ({ section: sec.key, text: line }))
      );

  const tbcForHash = [
    ...(Array.isArray(analysis?.unclear)
      ? analysis.unclear.map((u) => ({
          id: u.id || '',
          type: 'unclear',
          term: u.term || '',
          exact_quote: u.exact_quote || '',
          risk: u.risk || '',
        }))
      : []),
    ...(Array.isArray(analysis?.missing)
      ? analysis.missing.map((m) => ({
          id: m.id || '',
          type: 'missing',
          area: m.area || '',
          impact: m.impact || '',
        }))
      : []),
    ...normalizedSections.flatMap((sec) =>
      sec.lines
        .filter((line) => isUnresolvedLine(line))
        .map((line) => ({ section: sec.key, type: 'tbc', text: line }))
    ),
  ];

  const checklistForHash = (deliverables || []).map((d) => ({
    id: d.id || '',
    item: d.item || '',
    status: d.status || (d.checked ? 'confirmed' : 'to_be_confirmed'),
    checked: Boolean(d.checked),
  }));

  const canonicalPayload = JSON.stringify({
    scope: normalizedSections,
    confirmed_items: confirmedForHash,
    tbc_items: tbcForHash,
    deliverables_checklist: checklistForHash,
  });
  const auditHash = await computeSha256Hex(canonicalPayload);

  const measureTextBlock = (text, size = 11, bold = false) => {
    doc.setFont('helvetica', bold ? 'bold' : 'normal');
    doc.setFontSize(size);
    const lines = doc.splitTextToSize(toPdfSafeText(text), CONTENT_WIDTH);
    return {
      lines,
      height: lines.length * (size + 5) + 4,
    };
  };

  const addLine = (text, size = 11, bold = false, color = COLOR_NEUTRAL) => {
    const { lines, height } = measureTextBlock(text, size, bold);
    if (y + height > PAGE_BOTTOM_LIMIT) {
      doc.addPage();
      y = PAGE_TOP_Y;
    }
    doc.setFont('helvetica', bold ? 'bold' : 'normal');
    doc.setFontSize(size);
    doc.setTextColor(...color);
    doc.text(lines, margin, y);
    y += height;
  };

  // Header
  addLine('ReqWise - Verified Project Brief', 20, true, COLOR_HEADING);
  addLine(
    `Readiness Score: ${clampedScore}%   |   Status: ${approvedAt ? 'CLIENT APPROVED' : 'DRAFT BRIEF'}`,
    10,
    true,
    approvedAt ? COLOR_APPROVED : COLOR_DRAFT
  );
  addLine(`Generated (UTC): ${generatedUtc}`, 9, false, COLOR_MUTED);
  y += 10;

  // Brief Sections
  addLine('1. Project Scope & Confirmed Details', 14, true, COLOR_HEADING);
  normalizedSections.forEach(({ label, lines }) => {
    addLine(`${label}:`, 10, true, COLOR_SUBHEADING);
    lines.forEach((line) => {
      const color = isUnresolvedLine(line) ? COLOR_TBC : COLOR_NEUTRAL;
      addLine(line, 10, false, color);
    });
  });

  // Deliverables Checklist (keep heading + all items together on one page)
  const checklistHeading = '2. Confirmed Deliverables Checklist';
  const checklistRows =
    deliverables.length === 0
      ? [{ text: 'No confirmed deliverables listed yet.', color: COLOR_MUTED }]
      : deliverables.map((d, i) => ({
          text: `${i + 1}. ${d.checked ? '[x]' : '[ ]'} ${d.item}`,
          color: COLOR_NEUTRAL,
        }));

  const checklistBlockHeight =
    measureTextBlock(checklistHeading, 14, true).height +
    checklistRows.reduce((sum, row) => sum + measureTextBlock(row.text, 10, false).height, 0);

  if (y > PAGE_TOP_Y && y + 8 + checklistBlockHeight > PAGE_BOTTOM_LIMIT) {
    doc.addPage();
    y = PAGE_TOP_Y;
  } else {
    y += 8;
  }

  addLine(checklistHeading, 14, true, COLOR_HEADING);
  checklistRows.forEach((row) => {
    addLine(row.text, 10, false, row.color);
  });

  // Audit & Sign-Off Footer at the bottom of the last page
  const statusLine = approvedAt
    ? `Digitally Approved By: ${clientName}`
    : 'Pending Client Sign-Off - Unresolved items remain marked "To be confirmed".';
  const hashLine = `Audit Hash (SHA-256): ${auditHash}`;
  const tsLine = `Timestamp (UTC): ${footerUtc}`;

  const footerContentHeight =
    measureTextBlock(statusLine, approvedAt ? 11 : 9.5, Boolean(approvedAt)).height +
    measureTextBlock(hashLine, 8.5, false).height +
    measureTextBlock(tsLine, 8.5, false).height;

  if (y + 14 + 16 + footerContentHeight > PAGE_BOTTOM_LIMIT) {
    doc.addPage();
    y = PAGE_TOP_Y;
  }

  const dividerY = Math.max(y + 14, PAGE_BOTTOM_LIMIT - footerContentHeight - 20);
  doc.setDrawColor(203, 213, 225);
  doc.line(margin, dividerY, 548, dividerY);
  y = dividerY + 16;

  if (approvedAt) {
    addLine(statusLine, 11, true, COLOR_APPROVED);
  } else {
    addLine(statusLine, 9.5, false, COLOR_MUTED);
  }
  addLine(hashLine, 8.5, false, COLOR_MUTED);
  addLine(tsLine, 8.5, false, COLOR_MUTED);

  doc.save(`ReqWise-Brief-${Date.now()}.pdf`);
}
