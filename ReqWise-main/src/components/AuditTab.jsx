import React from 'react';
import { AlertTriangle, CheckCircle2, HelpCircle, Quote } from 'lucide-react';

function isQuoteActive(activeQuote, item) {
  if (!activeQuote) return false;
  if (
    typeof activeQuote === 'object' &&
    activeQuote.startIdx != null &&
    item.start_idx != null
  ) {
    return (
      activeQuote.startIdx === item.start_idx &&
      activeQuote.endIdx === item.end_idx
    );
  }
  const activeText = typeof activeQuote === 'string' ? activeQuote : activeQuote.quote;
  return Boolean(activeText && item.exact_quote && activeText === item.exact_quote);
}

export default function AuditTab({ analysis, activeQuote, onSelectQuote }) {
  const selectItem = (item) => {
    if (!item.exact_quote) return;
    onSelectQuote({
      quote: item.exact_quote,
      startIdx: item.start_idx ?? null,
      endIdx: item.end_idx ?? null,
    });
  };

  return (
    <div className="space-y-5">
      {/* Summary Counts */}
      <div className="grid grid-cols-3 gap-2.5">
        <div className="rounded-lg border border-emerald-200 bg-emerald-50/40 px-3 py-2 dark:border-emerald-900/60 dark:bg-emerald-950/30">
          <p className="text-[11px] font-medium text-emerald-700 dark:text-emerald-300">
            Confirmed
          </p>
          <p className="text-base font-bold text-[#0B132B] dark:text-[#F4F4F5]">
            {analysis.confirmed.length}
          </p>
        </div>
        <div className="rounded-lg border border-amber-200 bg-amber-50/40 px-3 py-2 dark:border-amber-900/60 dark:bg-amber-950/30">
          <p className="text-[11px] font-medium text-amber-700 dark:text-amber-300">
            Unclear
          </p>
          <p className="text-base font-bold text-[#0B132B] dark:text-[#F4F4F5]">
            {analysis.unclear.length}
          </p>
        </div>
        <div className="rounded-lg border border-rose-200 bg-rose-50/40 px-3 py-2 dark:border-rose-900/60 dark:bg-rose-950/30">
          <p className="text-[11px] font-medium text-rose-700 dark:text-rose-300">
            Missing
          </p>
          <p className="text-base font-bold text-[#0B132B] dark:text-[#F4F4F5]">
            {analysis.missing.length}
          </p>
        </div>
      </div>

      {/* Confirmed Section */}
      <div>
        <div className="mb-2 flex items-center gap-2">
          <CheckCircle2 className="h-4 w-4 text-emerald-600 dark:text-emerald-400" />
          <h3 className="text-sm font-semibold text-[#0B132B] dark:text-[#F4F4F5]">
            Confirmed Requirements ({analysis.confirmed.length})
          </h3>
        </div>
        {analysis.confirmed.length === 0 ? (
          <p className="rounded-lg border border-dashed border-slate-200 px-3.5 py-2.5 text-xs text-slate-500 dark:border-[#1F1F24] dark:text-[#A1A1AA]">
            No concrete requirements were verified verbatim in this request.
          </p>
        ) : (
          <div className="grid gap-2">
            {analysis.confirmed.map((item) => {
              const selected = isQuoteActive(activeQuote, item);
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => selectItem(item)}
                  className={`w-full rounded-lg border p-3 text-left transition ${
                    selected
                      ? 'border-blue-500 bg-blue-50/40 ring-2 ring-blue-100 dark:border-emerald-400 dark:bg-[#111114] dark:ring-emerald-500/20'
                      : 'border-emerald-200 bg-emerald-50/25 hover:border-emerald-400 dark:border-emerald-900/60 dark:bg-[#111114] dark:hover:border-emerald-700'
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-sm font-semibold text-[#0B132B] dark:text-[#F4F4F5]">
                      {item.point}
                    </span>
                    <span className="rounded bg-emerald-100 px-2 py-0.5 text-[11px] font-medium text-emerald-800 dark:bg-emerald-950/80 dark:text-emerald-300">
                      {item.category}
                    </span>
                  </div>
                  {item.exact_quote && (
                    <p className="mt-1 flex items-center gap-1.5 text-xs text-slate-600 dark:text-[#A1A1AA]">
                      <Quote className="h-3 w-3 shrink-0 text-emerald-600 dark:text-emerald-400" />
                      <span className="italic">"{item.exact_quote}"</span>
                    </p>
                  )}
                </button>
              );
            })}
          </div>
        )}
      </div>

      {/* Unclear Section */}
      <div>
        <div className="mb-2 flex items-center gap-2">
          <AlertTriangle className="h-4 w-4 text-amber-500 dark:text-amber-400" />
          <h3 className="text-sm font-semibold text-[#0B132B] dark:text-[#F4F4F5]">
            Unclear & Ambiguous Terms ({analysis.unclear.length})
          </h3>
        </div>
        {analysis.unclear.length === 0 ? (
          <p className="rounded-lg border border-dashed border-slate-200 px-3.5 py-2.5 text-xs text-slate-500 dark:border-[#1F1F24] dark:text-[#A1A1AA]">
            No vague or ambiguous wording flagged.
          </p>
        ) : (
          <div className="grid gap-2">
            {analysis.unclear.map((item) => {
              const selected = isQuoteActive(activeQuote, item);
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => selectItem(item)}
                  className={`w-full rounded-lg border p-3 text-left transition ${
                    selected
                      ? 'border-blue-500 bg-blue-50/40 ring-2 ring-blue-100 dark:border-amber-400 dark:bg-[#111114] dark:ring-amber-500/20'
                      : 'border-amber-200 bg-amber-50/30 hover:border-amber-400 dark:border-amber-900/60 dark:bg-[#111114] dark:hover:border-amber-700'
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-sm font-semibold text-[#0B132B] dark:text-[#F4F4F5]">
                      {item.term}
                    </span>
                    <span className="rounded bg-amber-100 px-2 py-0.5 text-[11px] font-medium text-amber-800 dark:bg-amber-950/80 dark:text-amber-300">
                      {item.status_label || 'Needs Clarification'}
                    </span>
                  </div>
                  <p className="mt-1 text-xs leading-relaxed text-slate-700 dark:text-[#D4D4D8]">
                    {item.risk}
                  </p>
                  {item.exact_quote && (
                    <p className="mt-1 flex items-center gap-1.5 text-xs text-slate-500 dark:text-[#A1A1AA]">
                      <Quote className="h-3 w-3 shrink-0 text-amber-600 dark:text-amber-400" />
                      <span className="italic">"{item.exact_quote}"</span>
                    </p>
                  )}
                </button>
              );
            })}
          </div>
        )}
      </div>

      {/* Missing Decisions Section */}
      <div>
        <div className="mb-2 flex items-center gap-2">
          <HelpCircle className="h-4 w-4 text-rose-500 dark:text-rose-400" />
          <h3 className="text-sm font-semibold text-[#0B132B] dark:text-[#F4F4F5]">
            Missing Decisions ({analysis.missing.length})
          </h3>
        </div>
        {analysis.missing.length === 0 ? (
          <p className="rounded-lg border border-dashed border-slate-200 px-3.5 py-2.5 text-xs text-slate-500 dark:border-[#1F1F24] dark:text-[#A1A1AA]">
            All mandatory scope areas have verified or explicitly tracked coverage.
          </p>
        ) : (
          <div className="grid gap-2">
            {analysis.missing.map((item) => (
              <div
                key={item.id}
                className="rounded-lg border border-rose-200 bg-rose-50/30 p-3 dark:border-rose-900/60 dark:bg-[#111114]"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-sm font-semibold text-[#0B132B] dark:text-[#F4F4F5]">
                    {item.area}
                  </span>
                  <span className="rounded bg-rose-100 px-2 py-0.5 text-[11px] font-medium text-rose-700 dark:bg-rose-950/80 dark:text-rose-300">
                    {item.status_label || 'To Be Confirmed'}
                  </span>
                </div>
                <p className="mt-1 text-xs leading-relaxed text-slate-600 dark:text-[#A1A1AA]">
                  {item.impact}
                </p>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
