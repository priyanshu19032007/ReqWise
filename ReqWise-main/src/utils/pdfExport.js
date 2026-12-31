import { jsPDF } from 'jspdf';

export function exportSignedPdf({ brief, deliverables, readinessScore, clientName = 'Client', approvedAt }) {
  const doc = new jsPDF({ unit: 'pt', format: 'a4' });
  const margin = 48;
  let y = 56;

  const toPdfSafeText = (val) =>
    String(val)
      .replace(/₹/g, 'Rs. ')
      .replace(/—|–/g, '-')
      .replace(/[“”]/g, '"')
      .replace(/[‘’]/g, "'");

  const addLine = (text, size = 11, bold = false, color = [30, 41, 59]) => {
    doc.setFont('helvetica', bold ? 'bold' : 'normal');
    doc.setFontSize(size);
    doc.setTextColor(...color);
    const lines = doc.splitTextToSize(toPdfSafeText(text), 500);
    if (y + lines.length * (size + 4) > 780) {
      doc.addPage();
      y = 56;
    }
    doc.text(lines, margin, y);
    y += lines.length * (size + 5) + 4;
  };

  // Header
  addLine('ReqWise — Verified Project Brief', 20, true, [15, 23, 42]);
  addLine(
    `Readiness Score: ${readinessScore}%   |   Status: ${approvedAt ? 'CLIENT APPROVED' : 'DRAFT BRIEF'}`,
    10,
    true,
    approvedAt ? [22, 163, 74] : [37, 99, 235]
  );
  addLine(`Generated: ${new Date().toLocaleString()}`, 9, false, [100, 116, 139]);
  y += 10;

  // Brief Sections
  addLine('1. Project Scope & Confirmed Details', 14, true, [15, 23, 42]);
  const labels = {
    project_goal: 'Project Goal',
    pages_and_scope: 'Pages & Scope',
    key_features: 'Key Features',
    content_and_assets: 'Content & Assets Owner',
    timeline_and_deadline: 'Timeline & Deadline',
    budget_and_constraints: 'Budget & Constraints',
    definition_of_done: 'Definition of Done',
  };

  Object.entries(labels).forEach(([key, label]) => {
    const val = brief[key] || 'To be confirmed';
    const isTbc = val.toLowerCase().includes('to be confirmed');
    addLine(`${label}:`, 10, true, [51, 65, 85]);
    addLine(val, 10, false, isTbc ? [217, 119, 6] : [30, 41, 59]);
  });

  y += 8;
  addLine('2. Confirmed Deliverables Checklist', 14, true, [15, 23, 42]);
  if (deliverables.length === 0) {
    addLine('No confirmed deliverables listed yet.', 10, false, [100, 116, 139]);
  } else {
    deliverables.forEach((d, i) => {
      const box = d.checked ? '[x]' : '[ ]';
      addLine(`${i + 1}. ${box} ${d.item}`, 10, false, [30, 41, 59]);
    });
  }

  // Sign-off footer
  y += 18;
  doc.setDrawColor(203, 213, 225);
  doc.line(margin, y, 548, y);
  y += 18;

  if (approvedAt) {
    addLine(`Digitally Approved By: ${clientName}`, 11, true, [22, 163, 74]);
    addLine(`Timestamp: ${approvedAt}`, 9, false, [100, 116, 139]);
  } else {
    addLine('Pending Client Sign-Off — Unresolved items remain marked "To be confirmed".', 10, false, [100, 116, 139]);
  }

  doc.save(`ReqWise-Brief-${Date.now()}.pdf`);
}