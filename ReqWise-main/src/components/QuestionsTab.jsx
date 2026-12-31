import React from 'react';
import { Copy, MessageSquareText } from 'lucide-react';

export default function QuestionsTab({
  questions = [],
  copyReadyMessage = '',
  onCopyQuestions,
}) {
  const previewMessage =
    copyReadyMessage ||
    `Hi! Thanks for sharing the project details. Before we lock in the timeline and quote, could you clarify these quick points?\n\n${questions
      .map((q, i) => `${i + 1}. [${q.priority}] ${q.question}`)
      .join('\n')}\n\nOnce confirmed, I'll finalize the brief and we can get started right away.`;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold text-[#0B132B] dark:text-[#F4F4F5]">
            Client Questions ({questions.length})
          </h3>
          <p className="text-xs text-slate-500 dark:text-[#A1A1AA]">
            Send this quick-reply message via WhatsApp, Slack, or Email before quoting.
          </p>
        </div>

        <button
          type="button"
          onClick={onCopyQuestions}
          disabled={questions.length === 0 && !copyReadyMessage}
          className="flex items-center gap-1.5 rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-blue-700 disabled:opacity-40 dark:bg-[#10B981] dark:text-[#050505] dark:hover:bg-[#34D399]"
        >
          <Copy className="h-3.5 w-3.5" />
          Copy Client Message
        </button>
      </div>

      {questions.length === 0 ? (
        <p className="rounded-lg border border-dashed border-slate-200 px-4 py-5 text-center text-xs text-slate-500 dark:border-[#1F1F24] dark:text-[#A1A1AA]">
          No open client questions—this brief covers all mandatory areas.
        </p>
      ) : (
        <div className="space-y-2.5">
          {questions.map((q, idx) => {
            const isBlocker = q.priority?.toLowerCase() === 'blocker';
            const options = Array.isArray(q.options) ? q.options : [];
            return (
              <div
                key={q.id || idx}
                className="rounded-lg border border-slate-200 bg-white p-3 dark:border-[#1F1F24] dark:bg-[#111114]"
              >
                <div className="mb-1.5 flex flex-wrap items-center gap-2">
                  <span className="flex h-5 w-5 items-center justify-center rounded-full bg-slate-100 text-[11px] font-bold text-slate-700 dark:bg-[#18181B] dark:text-[#F4F4F5]">
                    {idx + 1}
                  </span>
                  <span
                    className={`rounded px-2 py-0.5 text-[10px] font-semibold uppercase ${
                      isBlocker
                        ? 'bg-rose-100 text-rose-700 dark:bg-rose-950/80 dark:text-rose-300'
                        : 'bg-blue-100 text-blue-700 dark:bg-blue-950/80 dark:text-blue-300'
                    }`}
                  >
                    {q.priority}
                  </span>
                  {q.blocks_count > 0 && (
                    <span className="text-[11px] font-medium text-slate-500 dark:text-[#A1A1AA]">
                      Blocks {q.blocks_count} deliverable{q.blocks_count === 1 ? '' : 's'}
                    </span>
                  )}
                </div>
                <p className="text-sm font-medium text-[#0B132B] dark:text-[#F4F4F5]">
                  {q.question}
                </p>
                {options.length > 0 && (
                  <div className="mt-2 grid gap-2 sm:grid-cols-2">
                    {options.map((opt) => (
                      <div
                        key={opt.key}
                        className="rounded-lg border border-slate-200 bg-slate-50/70 px-2.5 py-1.5 text-xs dark:border-[#1F1F24] dark:bg-[#0B0B0D]"
                      >
                        <div className="font-semibold text-[#0B132B] dark:text-[#F4F4F5]">
                          {opt.key}) {opt.label}
                        </div>
                        {opt.description && (
                          <div className="mt-0.5 text-[11px] text-slate-500 dark:text-[#A1A1AA]">
                            {opt.description}
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}

      {/* Preview Box */}
      <div className="rounded-lg border border-slate-200 bg-slate-50 p-3.5 dark:border-[#1F1F24] dark:bg-[#111114]">
        <div className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-slate-600 dark:text-[#A1A1AA]">
          <MessageSquareText className="h-3.5 w-3.5 text-blue-600 dark:text-[#34D399]" />
          Ready-to-Send Preview
        </div>
        <pre className="whitespace-pre-wrap font-sans text-xs leading-relaxed text-slate-700 dark:text-[#E4E4E7]">
          {previewMessage}
        </pre>
      </div>
    </div>
  );
}
