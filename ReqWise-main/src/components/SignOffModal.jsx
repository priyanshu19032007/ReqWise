import React, { useEffect, useState } from 'react';
import { CheckCircle2, FileDown, X } from 'lucide-react';

export default function SignOffModal({
  isOpen,
  onClose,
  questions,
  initialBrief,
  onApprove,
  onExportPdf,
}) {
  const [clientName, setClientName] = useState('');
  const [answersById, setAnswersById] = useState({});
  const [approvedAt, setApprovedAt] = useState(null);

  useEffect(() => {
    if (!isOpen) return undefined;
    const handleKeyDown = (e) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  const handleConfirmApproval = () => {
    const timestamp = new Date().toISOString().replace(/\.\d{3}Z$/, 'Z');
    const answersByField = {};
    questions.forEach((q, idx) => {
      const qKey = q.id || `q-${idx}`;
      const val = (answersById[qKey] || '').trim();
      if (!val) return;
      const fieldKey = q.field || 'definition_of_done';
      if (!answersByField[fieldKey]) answersByField[fieldKey] = [];
      answersByField[fieldKey].push(val);
    });

    setApprovedAt(timestamp);
    onApprove({
      clientName: clientName.trim() || 'Verified Client',
      answersByField,
      timestamp,
    });
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="signoff-modal-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 dark:bg-black/75"
    >
      <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-2xl border border-slate-200 bg-white p-5 shadow-xl dark:border-[#1F1F24] dark:bg-[#0B0B0D]">
        <div className="flex items-start justify-between border-b border-slate-100 pb-3.5 dark:border-[#1F1F24]">
          <div>
            <span className="rounded bg-blue-50 px-2 py-0.5 text-[11px] font-semibold text-blue-700 dark:bg-[#111114] dark:text-[#34D399] dark:ring-1 dark:ring-[#1F1F24]">
              Client Portal Preview
            </span>
            <h2
              id="signoff-modal-title"
              className="mt-1 text-base font-bold text-[#0B132B] dark:text-[#F4F4F5]"
            >
              Client Scope Sign-Off
            </h2>
            <p className="text-xs text-slate-500 dark:text-[#A1A1AA]">
              Confirm open decisions below to update the brief (v1 → v2) and sign off.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700 dark:text-[#A1A1AA] dark:hover:bg-[#18181B] dark:hover:text-white"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="mt-4 space-y-3.5">
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-[#D4D4D8]">
              Client Name / Organization
            </label>
            <input
              type="text"
              value={clientName}
              onChange={(e) => setClientName(e.target.value)}
              placeholder="e.g., Rahul Sharma (Acme Studio)"
              className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-[#0B132B] outline-none focus:border-blue-500 dark:border-[#1F1F24] dark:bg-[#111114] dark:text-[#F4F4F5] dark:placeholder:text-[#71717A]"
            />
          </div>

          {questions.map((q, i) => {
            const qKey = q.id || `q-${i}`;
            const currentVal = answersById[qKey] || '';
            const options = Array.isArray(q.options) ? q.options : [];
            return (
              <div
                key={qKey}
                className="rounded-xl border border-slate-200 bg-slate-50/70 p-3 dark:border-[#1F1F24] dark:bg-[#111114]"
              >
                <p className="text-xs font-semibold text-[#0B132B] dark:text-[#F4F4F5]">
                  {i + 1}. {q.question}
                </p>

                {options.length > 0 && (
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {options.map((opt) => (
                      <button
                        key={opt.key}
                        type="button"
                        onClick={() =>
                          setAnswersById((prev) => ({ ...prev, [qKey]: opt.label }))
                        }
                        className={`rounded-lg border px-2.5 py-1 text-left text-[11px] font-medium transition ${
                          currentVal === opt.label
                            ? 'border-blue-500 bg-blue-50 text-blue-800 dark:border-emerald-500 dark:bg-emerald-950/70 dark:text-emerald-200'
                            : 'border-slate-200 bg-white text-slate-700 hover:border-blue-300 dark:border-[#1F1F24] dark:bg-[#0B0B0D] dark:text-[#D4D4D8] dark:hover:border-[#3F3F46]'
                        }`}
                      >
                        {opt.key}) {opt.label}
                      </button>
                    ))}
                  </div>
                )}

                <input
                  type="text"
                  value={currentVal}
                  onChange={(e) =>
                    setAnswersById((prev) => ({ ...prev, [qKey]: e.target.value }))
                  }
                  placeholder="Pick an option above or type custom confirmation..."
                  className="mt-2 w-full rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs text-[#0B132B] outline-none focus:border-blue-500 dark:border-[#1F1F24] dark:bg-[#0B0B0D] dark:text-[#F4F4F5] dark:placeholder:text-[#71717A]"
                />

                {currentVal && (
                  <div className="mt-2 flex flex-wrap items-center gap-2 text-[11px]">
                    <span className="rounded bg-rose-100 px-1.5 py-0.5 text-rose-700 line-through dark:bg-rose-950/80 dark:text-rose-300">
                      v1: {initialBrief[q.field] || 'To be confirmed'}
                    </span>
                    <span className="font-bold text-slate-400">→</span>
                    <span className="rounded bg-emerald-100 px-1.5 py-0.5 font-semibold text-emerald-800 dark:bg-emerald-950/80 dark:text-emerald-300">
                      v2: {currentVal}
                    </span>
                  </div>
                )}
              </div>
            );
          })}
        </div>

        <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-3.5 dark:border-[#1F1F24]">
          {approvedAt ? (
            <div className="flex items-center gap-2 text-xs font-semibold text-emerald-700 dark:text-[#34D399]">
              <CheckCircle2 className="h-4 w-4" />
              Approved at {approvedAt}
            </div>
          ) : (
            <span className="text-xs text-slate-500 dark:text-[#A1A1AA]">
              Approving updates the brief and Readiness Score immediately.
            </span>
          )}

          <div className="flex gap-2">
            {approvedAt ? (
              <button
                type="button"
                onClick={onExportPdf}
                className="flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-emerald-700 dark:bg-[#10B981] dark:text-[#050505] dark:hover:bg-[#34D399]"
              >
                <FileDown className="h-4 w-4" />
                Download Signed PDF
              </button>
            ) : (
              <button
                type="button"
                onClick={handleConfirmApproval}
                className="flex items-center gap-1.5 rounded-lg bg-blue-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-blue-700 dark:bg-[#10B981] dark:text-[#050505] dark:hover:bg-[#34D399]"
              >
                <CheckCircle2 className="h-4 w-4" />
                Approve Brief (v2)
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
