import { MOCK_ANALYSIS } from '../data/presets';

const RAW_API_BASE = (import.meta.env.VITE_API_URL || '').trim().replace(/\/+$/, '');
const IS_LOCAL_API_URL = /^https?:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/i.test(RAW_API_BASE);
const API_BASE = import.meta.env.PROD && IS_LOCAL_API_URL ? '' : RAW_API_BASE;

const ANALYZE_TEXT_ENDPOINT = `${API_BASE}/api/analyze`;
const ANALYZE_FILE_ENDPOINT = `${API_BASE}/api/analyze/file`;

export const MIN_TEXT_CHARS = 5;
export const MAX_TEXT_CHARS = 50000;
export const MAX_UPLOAD_BYTES = 15 * 1024 * 1024;
export const ALLOWED_FILE_EXTENSIONS = ['.pdf', '.txt', '.eml'];

export const PROJECT_TYPE_OPTIONS = [
  { value: 'website', label: 'Website' },
  { value: 'web_app', label: 'Web App' },
  { value: 'mobile_app', label: 'Mobile App' },
  { value: 'general', label: 'General Software' },
];

const CATEGORY_LABELS = {
  pages_scope: 'Pages & Scope',
  core_features: 'Core Features',
  content_owner: 'Content & Assets',
  timeline_deadline: 'Timeline & Deadline',
  definition_of_done: 'Definition of Done',
  budget: 'Budget',
};

const CATEGORY_TO_BRIEF_FIELD = {
  pages_scope: 'pages_and_scope',
  core_features: 'key_features',
  content_owner: 'content_and_assets',
  timeline_deadline: 'timeline_and_deadline',
  budget: 'budget_and_constraints',
  definition_of_done: 'definition_of_done',
};

function formatCategoryLabel(rawCategory) {
  if (!rawCategory) return 'General';
  const key = String(rawCategory).trim().toLowerCase();
  if (CATEGORY_LABELS[key]) return CATEGORY_LABELS[key];
  return key
    .replace(/[_-]+/g, ' ')
    .replace(/\b\w/g, (ch) => ch.toUpperCase());
}

function mapCategoryToBriefField(rawCategory) {
  if (!rawCategory) return 'definition_of_done';
  const key = String(rawCategory).trim().toLowerCase();
  if (CATEGORY_TO_BRIEF_FIELD[key]) return CATEGORY_TO_BRIEF_FIELD[key];
  if (key in CATEGORY_TO_BRIEF_FIELD) return CATEGORY_TO_BRIEF_FIELD[key];
  if (Object.values(CATEGORY_TO_BRIEF_FIELD).includes(key)) return key;
  return 'definition_of_done';
}

function extractSectionValue(sections, headingName) {
  const section = sections.find(
    (s) => s?.heading && s.heading.toLowerCase() === headingName.toLowerCase()
  );
  if (!section) return 'To be confirmed';

  const confirmedLines = Array.isArray(section.confirmed) ? section.confirmed : [];
  const tbcLines = Array.isArray(section.to_be_confirmed) ? section.to_be_confirmed : [];

  if (confirmedLines.length > 0 && tbcLines.length > 0) {
    return [...confirmedLines, ...tbcLines].join('\n');
  }
  if (confirmedLines.length > 0) {
    return confirmedLines.join('\n');
  }
  if (tbcLines.length > 0) {
    return tbcLines.join('\n');
  }
  return 'To be confirmed';
}

function extractBudgetAndConstraints(raw, sections) {
  const confirmedItems = Array.isArray(raw.confirmed_items) ? raw.confirmed_items : [];
  const budgetItems = confirmedItems
    .filter((item) => String(item.category || '').toLowerCase() === 'budget')
    .map((item) => `${item.title}: ${item.summary || item.quote}`);

  const extraSection = sections.find(
    (s) => s?.heading && s.heading.toLowerCase().includes('constraints')
  );
  const extraLines = Array.isArray(extraSection?.confirmed) ? extraSection.confirmed : [];

  const combined = Array.from(new Set([...budgetItems, ...extraLines]));
  return combined.length > 0 ? combined.join('\n') : 'To be confirmed';
}

function buildDraftBriefFields(raw) {
  const draft = raw.draft_brief;
  if (draft && typeof draft === 'object' && !Array.isArray(draft.sections) && 'project_goal' in draft) {
    return {
      project_goal: draft.project_goal || 'To be confirmed',
      pages_and_scope: draft.pages_and_scope || 'To be confirmed',
      key_features: draft.key_features || 'To be confirmed',
      content_and_assets: draft.content_and_assets || 'To be confirmed',
      timeline_and_deadline: draft.timeline_and_deadline || 'To be confirmed',
      budget_and_constraints: draft.budget_and_constraints || 'To be confirmed',
      definition_of_done: draft.definition_of_done || 'To be confirmed',
    };
  }

  const sections = Array.isArray(draft?.sections) ? draft.sections : [];
  return {
    project_goal: draft?.summary || 'To be confirmed',
    pages_and_scope: extractSectionValue(sections, 'Pages & Screen Scope'),
    key_features: extractSectionValue(sections, 'Core Features & Integrations'),
    content_and_assets: extractSectionValue(sections, 'Content & Asset Ownership'),
    timeline_and_deadline: extractSectionValue(sections, 'Timeline & Target Deadline'),
    budget_and_constraints: extractBudgetAndConstraints(raw, sections),
    definition_of_done: extractSectionValue(sections, 'Definition of Done & Handoff'),
  };
}

function buildDependenciesFromImpactGraph(impactGraph) {
  const nodes = Array.isArray(impactGraph?.nodes) ? impactGraph.nodes : [];
  const edges = Array.isArray(impactGraph?.edges) ? impactGraph.edges : [];
  if (nodes.length === 0 || edges.length === 0) return [];

  const nodeMap = new Map(nodes.map((n) => [n.id, n]));
  return edges
    .map((edge) => {
      const src = nodeMap.get(edge.source);
      const tgt = nodeMap.get(edge.target);
      if (!src || !tgt) return null;
      return {
        blocker: src.data?.label || src.id,
        blocks: tgt.data?.label || tgt.id,
        type: src.data?.kind || 'missing',
      };
    })
    .filter(Boolean);
}

/**
 * Normalizes backend AnalyzeResponse JSON into the UI shape consumed by all ReqWise tabs.
 */
export function normalizeResponse(raw) {
  if (!raw || typeof raw !== 'object') {
    throw new Error('Unexpected empty response received from the ReqWise API.');
  }

  const confirmed = (raw.confirmed_items || raw.confirmed || []).map((item, idx) => ({
    id: item.id || `c-${idx}`,
    category: formatCategoryLabel(item.category || item.type || 'Requirement'),
    raw_category: item.category || '',
    point: item.summary || item.point || item.title || String(item),
    title: item.title || '',
    exact_quote: item.quote ?? item.exact_quote ?? '',
    start_idx: typeof item.start_idx === 'number' ? item.start_idx : null,
    end_idx: typeof item.end_idx === 'number' ? item.end_idx : null,
    match_type: item.match_type || 'exact',
  }));

  const unclear = (raw.unclear_items || raw.unclear || []).map((item, idx) => ({
    id: item.id || `u-${idx}`,
    term: item.title || item.term || 'Ambiguous Requirement',
    category: formatCategoryLabel(item.category),
    raw_category: item.category || '',
    exact_quote: item.quote ?? item.exact_quote ?? '',
    start_idx: typeof item.start_idx === 'number' ? item.start_idx : null,
    end_idx: typeof item.end_idx === 'number' ? item.end_idx : null,
    risk: item.reason || item.risk || 'Needs client clarification before work starts.',
    status_label: item.status_label || 'Needs Clarification',
    demoted_from_confirmed: Boolean(item.demoted_from_confirmed),
  }));

  const missing = (raw.missing_items || raw.missing || []).map((item, idx) => ({
    id: item.id || `m-${idx}`,
    area: item.title || item.area || 'Missing Decision',
    category: item.category || '',
    impact: item.description || item.impact || 'Must be decided to prevent scope creep.',
    severity: item.severity || 'medium',
    status_label: item.status_label || 'To Be Confirmed',
  }));

  const draft_brief = buildDraftBriefFields(raw);

  const deliverables_checklist = (raw.deliverables_checklist || raw.deliverables || []).map(
    (d, idx) => {
      const status = d.status || (d.checked ? 'confirmed' : 'to_be_confirmed');
      return {
        id: d.id || `d-${idx}`,
        item: typeof d === 'string' ? d : d.title || d.item || d.label || 'Deliverable',
        category: formatCategoryLabel(d.category),
        status,
        source: d.source || 'rule_baseline',
        checked: d.checked !== undefined ? Boolean(d.checked) : status === 'confirmed',
      };
    }
  );

  const impact_graph =
    raw.impact_graph && Array.isArray(raw.impact_graph.nodes)
      ? raw.impact_graph
      : { nodes: [], edges: [] };

  const dependencies =
    impact_graph.edges?.length > 0
      ? buildDependenciesFromImpactGraph(impact_graph)
      : (raw.dependencies || []).map((dep) => ({
          blocker: dep.blocker || dep.source || dep.from,
          blocks: dep.blocks || dep.target || dep.to,
          type: dep.type || 'missing',
        }));

  const rawQuestions = raw.quick_questions || raw.client_questions || [];
  const client_questions = rawQuestions.map((q, idx) => ({
    id: q.id || `q-${idx}`,
    target_item_id: q.target_item_id || '',
    priority: q.priority || (q.blocks_count > 0 ? 'Blocker' : 'Clarification'),
    field: mapCategoryToBriefField(q.category || q.field),
    category: formatCategoryLabel(q.category || q.field),
    question: typeof q === 'string' ? q : q.question || q.text || '',
    options: Array.isArray(q.options) ? q.options : [],
    blocks_count: typeof q.blocks_count === 'number' ? q.blocks_count : 0,
    blocked_deliverables: Array.isArray(q.blocked_deliverables) ? q.blocked_deliverables : [],
  }));

  return {
    raw_text: raw.raw_text || '',
    project_type: raw.project_type || 'website',
    readiness_score: typeof raw.readiness_score === 'number' ? raw.readiness_score : 0,
    confirmed,
    unclear,
    missing,
    draft_brief,
    draft_brief_markdown: raw.draft_brief?.markdown || '',
    deliverables_checklist,
    impact_graph,
    dependencies,
    client_questions,
    copy_ready_chat_message: raw.copy_ready_chat_message || '',
    meta: raw.meta || null,
  };
}

async function parseErrorResponse(res) {
  const contentType = res.headers.get('content-type') || '';
  let detail = '';

  if (contentType.includes('application/json')) {
    try {
      const payload = await res.json();
      if (typeof payload?.detail === 'string') {
        detail = payload.detail;
      } else if (Array.isArray(payload?.detail)) {
        detail = payload.detail
          .map((err) => {
            const loc = Array.isArray(err.loc)
              ? err.loc.filter((seg) => seg !== 'body').join('.')
              : '';
            return loc ? `${loc}: ${err.msg}` : err.msg;
          })
          .filter(Boolean)
          .join('; ');
      }
    } catch {
      detail = '';
    }
  }

  if (res.status === 429) {
    return detail || 'Rate limit exceeded. Please wait a moment and try again.';
  }
  if (res.status >= 500) {
    return 'Server error while processing the request. Please try again.';
  }
  if (detail) {
    return detail;
  }
  return `Request failed with status ${res.status}.`;
}

async function parseJsonOrThrow(res) {
  const contentType = res.headers.get('content-type') || '';
  if (!contentType.includes('application/json')) {
    throw new Error(
      'API returned non-JSON content. Check that VITE_API_URL points to the FastAPI backend.'
    );
  }
  return res.json();
}

export async function analyzeProjectText(text, projectType = 'website', useMock = false) {
  const trimmed = (text || '').trim();
  if (trimmed.length < MIN_TEXT_CHARS) {
    throw new Error(`Please enter at least ${MIN_TEXT_CHARS} non-whitespace characters.`);
  }
  if (text.length > MAX_TEXT_CHARS) {
    throw new Error(`Input exceeds the ${MAX_TEXT_CHARS.toLocaleString()} character limit.`);
  }

  if (useMock) {
    await new Promise((r) => setTimeout(r, 800));
    return normalizeResponse({ ...MOCK_ANALYSIS, raw_text: text, project_type: projectType });
  }

  let res;
  try {
    res = await fetch(ANALYZE_TEXT_ENDPOINT, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        raw_text: text,
        project_type: projectType,
      }),
    });
  } catch {
    throw new Error(
      'Unable to reach the ReqWise API server. Verify the backend is running and VITE_API_URL is configured.'
    );
  }

  if (!res.ok) {
    throw new Error(await parseErrorResponse(res));
  }

  const data = await parseJsonOrThrow(res);
  return normalizeResponse(data);
}

export async function analyzeProjectFile(file, projectType = 'website', useMock = false) {
  if (!file) {
    throw new Error('Please choose a .pdf, .txt, or .eml file to upload.');
  }
  const lowerName = (file.name || '').toLowerCase();
  const hasAllowedExt = ALLOWED_FILE_EXTENSIONS.some((ext) => lowerName.endsWith(ext));
  if (!hasAllowedExt) {
    throw new Error('Unsupported file type. Allowed formats: .pdf, .txt, .eml.');
  }
  if (file.size > MAX_UPLOAD_BYTES) {
    throw new Error('File exceeds the 15 MB upload size limit.');
  }

  if (useMock) {
    await new Promise((r) => setTimeout(r, 800));
    const sampleText =
      `Uploaded File: ${file.name}\n\n` +
      MOCK_ANALYSIS.confirmed.map((c) => c.exact_quote).join('. ');
    return {
      extractedText: sampleText,
      analysis: normalizeResponse({
        ...MOCK_ANALYSIS,
        raw_text: sampleText,
        project_type: projectType,
      }),
    };
  }

  const formData = new FormData();
  formData.append('file', file);
  formData.append('project_type', projectType);

  let res;
  try {
    res = await fetch(ANALYZE_FILE_ENDPOINT, {
      method: 'POST',
      body: formData,
    });
  } catch {
    throw new Error(
      'Unable to reach the ReqWise API server. Verify the backend is running and VITE_API_URL is configured.'
    );
  }

  if (!res.ok) {
    throw new Error(await parseErrorResponse(res));
  }

  const data = await parseJsonOrThrow(res);
  const analysis = normalizeResponse(data);
  return {
    extractedText: data.raw_text || analysis.raw_text || `Analyzed file: ${file.name}`,
    analysis,
  };
}
