import React, { useEffect, useMemo, useRef, useState } from 'react';
import { FileUp, Loader2, RotateCcw, SearchCheck } from 'lucide-react';
import { DEMO_PRESETS } from '../data/presets';
import { MAX_TEXT_CHARS, MIN_TEXT_CHARS, PROJECT_TYPE_OPTIONS } from '../utils/api';

const LOADING_STEPS = [
  'Masking sensitive details & extracting requirements...',
  'Verifying quotes verbatim against source text...',
  'Mapping blockers, deliverables & client questions...',
];

function isSelectedMatch(segment, activeQuote) {
  if (!activeQuote) return false;
  if (
    typeof activeQuote === 'object' &&
    activeQuote.startIdx != null &&
    activeQuote.endIdx != null &&
    segment.start != null &&
    segment.end != null
  ) {
    return segment.start === activeQuote.startIdx && segment.end === activeQuote.endIdx;
  }
  const needle = typeof activeQuote === 'string' ? activeQuote : activeQuote.quote;
  if (!needle) return false;
  return segment.quoteKey === needle.toLowerCase().trim();
}

export default function SourcePanel({
  rawText,
  projectType,
  onChangeProjectType,
  onChangeText,
  onAnalyze,
  onUploadFile,
  onReset,
  isLoading,
  analysis,
  activeQuote,
}) {
  const [stepIdx, setStepIdx] = useState(0);
  const fileInputRef = useRef(null);
  const quoteRefs = useRef({});

  useEffect(() => {
    if (!isLoading) {
      setStepIdx(0);
      return;
    }
    const timer = setInterval(() => {
      setStepIdx((prev) => (prev < LOADING_STEPS.length - 1 ? prev + 1 : prev));
    }, 2800);
    return () => clearInterval(timer);
  }, [isLoading]);

  useEffect(() => {
    if (!activeQuote) return;
    const spanKey =
      typeof activeQuote === 'object' &&
      activeQuote.startIdx != null &&
      activeQuote.endIdx != null
        ? `${activeQuote.startIdx}-${activeQuote.endIdx}`
        : (typeof activeQuote === 'string' ? activeQuote : activeQuote.quote || '')
            .toLowerCase()
            .trim();
    const el = quoteRefs.current[spanKey];
    if (el) {
      el.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
  }, [activeQuote]);

  const segments = useMemo(() => {
    if (!analysis || !rawText) return [{ text: rawText, type: 'plain' }];

    const chars = Array.from(rawText);
    const lowerText = rawText.toLowerCase();
    const spans = [];

    const addQuotes = (items, type) => {
      items.forEach((item) => {
        if (
          typeof item.start_idx === 'number' &&
          typeof item.end_idx === 'number' &&
          item.start_idx >= 0 &&
          item.end_idx <= chars.length &&
          item.start_idx < item.end_idx
        ) {
          spans.push({
            start: item.start_idx,
            end: item.end_idx,
            type,
            quote: chars.slice(item.start_idx, item.end_idx).join(''),
          });
          return;
        }
        if (!item.exact_quote) return;
        const q = item.exact_quote.trim();
        if (!q) return;
        const charIdx = lowerText.indexOf(q.toLowerCase());
        if (charIdx !== -1) {
          const startCp = Array.from(rawText.slice(0, charIdx)).length;
          const endCp = startCp + Array.from(q).length;
          spans.push({ start: startCp, end: endCp, type, quote: q });
        }
      });
    };

    addQuotes(analysis.unclear || [], 'unclear');
    addQuotes(analysis.confirmed || [], 'confirmed');

    spans.sort((a, b) => (a.start !== b.start ? a.start - b.start : b.end - a.end));
    const clean = [];
    let cursor = 0;
    for (const s of spans) {
      if (s.start >= cursor) {
        clean.push(s);
        cursor = s.end;
      }
    }

    const result = [];
    let pos = 0;
    for (const s of clean) {
      if (s.start > pos) {
        result.push({ text: chars.slice(pos, s.start).join(''), type: 'plain' });
      }
      result.push({
        text: chars.slice(s.start, s.end).join(''),
        type: s.type,
        start: s.start,
        end: s.end,
        spanKey: `${s.start}-${s.end}`,
        quoteKey: s.quote.toLowerCase().trim(),
      });
      pos = s.end;
    }
    if (pos < chars.length) {
      result.push({ text: chars.slice(pos).join(''), type: 'plain' });
    }
    return result;
  }, [analysis, rawText]);

  const trimmedLen = rawText.trim().length;
  const isTooShort = trimmedLen > 0 && trimmedLen < MIN_TEXT_CHARS;
  const isTooLong = rawText.length > MAX_TEXT_CHARS;
  const canSubmit = trimmedLen >= MIN_TEXT_CHARS && !isTooLong && !isLoading;

  return (
    <section className="flex h-full flex-col rounded-xl border border-slate-200 bg-white dark:border-[#1F1F24] dark:bg-[#0B0B0D]">
      <div className="flex items-center justify-between gap-2 border-b border-slate-200 px-4 py-2.5 dark:border-[#1F1F24]">
        <div>
          <h2 className="text-sm font-semibold text-[#0B132B] dark:text-[#F4F4F5]">
            Client Brief
          </h2>
          <p className="text-[11px] text-slate-500 dark:text-[#A1A1AA]">
            {analysis
              ? 'Click an item on the right to highlight its source span.'
              : 'Paste text or upload .pdf, .txt, or .eml (max 15 MB).'}
          </p>
        </div>

        {analysis ? (
          <button
            type="button"
            onClick={onReset}
            className="flex shrink-0 items-center gap-1.5 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-[#1F1F24] dark:bg-[#111114] dark:text-[#F4F4F5] dark:hover:bg-[#18181B]"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            New Audit
          </button>
        ) : (
          <>
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,.txt,.eml"
              className="hidden"
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) onUploadFile(file);
                e.target.value = '';
              }}
            />
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              disabled={isLoading}
              className="flex shrink-0 items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-semibold text-slate-700 transition hover:bg-slate-50 disabled:opacity-50 dark:border-[#1F1F24] dark:bg-[#111114] dark:text-[#F4F4F5] dark:hover:bg-[#18181B]"
            >
              <FileUp className="h-3.5 w-3.5 text-blue-600 dark:text-blue-400" />
              Upload File
            </button>
          </>
        )}
      </div>

      <div className="flex flex-1 flex-col p-3.5">
        {!analysis ? (
          <>
            {/* Compact TYPE Row */}
            <div className="mb-2 flex items-center gap-1.5 overflow-x-auto pb-0.5">
              <span className="w-12 shrink-0 text-[10px] font-semibold uppercase tracking-wider text-slate-400 dark:text-[#A1A1AA]">
                Type
              </span>
              <div className="flex items-center gap-1.5">
                {PROJECT_TYPE_OPTIONS.map((opt) => (
                  <button
                    key={opt.value}
                    type="button"
                    onClick={() => onChangeProjectType(opt.value)}
                    className={`shrink-0 whitespace-nowrap rounded-md border px-2 py-1 text-[11px] font-medium transition ${
                      projectType === opt.value
                        ? 'border-[#0B132B] bg-[#0B132B] text-white hover:bg-[#16224A] dark:border-[#F4F4F5] dark:bg-[#F4F4F5] dark:text-[#09090B] dark:hover:bg-[#E4E4E7]'
                        : 'border-slate-200 bg-white text-slate-600 hover:border-slate-300 hover:bg-slate-50 hover:text-slate-900 dark:border-[#27272A] dark:bg-[#111114] dark:text-[#A1A1AA] dark:hover:border-[#3F3F46] dark:hover:bg-[#1F1F24] dark:hover:text-[#F4F4F5]'
                    }`}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>
            </div>

            {/* Compact SAMPLE Row */}
            <div className="mb-2.5 flex items-center gap-1.5 overflow-x-auto pb-0.5">
              <span className="w-12 shrink-0 text-[10px] font-semibold uppercase tracking-wider text-slate-400 dark:text-[#A1A1AA]">
                Sample
              </span>
              <div className="flex items-center gap-1.5">
                {DEMO_PRESETS.map((preset) => (
                  <button
                    key={preset.id}
                    type="button"
                    onClick={() => onChangeText(preset.text)}
                    className="shrink-0 whitespace-nowrap rounded-md border border-slate-200 bg-white px-2 py-1 text-[11px] font-medium text-slate-600 transition hover:border-slate-300 hover:bg-slate-50 hover:text-slate-900 dark:border-[#27272A] dark:bg-[#111114] dark:text-[#A1A1AA] dark:hover:border-[#3F3F46] dark:hover:bg-[#1F1F24] dark:hover:text-[#F4F4F5]"
                  >
                    {preset.label}
                  </button>
                ))}
              </div>
            </div>

            <textarea
              value={rawText}
              onChange={(e) => onChangeText(e.target.value)}
              placeholder="Paste the client's WhatsApp message, Slack thread, or email here..."
              className="min-h-[215px] flex-1 resize-none rounded-lg border border-slate-200 bg-slate-50/60 p-3.5 text-sm leading-relaxed text-[#0B132B] outline-none transition placeholder:text-slate-400 focus:border-blue-500 focus:bg-white focus:ring-2 focus:ring-blue-100 dark:border-[#1F1F24] dark:bg-[#111114] dark:text-[#F4F4F5] dark:placeholder:text-[#71717A] dark:focus:border-emerald-500/70 dark:focus:bg-[#111114] dark:focus:ring-emerald-500/15"
            />

            <div className="mt-1.5 flex items-center justify-between text-[11px]">
              <span
                className={
                  isTooShort || isTooLong
                    ? 'font-medium text-rose-600 dark:text-rose-400'
                    : 'text-slate-400 dark:text-[#A1A1AA]'
                }
              >
                {isTooShort
                  ? `Enter at least ${MIN_TEXT_CHARS} characters.`
                  : isTooLong
                  ? `Exceeds maximum ${MAX_TEXT_CHARS.toLocaleString()} characters.`
                  : 'Zero storage: processed strictly in memory.'}
              </span>
              <span className="font-mono text-slate-400 dark:text-[#A1A1AA]">
                {rawText.length.toLocaleString()} / {MAX_TEXT_CHARS.toLocaleString()}
              </span>
            </div>

            {isLoading ? (
              <div className="mt-3 rounded-lg border border-blue-200 bg-blue-50 p-3 dark:border-[#1F1F24] dark:bg-[#111114]">
                <div className="flex items-center gap-2 text-xs font-semibold text-blue-800 dark:text-[#34D399]">
                  <Loader2 className="h-3.5 w-3.5 animate-spin text-blue-600 dark:text-[#34D399]" />
                  {LOADING_STEPS[stepIdx]}
                </div>
                <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-blue-100 dark:bg-[#1F1F24]">
                  <div
                    className="h-full rounded-full bg-blue-600 transition-all duration-500 dark:bg-[#10B981]"
                    style={{ width: `${((stepIdx + 1) / LOADING_STEPS.length) * 100}%` }}
                  />
                </div>
              </div>
            ) : (
              <button
                type="button"
                onClick={onAnalyze}
                disabled={!canSubmit}
                className="mt-3 flex w-full items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-40 dark:bg-[#10B981] dark:text-[#050505] dark:hover:bg-[#34D399]"
              >
                <SearchCheck className="h-4 w-4" />
                Audit Project Request
              </button>
            )}
          </>
        ) : (
          <>
            <div className="mb-2.5 flex items-center gap-4 text-xs font-medium text-slate-600 dark:text-[#A1A1AA]">
              <span className="flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 rounded-sm bg-emerald-200 ring-1 ring-emerald-400 dark:bg-emerald-900 dark:ring-emerald-500" />
                Confirmed
              </span>
              <span className="flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 rounded-sm bg-amber-200 ring-1 ring-amber-400 dark:bg-amber-900 dark:ring-amber-500" />
                Needs Clarification
              </span>
            </div>

            <div className="max-h-[480px] flex-1 overflow-y-auto whitespace-pre-wrap rounded-lg border border-slate-200 bg-slate-50/70 p-3.5 text-sm leading-7 text-[#0B132B] dark:border-[#1F1F24] dark:bg-[#111114] dark:text-[#F4F4F5]">
              {segments.map((seg, i) => {
                if (seg.type === 'plain') return <span key={i}>{seg.text}</span>;

                const isActive = isSelectedMatch(seg, activeQuote);
                const style =
                  seg.type === 'confirmed'
                    ? 'bg-emerald-100 text-emerald-950 border-b-2 border-emerald-400 dark:bg-emerald-950/80 dark:text-emerald-200 dark:border-emerald-500'
                    : 'bg-amber-100 text-amber-950 border-b-2 border-amber-400 dark:bg-amber-950/80 dark:text-amber-200 dark:border-amber-500';

                return (
                  <mark
                    key={i}
                    ref={(el) => {
                      if (seg.spanKey) quoteRefs.current[seg.spanKey] = el;
                      if (seg.quoteKey) quoteRefs.current[seg.quoteKey] = el;
                    }}
                    className={`rounded px-1 py-0.5 transition ${style} ${
                      isActive ? 'active-quote-flash' : ''
                    }`}
                  >
                    {seg.text}
                  </mark>
                );
              })}
            </div>

            <div className="mt-2.5 flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-[11px] font-medium text-slate-600 dark:border-[#1F1F24] dark:bg-[#111114] dark:text-[#A1A1AA]">
              <span>Stateless · Zero Persistence</span>
              <span className="font-semibold text-emerald-700 dark:text-[#34D399]">
                Evidence Grounded Verbatim
              </span>
            </div>
          </>
        )}
      </div>
    </section>
  );
}
