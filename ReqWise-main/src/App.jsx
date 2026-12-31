import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  AlertCircle,
  ClipboardList,
  GitBranch,
  MessageSquare,
  Quote,
  ShieldAlert,
  X,
} from 'lucide-react';
import Header from './components/Header';
import SourcePanel from './components/SourcePanel';
import AuditTab from './components/AuditTab';
import BriefTab from './components/BriefTab';
import BlockerGraphTab from './components/BlockerGraphTab';
import QuestionsTab from './components/QuestionsTab';
import SignOffModal from './components/SignOffModal';
import ReqWiseLogo from './components/ReqWiseLogo';
import { analyzeProjectFile, analyzeProjectText } from './utils/api';
import { exportSignedPdf } from './utils/pdfExport';

const TABS = [
  { id: 'audit', label: 'Requirement Audit', icon: ShieldAlert },
  { id: 'brief', label: 'Brief & Checklist', icon: ClipboardList },
  { id: 'graph', label: 'Blocker Graph', icon: GitBranch },
  { id: 'questions', label: 'Client Questions', icon: MessageSquare },
];

const HERO_PILLARS = [
  {
    title: 'Verbatim Quote Check',
    description: 'Flags vague terms (ASAP, simple, modern) against exact client wording.',
    icon: Quote,
    accent: 'text-emerald-600 dark:text-[#34D399]',
  },
  {
    title: 'Missing Decision Alerts',
    description: 'Surfaces unstated budgets, deadlines, and scope gaps before quoting.',
    icon: AlertCircle,
    accent: 'text-amber-600 dark:text-amber-400',
  },
  {
    title: 'Interactive Blocker Graph',
    description: 'Maps every open issue directly to the deliverables it blocks.',
    icon: GitBranch,
    accent: 'text-blue-600 dark:text-blue-400',
  },
];

const THEME_STORAGE_KEY = 'reqwise-theme';

function getInitialTheme() {
  if (typeof window === 'undefined') return 'light';
  const saved = window.localStorage.getItem(THEME_STORAGE_KEY);
  const initial = saved === 'dark' ? 'dark' : 'light';
  document.documentElement.classList.toggle('dark', initial === 'dark');
  document.documentElement.setAttribute('data-theme', initial);
  return initial;
}

function countTbcFields(briefObj) {
  const values = Object.values(briefObj || {});
  if (values.length === 0) return 0;
  return values.filter(
    (val) => !val || !String(val).trim() || String(val).toLowerCase().includes('to be confirmed')
  ).length;
}

export default function App() {
  const [theme, setTheme] = useState(getInitialTheme);
  const [rawText, setRawText] = useState('');
  const [projectType, setProjectType] = useState('website');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState('');
  const [analysis, setAnalysis] = useState(null);
  const [brief, setBrief] = useState({});
  const [initialTbcCount, setInitialTbcCount] = useState(0);
  const [deliverables, setDeliverables] = useState([]);
  const [activeTab, setActiveTab] = useState('audit');
  const [showBriefInGraph, setShowBriefInGraph] = useState(false);
  const [activeQuote, setActiveQuote] = useState(null);
  const [signOffOpen, setSignOffOpen] = useState(false);
  const [approvedInfo, setApprovedInfo] = useState(null);
  const [toast, setToast] = useState('');
  const [showSplash, setShowSplash] = useState(true);
  const [splashFading, setSplashFading] = useState(false);
  const toastTimerRef = useRef(null);

  const isDark = theme === 'dark';

  useEffect(() => {
    const fadeTimer = window.setTimeout(() => setSplashFading(true), 1600);
    const hideTimer = window.setTimeout(() => setShowSplash(false), 2100);
    return () => {
      window.clearTimeout(fadeTimer);
      window.clearTimeout(hideTimer);
    };
  }, []);

  useEffect(() => {
    document.documentElement.classList.toggle('dark', isDark);
    document.documentElement.setAttribute('data-theme', theme);
    window.localStorage.setItem(THEME_STORAGE_KEY, theme);
  }, [theme, isDark]);

  useEffect(() => {
    return () => {
      if (toastTimerRef.current) clearTimeout(toastTimerRef.current);
    };
  }, []);

  const showToast = (msg) => {
    setToast(msg);
    if (toastTimerRef.current) clearTimeout(toastTimerRef.current);
    toastTimerRef.current = setTimeout(() => setToast(''), 2600);
  };

  const readinessScore = useMemo(() => {
    if (!analysis) return 0;
    const baseScore = typeof analysis.readiness_score === 'number' ? analysis.readiness_score : 0;
    const clampedBase = Math.min(100, Math.max(0, Math.round(baseScore)));
    const currentTbc = countTbcFields(brief);
    if (currentTbc === initialTbcCount) return clampedBase;
    if (initialTbcCount === 0) {
      return Math.max(0, clampedBase - currentTbc * 10);
    }
    const resolvedDelta = initialTbcCount - currentTbc;
    if (resolvedDelta > 0) {
      return Math.min(
        100,
        Math.round(clampedBase + ((100 - clampedBase) * resolvedDelta) / initialTbcCount)
      );
    }
    return Math.max(0, Math.round(clampedBase * (1 - (currentTbc - initialTbcCount) / 7)));
  }, [analysis, brief, initialTbcCount]);

  const applyAnalysisResult = (data) => {
    const nextBrief = data.draft_brief || {};
    setAnalysis(data);
    setBrief(nextBrief);
    setInitialTbcCount(countTbcFields(nextBrief));
    setDeliverables(data.deliverables_checklist || []);
    setApprovedInfo(null);
    setActiveQuote(null);
    setShowBriefInGraph(false);
    setActiveTab('audit');
  };

  const handleSelectTab = (tabId) => {
    setActiveTab(tabId);
    if (tabId === 'graph') {
      setShowBriefInGraph(false);
    }
  };

  const handleAnalyze = async () => {
    setError('');
    setIsLoading(true);
    try {
      const data = await analyzeProjectText(rawText, projectType);
      applyAnalysisResult(data);
    } catch (err) {
      setError(err.message || 'Failed to analyze request.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleUploadFile = async (file) => {
    setError('');
    setIsLoading(true);
    try {
      const { extractedText, analysis: data } = await analyzeProjectFile(file, projectType);
      setRawText(extractedText);
      applyAnalysisResult(data);
      showToast(`Analyzed ${file.name}`);
    } catch (err) {
      setError(err.message || 'File analysis failed.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleCopyBrief = async () => {
    const md = [
      `# Project Brief (Readiness: ${readinessScore}%)`,
      ...Object.entries(brief).map(
        ([k, v]) => `**${k.replace(/_/g, ' ').toUpperCase()}:** ${v}`
      ),
      '',
      '## Deliverables Checklist',
      ...deliverables.map((d) => `- [${d.checked ? 'x' : ' '}] ${d.item}`),
    ].join('\n');
    try {
      await navigator.clipboard.writeText(md);
      showToast('Brief copied as Markdown');
    } catch {
      showToast('Unable to access clipboard');
    }
  };

  const handleCopyQuestions = async () => {
    const qs = analysis?.client_questions || [];
    const fallbackMsg = `Hi! Thanks for sharing the project details. Before we lock in the timeline and quote, could you clarify these quick points?\n\n${qs
      .map((q, i) => `${i + 1}. [${q.priority}] ${q.question}`)
      .join('\n')}\n\nOnce confirmed, I'll finalize the brief and we can get started right away.`;
    const msg = analysis?.copy_ready_chat_message || fallbackMsg;
    try {
      await navigator.clipboard.writeText(msg);
      showToast('Client message copied to clipboard');
    } catch {
      showToast('Unable to access clipboard');
    }
  };

  const handleApproveSignOff = ({ clientName, answersByField, timestamp }) => {
    setBrief((prev) => {
      const updated = { ...prev };
      Object.entries(answersByField).forEach(([field, entries]) => {
        const joined = entries
          .map((item) => item.trim())
          .filter(Boolean)
          .join('\n');
        if (joined) {
          updated[field] = joined;
        }
      });
      return updated;
    });
    setApprovedInfo({ clientName, timestamp });
    showToast('Brief approved (v2)');
  };

  const handleExportPdf = async () => {
    try {
      await exportSignedPdf({
        brief,
        deliverables,
        readinessScore,
        clientName: approvedInfo?.clientName,
        approvedAt: approvedInfo?.timestamp,
        analysis,
      });
      showToast('PDF downloaded');
    } catch {
      showToast('Failed to generate PDF');
    }
  };

  const handleExportJson = () => {
    const exportedAtUtc = new Date().toISOString().replace(/\.\d{3}Z$/, 'Z');
    const payload = {
      schema_version: 'reqwise-export-v1',
      exported_at_utc: exportedAtUtc,
      project_type: projectType,
      readiness_score: readinessScore,
      approved_info: approvedInfo || null,
      raw_text: rawText,
      brief,
      confirmed_items: analysis?.confirmed || [],
      unclear_items: analysis?.unclear || [],
      missing_items: analysis?.missing || [],
      deliverables_checklist: deliverables,
      client_questions: analysis?.client_questions || [],
      impact_graph: analysis?.impact_graph || { nodes: [], edges: [] },
      analysis_result: analysis,
    };

    const blob = new Blob([JSON.stringify(payload, null, 2)], {
      type: 'application/json',
    });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `ReqWise-Brief-${Date.now()}.reqwise.json`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
    showToast('JSON exported');
  };

  const isGraphTab = Boolean(analysis && activeTab === 'graph');
  const isFullGraph = Boolean(isGraphTab && !showBriefInGraph);

  return (
    <div
      data-theme={theme}
      className={`flex flex-col bg-[#F8FAFC] text-[#0B132B] dark:bg-black dark:text-[#F4F4F5] ${
        isDark ? 'dark ' : ''
      }${isGraphTab ? 'h-screen overflow-hidden' : 'min-h-screen'}`}
    >
      {showSplash && (
        <div
          aria-hidden="true"
          className={`fixed inset-0 z-50 flex items-center justify-center bg-[#F8FAFC] transition-opacity duration-500 dark:bg-[#050505] ${
            splashFading ? 'pointer-events-none opacity-0' : 'opacity-100'
          }`}
        >
          <ReqWiseLogo />
        </div>
      )}
      <Header
        readinessScore={readinessScore}
        hasAnalysis={Boolean(analysis)}
        theme={theme}
        onToggleTheme={() => setTheme((prev) => (prev === 'dark' ? 'light' : 'dark'))}
        onOpenSignOff={() => setSignOffOpen(true)}
        onExportJson={handleExportJson}
        onExportPdf={handleExportPdf}
        approvedInfo={approvedInfo}
      />

      {error && (
        <div className="mx-auto mt-3 w-full max-w-[1560px] shrink-0 px-4 sm:px-5">
          <div
            role="alert"
            className="flex items-start justify-between gap-3 rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs font-medium text-rose-800 dark:border-rose-900/70 dark:bg-rose-950/60 dark:text-rose-200"
          >
            <span>{error}</span>
            <button
              type="button"
              onClick={() => setError('')}
              aria-label="Dismiss error"
              className="rounded p-0.5 text-rose-500 hover:bg-rose-100 hover:text-rose-700 dark:text-rose-300 dark:hover:bg-rose-900/60"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>
      )}

      {/* Main Workspace */}
      <main
        className={`mx-auto w-full max-w-[1560px] flex-1 p-3 sm:p-4 ${
          isGraphTab ? 'flex min-h-0 flex-col' : 'flex flex-col'
        }`}
      >
        <div
          className={
            isFullGraph
              ? 'flex min-h-0 flex-1 flex-col'
              : isGraphTab
              ? 'grid min-h-0 flex-1 grid-cols-1 gap-3.5 lg:grid-cols-12'
              : !analysis
              ? 'grid flex-1 grid-cols-1 gap-4 lg:min-h-[calc(100vh-84px)] lg:grid-cols-12'
              : 'grid grid-cols-1 gap-4 lg:grid-cols-12'
          }
        >
          {!isFullGraph && (
            <div className={isGraphTab ? 'min-h-0 overflow-hidden lg:col-span-5' : 'lg:col-span-5'}>
              <SourcePanel
                rawText={rawText}
                projectType={projectType}
                onChangeProjectType={setProjectType}
                onChangeText={setRawText}
                onAnalyze={handleAnalyze}
                onUploadFile={handleUploadFile}
                onReset={() => {
                  setAnalysis(null);
                  setActiveQuote(null);
                  setShowBriefInGraph(false);
                  setError('');
                }}
                isLoading={isLoading}
                analysis={analysis}
                activeQuote={activeQuote}
              />
            </div>
          )}

          <div
            className={`flex flex-col rounded-xl border border-slate-200 dark:border-[#1F1F24] ${
              !analysis
                ? 'relative min-h-[calc(100vh-84px)] overflow-hidden bg-white dark:bg-[#050505] lg:col-span-7'
                : isFullGraph
                ? 'min-h-0 flex-1 bg-white dark:bg-[#0B0B0D]'
                : isGraphTab
                ? 'min-h-0 flex-1 bg-white dark:bg-[#0B0B0D] lg:col-span-7'
                : 'bg-white dark:bg-[#0B0B0D] lg:col-span-7'
            }`}
          >
            {!analysis ? (
              <div className="relative flex h-full w-full flex-1 flex-col items-center justify-center overflow-hidden px-5 py-7 text-center sm:px-8">
                {/* Edge-to-edge dot grid + subtle ambient glow */}
                <div aria-hidden="true" className="hero-dot-grid pointer-events-none absolute inset-0" />
                <div aria-hidden="true" className="hero-ambient-glow pointer-events-none absolute inset-0" />

                <div className="relative z-10 flex w-full max-w-2xl flex-col items-center">
                  <ReqWiseLogo className="mb-3" />

                  <h3 className="text-lg font-bold tracking-tight text-[#0B132B] sm:text-xl dark:text-[#F8FAFC]">
                    Ready to Audit a Project Request
                  </h3>
                  <p className="mt-1.5 max-w-lg text-xs leading-relaxed text-slate-600 sm:text-[13px] dark:text-[#A1A1AA]">
                    Paste a client message or upload a brief on the left. ReqWise grounds explicit
                    requirements verbatim and flags vague terms and missing decisions before quoting.
                  </p>

                  {/* 3 High-Signal Feature Cards */}
                  <div className="mt-5 grid w-full grid-cols-1 gap-2.5 sm:grid-cols-3">
                    {HERO_PILLARS.map((pillar) => {
                      const Icon = pillar.icon;
                      return (
                        <div
                          key={pillar.title}
                          className="rounded-xl border border-slate-200/90 bg-white/85 p-3 text-left backdrop-blur-xs transition hover:border-slate-300 dark:border-[#1F1F24] dark:bg-[#0B0B0D]/90 dark:hover:border-[#2E2E36]"
                        >
                          <div className="flex items-center gap-1.5">
                            <Icon className={`h-3.5 w-3.5 shrink-0 ${pillar.accent}`} />
                            <h4 className="text-xs font-semibold text-[#0B132B] dark:text-[#F4F4F5]">
                              {pillar.title}
                            </h4>
                          </div>
                          <p className="mt-1 text-[11px] leading-snug text-slate-500 dark:text-[#A1A1AA]">
                            {pillar.description}
                          </p>
                        </div>
                      );
                    })}
                  </div>

                  {/* Subtle Micro-Strip */}
                  <div className="mt-5 text-[11px] font-medium uppercase tracking-[0.14em] text-slate-400 dark:text-[#71717A]">
                    Stateless • Zero Storage • Deterministic Rules
                  </div>
                </div>
              </div>
            ) : (
              <>
                <div className="flex shrink-0 items-center justify-between gap-2 overflow-x-auto border-b border-slate-200 px-3.5 pt-1.5 dark:border-[#1F1F24]">
                  <div className="flex gap-1">
                    {TABS.map((tab) => {
                      const Icon = tab.icon;
                      const active = activeTab === tab.id;
                      return (
                        <button
                          key={tab.id}
                          type="button"
                          onClick={() => handleSelectTab(tab.id)}
                          className={`flex shrink-0 items-center gap-1.5 border-b-2 px-3 py-2 text-xs font-semibold transition ${
                            active
                              ? 'border-blue-600 text-blue-600 dark:border-[#34D399] dark:text-[#34D399]'
                              : 'border-transparent text-slate-500 hover:text-slate-800 dark:text-[#A1A1AA] dark:hover:text-[#F4F4F5]'
                          }`}
                        >
                          <Icon className="h-3.5 w-3.5" />
                          {tab.label}
                        </button>
                      );
                    })}
                  </div>
                  {analysis.meta && (
                    <span className="hidden shrink-0 rounded bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600 sm:inline-block dark:bg-[#111114] dark:text-[#A1A1AA] dark:ring-1 dark:ring-[#1F1F24]">
                      {analysis.meta.fallback_mode ? 'Deterministic Rules' : 'AI + Verifier'}
                      {analysis.meta.pii_masked_count > 0
                        ? ` · ${analysis.meta.pii_masked_count} PII masked`
                        : ''}
                    </span>
                  )}
                </div>

                <div
                  className={
                    isGraphTab
                      ? 'flex min-h-0 flex-1 flex-col overflow-hidden p-3'
                      : 'flex-1 overflow-y-auto p-4'
                  }
                >
                  {activeTab === 'audit' && (
                    <AuditTab
                      analysis={analysis}
                      activeQuote={activeQuote}
                      onSelectQuote={setActiveQuote}
                    />
                  )}
                  {activeTab === 'brief' && (
                    <BriefTab
                      brief={brief}
                      onUpdateBriefField={(k, v) =>
                        setBrief((prev) => ({ ...prev, [k]: v }))
                      }
                      deliverables={deliverables}
                      onToggleDeliverable={(id) =>
                        setDeliverables((prev) =>
                          prev.map((d) => (d.id === id ? { ...d, checked: !d.checked } : d))
                        )
                      }
                      onAddDeliverable={(item) =>
                        setDeliverables((prev) => [
                          ...prev,
                          { id: `d-${Date.now()}`, item, status: 'confirmed', checked: false },
                        ])
                      }
                      onCopyBrief={handleCopyBrief}
                    />
                  )}
                  {activeTab === 'graph' && (
                    <BlockerGraphTab
                      impactGraph={analysis.impact_graph}
                      dependencies={analysis.dependencies}
                      quickQuestions={analysis.client_questions}
                      isDark={isDark}
                      showBrief={showBriefInGraph}
                      onToggleBrief={() => setShowBriefInGraph((prev) => !prev)}
                      onBackToAudit={() => handleSelectTab('audit')}
                    />
                  )}
                  {activeTab === 'questions' && (
                    <QuestionsTab
                      questions={analysis.client_questions}
                      copyReadyMessage={analysis.copy_ready_chat_message}
                      onCopyQuestions={handleCopyQuestions}
                    />
                  )}
                </div>
              </>
            )}
          </div>
        </div>
      </main>

      <SignOffModal
        key={analysis?.raw_text || 'empty'}
        isOpen={signOffOpen}
        onClose={() => setSignOffOpen(false)}
        questions={analysis?.client_questions || []}
        initialBrief={brief}
        onApprove={handleApproveSignOff}
        onExportPdf={handleExportPdf}
      />

      {toast && (
        <div className="fixed bottom-4 right-4 z-50 rounded-lg bg-[#0B132B] px-3.5 py-2 text-xs font-medium text-white shadow-md dark:border dark:border-[#1F1F24] dark:bg-[#111114] dark:text-[#F4F4F5]">
          {toast}
        </div>
      )}
    </div>
  );
}
