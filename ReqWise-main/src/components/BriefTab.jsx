import React from 'react';
import { CheckSquare, Copy, Plus, Square } from 'lucide-react';

const BRIEF_FIELDS = [
  { key: 'project_goal', label: 'Project Goal' },
  { key: 'pages_and_scope', label: 'Pages & Scope' },
  { key: 'key_features', label: 'Key Features' },
  { key: 'content_and_assets', label: 'Content & Assets Owner' },
  { key: 'timeline_and_deadline', label: 'Timeline & Deadline' },
  { key: 'budget_and_constraints', label: 'Budget & Constraints' },
  { key: 'definition_of_done', label: 'Definition of Done' },
];

export default function BriefTab({
  brief,
  onUpdateBriefField,
  deliverables,
  onToggleDeliverable,
  onAddDeliverable,
  onCopyBrief,
}) {
  const [newItem, setNewItem] = React.useState('');

  const handleAdd = (e) => {
    e.preventDefault();
    if (!newItem.trim()) return;
    onAddDeliverable(newItem.trim());
    setNewItem('');
  };

  return (
    <div className="space-y-5">
      {/* Editable Brief */}
      <div>
        <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-sm font-semibold text-[#0B132B] dark:text-[#F4F4F5]">
              Editable Draft Brief
            </h3>
            <p className="text-xs text-slate-500 dark:text-[#A1A1AA]">
              Resolve "To be confirmed" fields inline to update your Readiness Score live.
            </p>
          </div>
          <button
            type="button"
            onClick={onCopyBrief}
            className="flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-[#1F1F24] dark:bg-[#111114] dark:text-[#F4F4F5] dark:hover:bg-[#18181B]"
          >
            <Copy className="h-3.5 w-3.5 text-blue-600 dark:text-[#34D399]" />
            Copy Markdown
          </button>
        </div>

        <div className="space-y-2.5">
          {BRIEF_FIELDS.map(({ key, label }) => {
            const val = brief[key] || '';
            const isTbc = !val.trim() || val.toLowerCase().includes('to be confirmed');

            return (
              <div
                key={key}
                className={`rounded-lg border p-2.5 transition ${
                  isTbc
                    ? 'border-amber-200 bg-amber-50/25 dark:border-amber-900/60 dark:bg-[#111114]'
                    : 'border-slate-200 bg-white dark:border-[#1F1F24] dark:bg-[#111114]'
                }`}
              >
                <div className="mb-1 flex items-center justify-between gap-2">
                  <label className="text-[11px] font-semibold uppercase tracking-wide text-slate-500 dark:text-[#A1A1AA]">
                    {label}
                  </label>
                  {isTbc && (
                    <span className="rounded bg-amber-100 px-2 py-0.5 text-[10px] font-semibold text-amber-800 dark:bg-amber-950/80 dark:text-amber-300">
                      To be confirmed
                    </span>
                  )}
                </div>
                <textarea
                  rows={2}
                  value={val}
                  onChange={(e) => onUpdateBriefField(key, e.target.value)}
                  className="w-full resize-y bg-transparent text-sm leading-relaxed text-[#0B132B] outline-none dark:text-[#F4F4F5]"
                />
              </div>
            );
          })}
        </div>
      </div>

      {/* Deliverables Checklist */}
      <div>
        <h3 className="mb-2 text-sm font-semibold text-[#0B132B] dark:text-[#F4F4F5]">
          Deliverables Checklist ({deliverables.length})
        </h3>
        {deliverables.length === 0 ? (
          <p className="rounded-lg border border-dashed border-slate-200 px-3.5 py-2.5 text-xs text-slate-500 dark:border-[#1F1F24] dark:text-[#A1A1AA]">
            No deliverables identified yet. Add one below.
          </p>
        ) : (
          <div className="space-y-1.5">
            {deliverables.map((d) => {
              const isConfirmedStatus = d.status === 'confirmed';
              return (
                <button
                  key={d.id}
                  type="button"
                  onClick={() => onToggleDeliverable(d.id)}
                  className="flex w-full items-center justify-between gap-3 rounded-lg border border-slate-200 bg-white px-3 py-2 text-left transition hover:border-blue-300 dark:border-[#1F1F24] dark:bg-[#111114] dark:hover:border-[#3F3F46]"
                >
                  <div className="flex min-w-0 items-center gap-2.5">
                    {d.checked ? (
                      <CheckSquare className="h-4 w-4 shrink-0 text-emerald-600 dark:text-[#34D399]" />
                    ) : (
                      <Square className="h-4 w-4 shrink-0 text-slate-400 dark:text-[#71717A]" />
                    )}
                    <span
                      className={`truncate text-sm font-medium ${
                        d.checked
                          ? 'text-slate-400 line-through dark:text-[#71717A]'
                          : 'text-[#0B132B] dark:text-[#F4F4F5]'
                      }`}
                    >
                      {d.item}
                    </span>
                  </div>
                  <span
                    className={`shrink-0 rounded px-2 py-0.5 text-[10px] font-semibold ${
                      isConfirmedStatus
                        ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950/80 dark:text-emerald-300'
                        : 'bg-amber-100 text-amber-800 dark:bg-amber-950/80 dark:text-amber-300'
                    }`}
                  >
                    {isConfirmedStatus ? 'Verified' : 'TBC'}
                  </span>
                </button>
              );
            })}
          </div>
        )}

        <form onSubmit={handleAdd} className="mt-2.5 flex gap-2">
          <input
            type="text"
            value={newItem}
            onChange={(e) => setNewItem(e.target.value)}
            placeholder="Add a deliverable item..."
            className="flex-1 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs text-[#0B132B] outline-none focus:border-blue-500 dark:border-[#1F1F24] dark:bg-[#111114] dark:text-[#F4F4F5] dark:placeholder:text-[#71717A]"
          />
          <button
            type="submit"
            className="flex items-center gap-1 rounded-lg bg-[#0B132B] px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800 dark:bg-[#F4F4F5] dark:text-[#050505] dark:hover:bg-white"
          >
            <Plus className="h-3.5 w-3.5" />
            Add
          </button>
        </form>
      </div>
    </div>
  );
}
