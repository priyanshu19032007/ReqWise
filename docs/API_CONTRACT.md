# ReqWise Backend API Contract

**Team CodeX — ReqWise**  
**API Version:** `0.1.0`  
**Default Local Base URL:** `http://localhost:8000`  
**CORS Allowed Origins (default):** `http://localhost:5173`, `http://localhost:3000`

---

## Stateless Privacy & Zero-Storage Guarantee

ReqWise stores zero server-side client history or documents (ephemeral request-scoped RAM only). Before calling configured third-party free APIs, emails/phones/URLs are masked in memory; however, third-party API providers maintain their own data retention policies, so avoid real NDAs or passwords in live demos.

- **Zero database:** No SQL, NoSQL, or vector store persists client messages, extracted deliverables, or generated briefs.
- **Zero disk writes for uploads:** Uploaded `.txt`, `.eml`, and `.pdf` payloads are processed strictly in memory via `io.BytesIO`. No temporary files are created on disk.
- **Zero raw-text logging:** Backend logs never record `raw_text`, extracted file contents, unmasked PII values, or API keys. Only non-sensitive execution metadata (layer, provider, role, timing, mode, counts) is logged and returned in `meta`.

---

## Character Offset Grounding Contract

- All `start_idx` and `end_idx` fields are 0-based half-open character offsets `[start_idx, end_idx)` into `AnalyzeResponse.raw_text` (`0 <= start_idx < end_idx`).
- **Confirmed items** (`confirmed_items`) are always grounded in `raw_text` with `match_type` (`"exact"`, `"case_insensitive"`, or `"normalized"`).
- **Anti-hallucination demotion:** If the LLM proposes a confirmed requirement whose quote cannot be grounded in `raw_text`, the verifier demotes it to `unclear_items` with `source: "verifier"` and `demoted_from_confirmed: true`.
- **Frontend JS/TS slicing note:** Offsets are computed on Python Unicode strings (code points). If client text contains supplementary-plane characters (such as 4-byte emoji), `Array.from(response.raw_text).slice(start_idx, end_idx).join("")` aligns 1:1 with Python code-point indices.

---

## Endpoints

### 1. `GET /health`

Check backend readiness, LLM configuration availability, and stateless mode status.

- **Status Codes:**
  - `200 OK`: Service is healthy and ready.

#### Example `200 OK` Response

```json
{
  "status": "ok",
  "service": "reqwise-backend",
  "version": "0.1.0",
  "llm_configured": true,
  "stateless_mode": true
}
```

---

### 2. `POST /api/analyze`

Analyze raw client text (emails, WhatsApp chats, Slack threads, meeting notes) and return verified scope items, gaps, brief, deliverables, React-Flow impact graph, and A/B quick questions.

- **Content-Type:** `application/json`
- **Request Body:** `AnalyzeTextRequest`
  - `raw_text` (`string`, required): `5` to `50,000` characters, at least `5` non-whitespace characters.
  - `project_type` (`"website" | "web_app" | "mobile_app" | "general"`, optional, default `"website"`).

- **Status Codes:**
  - `200 OK`: Analysis succeeded (`AnalyzeResponse`).
  - `422 Unprocessable Entity`: Invalid payload (`raw_text` missing, whitespace-only, `< 5` chars, `> 50,000` chars, or invalid `project_type`).

#### Example Request

```json
{
  "raw_text": "Hi! We need a 5-page marketing website with Stripe checkout and a contact form ASAP. Launch target is next month.",
  "project_type": "website"
}
```

#### Example `200 OK` Response

```json
{
  "raw_text": "Hi! We need a 5-page marketing website with Stripe checkout and a contact form ASAP. Launch target is next month.",
  "project_type": "website",
  "readiness_score": 58,
  "confirmed_items": [
    {
      "id": "conf_1",
      "title": "5-Page Marketing Website",
      "category": "scope",
      "summary": "Client requested a 5-page marketing site.",
      "quote": "5-page marketing website",
      "start_idx": 14,
      "end_idx": 38,
      "match_type": "exact"
    },
    {
      "id": "conf_2",
      "title": "Stripe Checkout Integration",
      "category": "integrations",
      "summary": "Payment processing via Stripe checkout.",
      "quote": "Stripe checkout",
      "start_idx": 44,
      "end_idx": 59,
      "match_type": "exact"
    }
  ],
  "unclear_items": [
    {
      "id": "unc_1",
      "title": "Urgent / Undefined Timeline",
      "category": "timeline",
      "reason": "'ASAP' and 'next month' do not specify an exact launch date or milestone schedule.",
      "quote": "ASAP",
      "start_idx": 79,
      "end_idx": 83,
      "source": "regex",
      "demoted_from_confirmed": false,
      "status_label": "Needs Clarification"
    }
  ],
  "missing_items": [
    {
      "id": "miss_1",
      "title": "Budget Range",
      "category": "budget",
      "description": "No budget ceiling or payment structure was mentioned.",
      "severity": "high",
      "status_label": "To Be Confirmed"
    }
  ],
  "regex_findings": [
    {
      "id": "rx_1",
      "rule_id": "vague_urgency",
      "kind": "ambiguity",
      "label": "Vague Timeline Qualifier",
      "matched_text": "ASAP",
      "start_idx": 79,
      "end_idx": 83
    }
  ],
  "draft_brief": {
    "title": "Website Project Scope Brief",
    "project_type": "website",
    "summary": "Scope covers a 5-page marketing website with Stripe checkout and a contact form; timeline and budget remain To Be Confirmed.",
    "sections": [
      {
        "heading": "Confirmed Scope",
        "confirmed": [
          "5-page marketing website",
          "Stripe checkout integration",
          "Contact form"
        ],
        "to_be_confirmed": []
      },
      {
        "heading": "Timeline & Commercials",
        "confirmed": [],
        "to_be_confirmed": [
          "Exact launch date (To Be Confirmed)",
          "Project budget range (To Be Confirmed)"
        ]
      }
    ],
    "markdown": "# Website Project Scope Brief\n\n## Confirmed Scope\n- 5-page marketing website\n- Stripe checkout integration\n- Contact form\n\n## Timeline & Commercials\n- Exact launch date (To Be Confirmed)\n- Project budget range (To Be Confirmed)"
  },
  "deliverables_checklist": [
    {
      "id": "deliv_1",
      "title": "5-Page Responsive Marketing Site",
      "category": "frontend",
      "status": "confirmed",
      "source": "client_text",
      "related_item_ids": ["conf_1"]
    },
    {
      "id": "deliv_2",
      "title": "Stripe Checkout Flow",
      "category": "integration",
      "status": "needs_clarification",
      "source": "client_text",
      "related_item_ids": ["conf_2", "miss_1"]
    }
  ],
  "impact_graph": {
    "nodes": [
      {
        "id": "unc_1",
        "type": "default",
        "position": { "x": 0, "y": 0 },
        "data": {
          "label": "Urgent / Undefined Timeline",
          "kind": "unclear",
          "status": "Needs Clarification",
          "category": "timeline",
          "detail": "ASAP / next month lacks a hard target date.",
          "blocks_count": 1
        }
      },
      {
        "id": "deliv_1",
        "type": "default",
        "position": { "x": 320, "y": 0 },
        "data": {
          "label": "5-Page Responsive Marketing Site",
          "kind": "deliverable",
          "status": "confirmed",
          "category": "frontend",
          "detail": "Launch scheduling depends on target date.",
          "blocks_count": 0
        }
      }
    ],
    "edges": [
      {
        "id": "edge_unc_1_deliv_1",
        "source": "unc_1",
        "target": "deliv_1",
        "label": "blocks",
        "type": "smoothstep",
        "animated": true
      }
    ]
  },
  "quick_questions": [
    {
      "id": "qq_1",
      "target_item_id": "unc_1",
      "question": "Which launch cadence fits your target next month?",
      "category": "timeline",
      "options": [
        {
          "key": "A",
          "label": "Fixed launch date within 4 weeks",
          "description": "Locks sprint milestones immediately."
        },
        {
          "key": "B",
          "label": "Flexible soft launch window",
          "description": "Allows phased rollout after Stripe review."
        }
      ],
      "blocks_count": 2,
      "blocked_deliverables": ["deliv_1", "deliv_2"]
    }
  ],
  "copy_ready_chat_message": "Thanks for sharing the project details! I have noted the 5-page marketing website, Stripe checkout, and contact form. Before I send a fixed estimate, could you confirm: (1) your exact target launch date, and (2) your target budget range?",
  "meta": {
    "analysis_mode": "llm_plus_rules",
    "model": "gemini-2.5-flash",
    "verifier_demoted_count": 0,
    "processing_time_ms": 420.5,
    "char_count": 113,
    "source_type": "text",
    "stateless_privacy": true,
    "warnings": []
  }
}
```

#### Example `422 Unprocessable Entity` Response

```json
{
  "detail": [
    {
      "type": "string_too_short",
      "loc": ["body", "raw_text"],
      "msg": "String should have at least 5 characters",
      "input": "hi"
    }
  ]
}
```

---

### 3. `POST /api/analyze/file`

Upload a `.txt`, `.eml`, or `.pdf` file in memory, extract and normalize its text (minimum `5` chars, capped at `50,000` chars), and run the same requirement verification pipeline as `POST /api/analyze`.

- **Content-Type:** `multipart/form-data`
- **Form Fields:**
  - `file` (`binary`, required): Allowed extensions `.txt`, `.eml`, `.pdf`. Maximum size `15,728,640` bytes (`15 MiB`).
  - `project_type` (`"website" | "web_app" | "mobile_app" | "general"`, optional, default `"website"`).

- **Status Codes:**
  - `200 OK`: File parsed in memory and analyzed (`AnalyzeResponse` with `meta.source_type: "file"`).
  - `400 Bad Request`:
    - Unsupported extension (anything other than `.txt`, `.eml`, `.pdf`)
    - Empty or unreadable extracted content (`< 5` normalized characters, password-locked PDF, or corrupt PDF)
  - `413 Payload Too Large`: File exceeds `MAX_UPLOAD_BYTES` (`5,242,880` bytes).
  - `422 Unprocessable Entity`: Missing `file` field or invalid `project_type` form value.

#### Example `400 Bad Request` Response (Unsupported File Type)

```json
{
  "detail": "Unsupported file type '.exe'. Allowed types: .eml, .pdf, .txt."
}
```

#### Example `400 Bad Request` Response (Empty / Unreadable Content)

```json
{
  "detail": "Extracted text is shorter than the minimum 5 characters."
}
```

#### Example `413 Payload Too Large` Response

```json
{
  "detail": "Uploaded file size (16777216 bytes) exceeds the 15728640-byte limit."
}
```

#### Example `422 Unprocessable Entity` Response

```json
{
  "detail": [
    {
      "type": "missing",
      "loc": ["body", "file"],
      "msg": "Field required",
      "input": null
    }
  ]
}
```

---

## TypeScript Interfaces (`frontend` Reference)

```ts
export type ProjectType = "website" | "web_app" | "mobile_app" | "general";

export type MatchType = "exact" | "case_insensitive" | "normalized";

export type UnclearSource = "llm" | "verifier" | "regex" | "rule";

export type SeverityLevel = "high" | "medium" | "low";

export type DeliverableStatus =
  | "confirmed"
  | "needs_clarification"
  | "to_be_confirmed";

export type DeliverableSource =
  | "client_text"
  | "rule_baseline"
  | "llm_inferred";

export type RegexFindingKind =
  | "fact"
  | "ambiguity"
  | "contact"
  | "constraint"
  | "integration";

export type GraphNodeKind =
  | "confirmed"
  | "unclear"
  | "missing"
  | "deliverable"
  | "question";

export type AnalysisMode = "llm_plus_rules" | "rules_fallback";

export interface AnalyzeTextRequest {
  raw_text: string;
  project_type?: ProjectType;
}

export interface ConfirmedItem {
  id: string;
  title: string;
  category: string;
  summary: string;
  quote: string;
  start_idx: number;
  end_idx: number;
  match_type: MatchType;
}

export interface UnclearItem {
  id: string;
  title: string;
  category: string;
  reason: string;
  quote: string | null;
  start_idx: number | null;
  end_idx: number | null;
  source: UnclearSource;
  demoted_from_confirmed: boolean;
  status_label: string;
}

export interface MissingItem {
  id: string;
  title: string;
  category: string;
  description: string;
  severity: SeverityLevel;
  status_label: "To Be Confirmed";
}

export interface RegexFinding {
  id: string;
  rule_id: string;
  kind: RegexFindingKind;
  label: string;
  matched_text: string;
  start_idx: number;
  end_idx: number;
}

export interface BriefSection {
  heading: string;
  confirmed: string[];
  to_be_confirmed: string[];
}

export interface DraftBrief {
  title: string;
  project_type: ProjectType;
  summary: string;
  sections: BriefSection[];
  markdown: string;
}

export interface DeliverableItem {
  id: string;
  title: string;
  category: string;
  status: DeliverableStatus;
  source: DeliverableSource;
  related_item_ids: string[];
}

export interface ImpactGraphPosition {
  x: number;
  y: number;
}

export interface ImpactGraphNodeData {
  label: string;
  kind: GraphNodeKind;
  status: string;
  category: string;
  detail: string;
  blocks_count: number;
}

export interface ImpactGraphNode {
  id: string;
  type: string;
  position: ImpactGraphPosition;
  data: ImpactGraphNodeData;
}

export interface ImpactGraphEdge {
  id: string;
  source: string;
  target: string;
  label: string | null;
  type: string;
  animated: boolean;
}

export interface ImpactGraph {
  nodes: ImpactGraphNode[];
  edges: ImpactGraphEdge[];
}

export interface QuestionOption {
  key: "A" | "B";
  label: string;
  description: string;
}

export interface QuickQuestion {
  id: string;
  target_item_id: string;
  question: string;
  category: string;
  options: [QuestionOption, QuestionOption];
  blocks_count: number;
  blocked_deliverables: string[];
}

export interface AnalysisMeta {
  analysis_mode: AnalysisMode;
  model: string | null;
  verifier_demoted_count: number;
  processing_time_ms: number;
  char_count: number;
  source_type: "text" | "file";
  stateless_privacy: boolean;
  stateless_verified?: boolean;
  processed_at_utc?: string;
  fallback_mode?: boolean;
  llm_retries_used?: number;
  pipeline_steps_executed?: string[];
  layer_mode?: string;
  layers_executed?: string[];
  layers_skipped?: string[];
  layer_trace?: Array<Record<string, string | number>>;
  change_log?: Array<Record<string, string | number>>;
  pii_masked_count?: number;
  warnings: string[];
}

export interface AnalyzeResponse {
  raw_text: string;
  project_type: ProjectType;
  readiness_score: number;
  confirmed_items: ConfirmedItem[];
  unclear_items: UnclearItem[];
  missing_items: MissingItem[];
  regex_findings: RegexFinding[];
  draft_brief: DraftBrief;
  deliverables_checklist: DeliverableItem[];
  impact_graph: ImpactGraph;
  quick_questions: QuickQuestion[];
  copy_ready_chat_message: string;
  meta: AnalysisMeta;
}

export interface HealthResponse {
  status: "ok";
  service: string;
  version: string;
  llm_configured: boolean;
  stateless_mode: boolean;
  stateless?: boolean;
  database?: "none";
}

export interface ApiErrorDetail {
  detail: string | Array<{
    type: string;
    loc: Array<string | number>;
    msg: string;
    input: unknown;
  }>;
}
```
