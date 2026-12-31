import React from 'react';
import { CheckCircle2, FileDown, FileJson, Moon, ShieldCheck, Sun, UserCheck } from 'lucide-react';

export default function Header({
  readinessScore,
  hasAnalysis,
  theme,
  onToggleTheme,
  onOpenSignOff,
  onExportJson,
  onExportPdf,
  approvedInfo,
}) {
  const isDark = theme === 'dark';
  const clampedScore = Math.min(100, Math.max(0, Math.round(Number(readinessScore) || 0)));
  const scoreColor =
    clampedScore >= 80
      ? 'bg-emerald-500'
      : clampedScore >= 50
      ? 'bg-amber-500'
      : 'bg-rose-500';

  return (
    <header className="sticky top-0 z-30 border-b border-slate-200 bg-white dark:border-[#1F1F24] dark:bg-[#0B0B0D]">
      <div className="mx-auto flex max-w-[1560px] flex-wrap items-center justify-between gap-3 px-4 py-2.5 sm:px-5">
        {/* Brand */}
        <div className="flex items-center gap-2.5">
          <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-[#0B132B] text-white dark:bg-[#111114] dark:text-[#34D399] dark:ring-1 dark:ring-[#1F1F24]">
            <ShieldCheck className="h-4 w-4" />
          </div>
          <div className="flex items-baseline gap-2">
            <span className="text-sm font-bold tracking-tight text-[#0B132B] dark:text-[#F4F4F5]">
              ReqWise
            </span>
            <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-slate-600 dark:bg-[#111114] dark:text-[#A1A1AA] dark:ring-1 dark:ring-[#1F1F24]">
              Stateless
            </span>
            <span className="hidden text-[11px] text-slate-500 md:inline dark:text-[#A1A1AA]">
              Evidence-First Scope Auditor
            </span>
          </div>
        </div>

        {/* Readiness Progress */}
        {hasAnalysis && (
          <div className="flex min-w-[180px] max-w-xs flex-1 flex-col gap-1">
            <div className="flex items-center justify-between text-[11px] font-medium">
              <span className="text-slate-600 dark:text-[#A1A1AA]">Brief Readiness</span>
              <span className="font-semibold text-[#0B132B] dark:text-[#F4F4F5]">
                {clampedScore}%
              </span>
            </div>
            <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-[#1F1F24]">
              <div
                className={`h-full rounded-full ${scoreColor}`}
                style={{ width: `${clampedScore}%`, transition: 'width 0.3s ease' }}
              />
            </div>
          </div>
        )}

        {/* Controls */}
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={onToggleTheme}
            aria-label={isDark ? 'Switch to light mode' : 'Switch to dark mode'}
            title={isDark ? 'Switch to Light Mode' : 'Switch to True Black Dark Mode'}
            className="flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 transition hover:bg-slate-50 dark:border-[#1F1F24] dark:bg-[#111114] dark:text-[#F4F4F5] dark:hover:bg-[#18181B]"
          >
            {isDark ? (
              <>
                <Sun className="h-3.5 w-3.5 text-amber-400" />
                <span className="hidden sm:inline">Light</span>
              </>
            ) : (
              <>
                <Moon className="h-3.5 w-3.5 text-slate-600" />
                <span className="hidden sm:inline">Dark</span>
              </>
            )}
          </button>

          {hasAnalysis && (
            <>
              <button
                type="button"
                onClick={onOpenSignOff}
                className="flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-semibold text-slate-700 transition hover:bg-slate-50 dark:border-[#1F1F24] dark:bg-[#111114] dark:text-[#F4F4F5] dark:hover:bg-[#18181B]"
              >
                {approvedInfo ? (
                  <>
                    <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />
                    Approved
                  </>
                ) : (
                  <>
                    <UserCheck className="h-3.5 w-3.5 text-blue-500" />
                    Sign-Off
                  </>
                )}
              </button>

              <button
                type="button"
                onClick={onExportJson}
                title="Download brief state as .reqwise.json"
                className="flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-semibold text-slate-700 transition hover:bg-slate-50 dark:border-[#1F1F24] dark:bg-[#111114] dark:text-[#F4F4F5] dark:hover:bg-[#18181B]"
              >
                <FileJson className="h-3.5 w-3.5 text-slate-500 dark:text-[#A1A1AA]" />
                Export JSON
              </button>

              <button
                type="button"
                onClick={onExportPdf}
                className="flex items-center gap-1.5 rounded-lg bg-[#0B132B] px-2.5 py-1 text-xs font-semibold text-white transition hover:bg-slate-800 dark:bg-[#F4F4F5] dark:text-[#050505] dark:hover:bg-white"
              >
                <FileDown className="h-3.5 w-3.5" />
                Export PDF
              </button>
            </>
          )}
        </div>
      </div>
    </header>
  );
}
