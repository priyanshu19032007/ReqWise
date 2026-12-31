from __future__ import annotations

import difflib
import re
from dataclasses import dataclass

from app.rules.vague_lexicon import RELATIVE_URGENCY_TERMS
from app.schemas import (
    BriefSection,
    ConfirmedItem,
    DeliverableItem,
    DraftBrief,
    ImpactGraph,
    ImpactGraphEdge,
    ImpactGraphNode,
    ImpactGraphNodeData,
    ImpactGraphPosition,
    LLMDeliverableCandidate,
    MissingItem,
    ProjectType,
    QuestionOption,
    QuickQuestion,
    RegexFinding,
    SeverityLevel,
    UnclearItem,
)
from app.security import sanitize_output_text

MANDATORY_CATEGORIES: tuple[str, ...] = (
    "pages_scope",
    "core_features",
    "content_owner",
    "timeline_deadline",
    "definition_of_done",
)

_CATEGORY_ALIASES: dict[str, str] = {
    "pages_scope": "pages_scope",
    "pages": "pages_scope",
    "page": "pages_scope",
    "scope": "pages_scope",
    "screens": "pages_scope",
    "screen": "pages_scope",
    "design": "pages_scope",
    "layout": "pages_scope",
    "ui": "pages_scope",
    "ux": "pages_scope",
    "core_features": "core_features",
    "features": "core_features",
    "feature": "core_features",
    "functionality": "core_features",
    "integrations": "core_features",
    "integration": "core_features",
    "auth": "core_features",
    "payments": "core_features",
    "payment": "core_features",
    "backend": "core_features",
    "api": "core_features",
    "content_owner": "content_owner",
    "content": "content_owner",
    "copy": "content_owner",
    "assets": "content_owner",
    "media": "content_owner",
    "branding": "content_owner",
    "stakeholder": "content_owner",
    "contact": "content_owner",
    "timeline_deadline": "timeline_deadline",
    "timeline": "timeline_deadline",
    "deadline": "timeline_deadline",
    "schedule": "timeline_deadline",
    "launch": "timeline_deadline",
    "delivery": "timeline_deadline",
    "milestone": "timeline_deadline",
    "milestones": "timeline_deadline",
    "definition_of_done": "definition_of_done",
    "dod": "definition_of_done",
    "acceptance": "definition_of_done",
    "testing": "definition_of_done",
    "qa": "definition_of_done",
    "hosting": "definition_of_done",
    "domain": "definition_of_done",
    "domains": "definition_of_done",
    "deployment": "definition_of_done",
    "deploy": "definition_of_done",
    "ssl": "definition_of_done",
    "tls": "definition_of_done",
    "dns": "definition_of_done",
    "ci_cd": "definition_of_done",
    "cicd": "definition_of_done",
    "ci/cd": "definition_of_done",
    "devops": "definition_of_done",
    "handoff": "definition_of_done",
    "handover": "definition_of_done",
    "performance": "definition_of_done",
    "criteria": "definition_of_done",
    "budget": "budget",
    "pricing": "budget",
    "cost": "budget",
    "reservations": "core_features",
    "reservation": "core_features",
    "booking": "core_features",
    "checkout": "core_features",
    "upi": "core_features",
    "stripe": "core_features",
}

_CAT_TOKEN_RE = re.compile(r"[a-z0-9]+")
_CATEGORY_KEYWORD_PRIORITY: tuple[tuple[str, frozenset[str]], ...] = (
    ("budget", frozenset({"budget", "pricing", "cost", "fee", "commercials"})),
    (
        "timeline_deadline",
        frozenset({"timeline", "deadline", "schedule", "launch", "delivery", "milestone", "milestones", "duration", "timeframe"}),
    ),
    (
        "definition_of_done",
        frozenset(
            {
                "done",
                "dod",
                "acceptance",
                "testing",
                "qa",
                "deploy",
                "deployment",
                "hosting",
                "host",
                "domain",
                "domains",
                "ssl",
                "tls",
                "dns",
                "cicd",
                "ci",
                "cd",
                "pipeline",
                "devops",
                "server",
                "vercel",
                "netlify",
                "cloudflare",
                "handoff",
                "handover",
                "security",
                "seo",
                "performance",
                "sla",
                "policy",
                "rules",
            }
        ),
    ),
    (
        "core_features",
        frozenset({"feature", "features", "functionality", "integration", "integrations", "payment", "payments", "upi", "stripe", "checkout", "auth", "authentication", "login", "booking", "reservation", "reservations", "workflow", "workflows", "api", "backend", "database", "admin", "notification"}),
    ),
    (
        "content_owner",
        frozenset({"content", "copy", "copywriting", "asset", "assets", "media", "brand", "branding", "stakeholder", "contact", "owner", "ownership"}),
    ),
    (
        "pages_scope",
        frozenset({"page", "pages", "screen", "screens", "scope", "layout", "design", "ui", "ux", "menu", "sitemap", "website", "portal", "app"}),
    ),
)

_SEVERITY_RANK: dict[SeverityLevel, int] = {"high": 0, "medium": 1, "low": 2}
_PROJECT_LABELS: dict[ProjectType, str] = {
    "website": "Website",
    "web_app": "Web App",
    "mobile_app": "Mobile App",
    "general": "Software Project",
}


@dataclass(frozen=True, slots=True)
class _GapSpec:
    """Baseline specification for a mandatory requirement category."""

    category: str
    title: str
    section_heading: str
    severity: SeverityLevel
    description_by_project: dict[ProjectType, str]
    deliverables: tuple[tuple[str, str, str], ...]  # (key, title, deliverable_category)
    question: str
    option_a: tuple[str, str]
    option_b: tuple[str, str]


_BASELINE_SPECS: dict[str, _GapSpec] = {
    "pages_scope": _GapSpec(
        category="pages_scope",
        title="Pages / Screen Scope",
        section_heading="Pages & Screen Scope",
        severity="high",
        description_by_project={
            "website": "Exact list of pages (e.g., Home, About, Services, Contact) is not confirmed.",
            "web_app": "Exact views/screens and user-facing layouts are not confirmed.",
            "mobile_app": "Exact mobile screens, navigation tabs, and OS targets are not confirmed.",
            "general": "Exact deliverable screens, modules, or scope boundaries are not confirmed.",
        },
        deliverables=(
            ("deliv_ia", "Information Architecture & Sitemap", "design"),
            ("deliv_ui", "Core Page / Screen UI Implementation", "frontend"),
        ),
        question="How many pages or core screens should we lock in for V1?",
        option_a=("Up to 5 core pages/screens", "Fixed compact scope for fast launch."),
        option_b=("6+ screens with custom sections", "Expanded multi-view architecture."),
    ),
    "core_features": _GapSpec(
        category="core_features",
        title="Core Features & Workflows",
        section_heading="Core Features & Integrations",
        severity="high",
        description_by_project={
            "website": "Interactive features (forms, CMS, booking, payments) are not specified.",
            "web_app": "Authentication, data workflows, roles, and API integrations are not specified.",
            "mobile_app": "Core app workflows, auth, push notifications, and backend APIs are not specified.",
            "general": "Required interactive workflows and third-party integrations are not specified.",
        },
        deliverables=(
            ("deliv_features", "Core Interactive Features & Integrations", "backend"),
            ("deliv_flows", "Primary User Workflow Implementation", "frontend"),
        ),
        question="Which interactive capability is mandatory for V1?",
        option_a=("Lead capture / contact form only", "Lightweight static or form workflow."),
        option_b=("Auth, database, or payment checkout", "Full dynamic backend integration."),
    ),
    "content_owner": _GapSpec(
        category="content_owner",
        title="Content & Brand Asset Owner",
        section_heading="Content & Asset Ownership",
        severity="medium",
        description_by_project={
            "website": "Who supplies final copy, logo, and imagery—and when—is not confirmed.",
            "web_app": "Who provides UI copy, brand assets, and sample seed data is not confirmed.",
            "mobile_app": "Who supplies store assets, branding, and copy is not confirmed.",
            "general": "Content, copywriting, and brand asset ownership is not confirmed.",
        },
        deliverables=(
            ("deliv_content", "Copy, Brand Assets & Content Integration", "content"),
        ),
        question="Who will provide the final copy, logo, and images?",
        option_a=("Client provides all final assets", "Ready before UI build starts."),
        option_b=("Agency drafts placeholder/AI copy", "Added as separate copywriting deliverable."),
    ),
    "timeline_deadline": _GapSpec(
        category="timeline_deadline",
        title="Timeline & Launch Deadline",
        section_heading="Timeline & Target Deadline",
        severity="high",
        description_by_project={
            "website": "Target launch date and milestone review dates are missing or subjective.",
            "web_app": "Sprint cadence, beta date, and production launch date are missing.",
            "mobile_app": "TestFlight/Play beta and store submission dates are missing.",
            "general": "Target completion date and milestone schedule are missing.",
        },
        deliverables=(
            ("deliv_milestones", "Delivery Schedule & Milestone Plan", "planning"),
        ),
        question="What launch timeline works best for V1?",
        option_a=("Fixed target date within 2–4 weeks", "Locks scope strictly to V1 essentials."),
        option_b=("Phased rollout over 4–8 weeks", "Allows iterative milestone reviews."),
    ),
    "definition_of_done": _GapSpec(
        category="definition_of_done",
        title="Definition of Done & Deployment",
        section_heading="Definition of Done & Handoff",
        severity="medium",
        description_by_project={
            "website": "Hosting ownership, responsive breakpoints, SEO basics, and acceptance criteria are not confirmed.",
            "web_app": "Deployment target, test coverage, browser support, and acceptance criteria are not confirmed.",
            "mobile_app": "App store account ownership, QA devices, and release criteria are not confirmed.",
            "general": "Acceptance criteria, hosting environment, and handoff requirements are not confirmed.",
        },
        deliverables=(
            ("deliv_qa_deploy", "QA Sign-Off & Production Deployment", "qa"),
        ),
        question="Where should the finished build be deployed and verified?",
        option_a=("Client-owned hosting / store account", "Team deploys directly with handoff."),
        option_b=("Managed staging preview first", "Sign-off on staging before live cutover."),
    ),
}

_FALLBACK_KICKOFF_QUESTIONS: tuple[QuickQuestion, ...] = (
    QuickQuestion(
        id="qq_kickoff_review",
        target_item_id="kickoff_review",
        question="How would you prefer to review work-in-progress milestones?",
        category="definition_of_done",
        options=[
            QuestionOption(
                key="A",
                label="Async staging link + Loom walkthrough",
                description="Fastest async feedback with zero meeting overhead.",
            ),
            QuestionOption(
                key="B",
                label="Weekly 15-minute live check-in",
                description="Scheduled milestone walkthrough call.",
            ),
        ],
        blocks_count=0,
        blocked_deliverables=[],
    ),
    QuickQuestion(
        id="qq_kickoff_changes",
        target_item_id="kickoff_changes",
        question="How should post-kickoff scope additions be handled?",
        category="pages_scope",
        options=[
            QuestionOption(
                key="A",
                label="Log into Phase 2 backlog",
                description="Keeps V1 launch date and budget locked.",
            ),
            QuestionOption(
                key="B",
                label="Estimate as a V1 change request",
                description="Adjusts timeline and quote before building.",
            ),
        ],
        blocks_count=0,
        blocked_deliverables=[],
    ),
)


_DEPLOYMENT_INFRA_RE = re.compile(
    r"(?i)\b(?:hosting|domain|domains|deployment|deploy|ssl|tls|dns|ci/cd|cicd|handoff|handover)\b"
)
_OWNER_INTENT_RE = re.compile(
    r"(?i)\b(?:who|owner|ownership|responsible|assign)\b"
)
_PROVIDE_INTENT_RE = re.compile(
    r"(?i)\b(?:provide|supply)\b"
)
_TIMING_INTENT_RE = re.compile(
    r"(?i)(?:^\s*(?:when|by\s+when|what\s+date|how\s+soon)\b"
    r"|\b(?:when\s+(?:will|can|should|do)\s+(?:you|we|client|the\s+client|they)|"
    r"deadline|target\s+date|launch\s+date|delivery\s+date|ready\s+by)\b)"
)


def _clean_inline_ws(text: str) -> str:
    """Collapse embedded newlines and repeated whitespace into a single space."""
    return " ".join(text.split())


def normalize_category(category: str) -> str:
    """Map an arbitrary LLM or regex category string onto a canonical baseline category."""
    cleaned = category.strip().lower().replace("-", "_").replace(" ", "_")
    exact = _CATEGORY_ALIASES.get(cleaned)
    if exact is not None:
        return exact

    tokens = set(_CAT_TOKEN_RE.findall(category.lower()))
    for canonical, keywords in _CATEGORY_KEYWORD_PRIORITY:
        if tokens & keywords:
            return canonical
    return cleaned


def canonicalize_unclear_category(category: str, *text_hints: str | None) -> str:
    """Normalize unclear item category and re-route misclassified hosting/deployment items."""
    norm = normalize_category(category)
    combined = " ".join(hint for hint in text_hints if hint)
    if combined and _DEPLOYMENT_INFRA_RE.search(combined):
        return "definition_of_done"
    return norm


def build_missing_items(
    confirmed_items: list[ConfirmedItem],
    project_type: ProjectType = "website",
    unclear_items: list[UnclearItem] | None = None,
) -> list[MissingItem]:
    """Return MissingItem ('To Be Confirmed') for mandatory categories lacking verified or specific gap coverage."""
    covered_categories = {normalize_category(item.category) for item in confirmed_items}
    if unclear_items:
        for item in unclear_items:
            if item.source != "vague_lexicon" and not item.title.startswith("Ambiguous Term:"):
                covered_categories.add(normalize_category(item.category))
    missing: list[MissingItem] = []
    for category in MANDATORY_CATEGORIES:
        if category in covered_categories:
            continue
        spec = _BASELINE_SPECS[category]
        description = spec.description_by_project.get(
            project_type, spec.description_by_project["general"]
        )
        missing.append(
            MissingItem(
                id=f"miss_{category}",
                title=spec.title,
                category=category,
                description=description,
                severity=spec.severity,
                status_label="To Be Confirmed",
            )
        )
    return missing


def build_draft_brief(
    project_type: ProjectType,
    confirmed_items: list[ConfirmedItem],
    unclear_items: list[UnclearItem],
    missing_items: list[MissingItem],
    regex_findings: list[RegexFinding],
) -> DraftBrief:
    """Build a strictly grounded DraftBrief where unresolved fields explicitly read 'To Be Confirmed'."""
    project_label = _PROJECT_LABELS[project_type]
    title = f"{project_label} Project Scope Brief"

    confirmed_by_cat: dict[str, list[ConfirmedItem]] = {cat: [] for cat in MANDATORY_CATEGORIES}
    extra_confirmed: list[ConfirmedItem] = []
    for item in confirmed_items:
        cat = normalize_category(item.category)
        if cat in confirmed_by_cat:
            confirmed_by_cat[cat].append(item)
        else:
            extra_confirmed.append(item)

    unclear_by_cat: dict[str, list[UnclearItem]] = {cat: [] for cat in MANDATORY_CATEGORIES}
    for item in unclear_items:
        cat = normalize_category(item.category)
        if cat in unclear_by_cat:
            unclear_by_cat[cat].append(item)

    missing_by_cat = {normalize_category(item.category): item for item in missing_items}

    sections: list[BriefSection] = []
    for category in MANDATORY_CATEGORIES:
        spec = _BASELINE_SPECS[category]
        confirmed_points = [
            f'{_clean_inline_ws(item.title)}: {_clean_inline_ws(item.summary)} '
            f'(Evidence: "{_clean_inline_ws(item.quote)}")'
            for item in confirmed_by_cat[category]
        ]
        tbc_points: list[str] = []

        if not confirmed_points:
            gap = missing_by_cat.get(category)
            if gap is not None:
                tbc_points.append(f"To Be Confirmed — {_clean_inline_ws(gap.description)}")
            elif not unclear_by_cat[category]:
                tbc_points.append("To Be Confirmed")

        for u_item in unclear_by_cat[category]:
            if u_item.quote:
                tbc_points.append(
                    f'To Be Confirmed — "{_clean_inline_ws(u_item.quote)}" ({_clean_inline_ws(u_item.reason)})'
                )
            else:
                tbc_points.append(f"To Be Confirmed — {_clean_inline_ws(u_item.reason)}")

        sanitized_confirmed = [sanitize_output_text(point) for point in confirmed_points]
        sanitized_tbc = [sanitize_output_text(point) for point in tbc_points]
        sections.append(
            BriefSection(
                heading=spec.section_heading,
                confirmed=sanitized_confirmed,
                to_be_confirmed=sanitized_tbc,
            )
        )

    if extra_confirmed or regex_findings:
        existing_section_lines = [
            line.lower()
            for section in sections
            for line in (*section.confirmed, *section.to_be_confirmed)
        ]
        confirmed_quotes_lower = {item.quote.lower() for item in confirmed_items}

        ref_confirmed: list[str] = []
        seen_ref_quotes: set[str] = set()
        for item in extra_confirmed:
            line = (
                f'{_clean_inline_ws(item.title)}: {_clean_inline_ws(item.summary)} '
                f'(Evidence: "{_clean_inline_ws(item.quote)}")'
            )
            ref_confirmed.append(line)
            seen_ref_quotes.add(item.quote.lower())

        for finding in regex_findings:
            if finding.kind not in {"contact", "constraint"}:
                continue
            matched_lower = finding.matched_text.lower()
            if matched_lower in seen_ref_quotes or matched_lower in confirmed_quotes_lower:
                # If confirmed_items in a mandatory section already cite this quote, suppress duplicate.
                if any(matched_lower in line for line in existing_section_lines) or any(
                    matched_lower in line for line in ref_confirmed
                ):
                    continue
            if any(matched_lower in line for line in existing_section_lines) or any(
                matched_lower in line for line in ref_confirmed
            ):
                continue
            ref_confirmed.append(
                f'{_clean_inline_ws(finding.label)}: "{_clean_inline_ws(finding.matched_text)}"'
            )
            seen_ref_quotes.add(matched_lower)

        if ref_confirmed:
            sections.append(
                BriefSection(
                    heading="Additional Verified Constraints & Contacts",
                    confirmed=[sanitize_output_text(point) for point in ref_confirmed],
                    to_be_confirmed=[],
                )
            )

    if confirmed_items:
        summary = (
            f"Verified {len(confirmed_items)} requirement(s) for this {project_label.lower()}; "
            f"{len(missing_items)} mandatory area(s) and {len(unclear_items)} ambiguous point(s) "
            f"remain To Be Confirmed."
        )
    else:
        summary = (
            f"No concrete scope requirements verified yet for this {project_label.lower()}. "
            f"All {len(missing_items)} mandatory scope areas remain To Be Confirmed."
        )

    md_lines = [f"# {title}", "", summary, ""]
    for section in sections:
        md_lines.append(f"## {section.heading}")
        if section.confirmed:
            for point in section.confirmed:
                md_lines.append(f"- [Confirmed] {point}")
        if section.to_be_confirmed:
            for point in section.to_be_confirmed:
                if point == "To Be Confirmed":
                    md_lines.append("- [To Be Confirmed]")
                elif point.startswith("To Be Confirmed — "):
                    body = point[len("To Be Confirmed — ") :]
                    md_lines.append(f"- [To Be Confirmed] {body}")
                elif point.startswith("To Be Confirmed"):
                    body = point[len("To Be Confirmed") :].lstrip(" :-—")
                    md_lines.append(f"- [To Be Confirmed] {body}" if body else "- [To Be Confirmed]")
                else:
                    md_lines.append(f"- [To Be Confirmed] {point}")
        md_lines.append("")

    return DraftBrief(
        title=title,
        project_type=project_type,
        summary=sanitize_output_text(summary),
        sections=sections,
        markdown=sanitize_output_text("\n".join(md_lines).strip()),
    )


_TOKEN_RE = re.compile(r"[a-z0-9]+")
_DELIVERABLE_BOILERPLATE: frozenset[str] = frozenset(
    {
        "system",
        "feature",
        "features",
        "module",
        "functionality",
        "capability",
        "support",
        "integration",
        "integrations",
        "service",
        "option",
        "options",
        "tool",
        "flow",
        "display",
        "section",
    }
)
_CONSTRAINT_TITLE_PREFIXES: tuple[str, ...] = (
    "explicit budget",
    "explicit date",
    "contact email",
    "client email",
    "client phone",
    "reference / target url",
    "reference url",
    "project type",
    "application type",
    "app type",
    "website type",
    "platform type",
)
_REDUNDANT_PROJECT_TYPE_TITLES: frozenset[str] = frozenset(
    {
        "project type",
        "type of project",
        "application type",
        "app type",
        "website type",
        "platform type",
        "project category",
        "website project type",
        "web app project type",
        "mobile app project type",
    }
)
_CONSTRAINT_WORD_RE = re.compile(r"(?i)\b(?:budget|constraint|deadline|timeline|pricing)\b")
_SOFTWARE_FEATURE_HINT_RE = re.compile(r"(?i)\b(?:tracker|calculator|dashboard|planner|widget)\b")


def _is_redundant_project_type_item(item: ConfirmedItem, project_type: ProjectType) -> bool:
    """Return True when a confirmed item merely echoes the request's project_type field."""
    norm_title = _clean_inline_ws(item.title).lower().rstrip(":")
    if norm_title in _REDUNDANT_PROJECT_TYPE_TITLES or norm_title.startswith("project type"):
        return True
    label = _PROJECT_LABELS[project_type].lower()
    norm_quote = _clean_inline_ws(item.quote).lower()
    bare_labels = {label, project_type.replace("_", " "), f"{label} project"}
    return norm_title in bare_labels and norm_quote in bare_labels


def _is_non_deliverable_constraint(title: str, category: str) -> bool:
    """Return True for commercial, timeline, or contact metadata rather than build deliverables."""
    norm_cat = normalize_category(category)
    if norm_cat in {"budget", "timeline_deadline"}:
        return True
    lowered = title.strip().lower()
    if any(lowered.startswith(prefix) for prefix in _CONSTRAINT_TITLE_PREFIXES):
        return True
    if _CONSTRAINT_WORD_RE.search(lowered) and not _SOFTWARE_FEATURE_HINT_RE.search(lowered):
        return True
    return False


def _deliverable_core_tokens(title: str) -> tuple[str, ...]:
    """Extract normalized meaningful tokens from a deliverable title."""
    tokens: list[str] = []
    for raw_tok in _TOKEN_RE.findall(title.lower()):
        if raw_tok in _DELIVERABLE_BOILERPLATE:
            continue
        if len(raw_tok) > 3 and raw_tok.endswith("s") and not raw_tok.endswith("ss"):
            raw_tok = raw_tok[:-1]
        tokens.append(raw_tok)
    return tuple(dict.fromkeys(tokens))


def _deliverables_are_duplicate(title_a: str, title_b: str) -> bool:
    """Detect duplicate deliverables by normalized meaning, core token overlap, or fuzzy match."""
    norm_a = " ".join(title_a.strip().lower().split())
    norm_b = " ".join(title_b.strip().lower().split())
    if norm_a == norm_b:
        return True

    core_a = _deliverable_core_tokens(title_a)
    core_b = _deliverable_core_tokens(title_b)
    if core_a and core_b:
        set_a, set_b = set(core_a), set(core_b)
        if set_a == set_b:
            return True
        shared = set_a & set_b
        if len(shared) >= 2 and (set_a <= set_b or set_b <= set_a):
            return True
        if len(shared) == 1 and len(set_a) == 1 and len(set_b) == 1:
            return True
        union = set_a | set_b
        if union and (len(shared) / len(union)) >= 0.75:
            return True

    if difflib.SequenceMatcher(None, norm_a, norm_b).ratio() >= 0.86:
        return True
    return False


def _find_duplicate_deliverable(
    existing: list[DeliverableItem],
    title: str,
    primary_conf_id: str | None = None,
) -> DeliverableItem | None:
    """Return an already-added deliverable if it shares primary confirmed ID or semantic meaning."""
    for item in existing:
        if primary_conf_id and primary_conf_id in item.related_item_ids and item.source == "client_text":
            return item
        if _deliverables_are_duplicate(item.title, title):
            return item
    return None


def build_deliverables_checklist(
    project_type: ProjectType,
    confirmed_items: list[ConfirmedItem],
    unclear_items: list[UnclearItem],
    missing_items: list[MissingItem],
    detected_deliverables: list[LLMDeliverableCandidate] | None = None,
) -> list[DeliverableItem]:
    """Build concrete deliverables checklist deduplicated by meaning/item ID without constraints."""
    deliverables: list[DeliverableItem] = []

    unclear_by_cat: dict[str, list[str]] = {}
    for item in unclear_items:
        unclear_by_cat.setdefault(normalize_category(item.category), []).append(item.id)

    missing_by_cat = {normalize_category(item.category): item.id for item in missing_items}
    confirmed_by_cat: dict[str, list[ConfirmedItem]] = {}
    for item in confirmed_items:
        confirmed_by_cat.setdefault(normalize_category(item.category), []).append(item)

    # 1. Verified client-stated deliverables from Pass 1 (grounded in non-constraint confirmed items).
    eligible_confirmed = [
        item for item in confirmed_items if not _is_non_deliverable_constraint(item.title, item.category)
    ]
    confirmed_quotes_lower = [item.quote.lower() for item in eligible_confirmed]

    for idx, candidate in enumerate(detected_deliverables or (), start=1):
        clean_title = candidate.title.strip()
        if not clean_title or _is_non_deliverable_constraint(clean_title, candidate.category):
            continue
        evidence = (candidate.evidence_quote or "").strip().lower()
        if not evidence or not any(evidence in cq or cq in evidence for cq in confirmed_quotes_lower):
            continue
        cat = normalize_category(candidate.category)
        matched_conf_ids = [
            item.id
            for item in eligible_confirmed
            if evidence in item.quote.lower() or item.quote.lower() in evidence
        ]
        related_ids = list(matched_conf_ids)
        related_ids.extend(unclear_by_cat.get(cat, []))
        primary_conf = matched_conf_ids[0] if len(matched_conf_ids) == 1 else None
        dup = _find_duplicate_deliverable(deliverables, clean_title, primary_conf_id=primary_conf)
        if dup is not None:
            dup.related_item_ids = list(dict.fromkeys([*dup.related_item_ids, *related_ids]))
            continue
        status = "to_be_confirmed" if unclear_by_cat.get(cat) else "confirmed"
        deliverables.append(
            DeliverableItem(
                id=f"deliv_llm_{idx}",
                title=clean_title,
                category=cat,
                status=status,
                source="client_text",
                related_item_ids=list(dict.fromkeys(related_ids)),
            )
        )

    # 2. Grounded deliverables derived from verified non-constraint confirmed items.
    for idx, item in enumerate(eligible_confirmed, start=1):
        cat = normalize_category(item.category)
        clean_title = item.title.strip()
        if not clean_title:
            continue
        related_ids = [item.id, *unclear_by_cat.get(cat, [])]
        if cat in missing_by_cat:
            related_ids.append(missing_by_cat[cat])
        dup = _find_duplicate_deliverable(deliverables, clean_title, primary_conf_id=item.id)
        if dup is not None:
            dup.related_item_ids = list(dict.fromkeys([*dup.related_item_ids, *related_ids]))
            continue
        status = "to_be_confirmed" if (cat in missing_by_cat or unclear_by_cat.get(cat)) else "confirmed"
        deliverables.append(
            DeliverableItem(
                id=f"deliv_conf_{idx}",
                title=clean_title,
                category=cat,
                status=status,
                source="client_text",
                related_item_ids=list(dict.fromkeys(related_ids)),
            )
        )

    # 3. Baseline deliverables for mandatory categories (To Be Confirmed when blocked or missing).
    for category in MANDATORY_CATEGORIES:
        spec = _BASELINE_SPECS[category]
        cat_confirmed = confirmed_by_cat.get(category, [])
        cat_unclear = unclear_by_cat.get(category, [])
        cat_missing = missing_by_cat.get(category)

        for deliv_id, deliv_title, deliv_cat in spec.deliverables:
            dup = _find_duplicate_deliverable(deliverables, deliv_title)
            if dup is not None:
                continue
            related_ids = [item.id for item in cat_confirmed]
            if cat_missing:
                related_ids.append(cat_missing)
            related_ids.extend(cat_unclear)

            is_blocked = bool(cat_missing or cat_unclear or not cat_confirmed)
            deliverables.append(
                DeliverableItem(
                    id=deliv_id,
                    title=deliv_title,
                    category=deliv_cat if project_type != "general" else category,
                    status="to_be_confirmed" if is_blocked else "confirmed",
                    source="rule_baseline",
                    related_item_ids=list(dict.fromkeys(related_ids)),
                )
            )

    return deliverables


def _deliverable_matches_gap(
    deliverable: DeliverableItem,
    gap_id: str,
    gap_category: str,
    *,
    has_confirmed_timeline: bool = False,
) -> bool:
    """Determine whether a gap item blocks a deliverable."""
    if gap_id in deliverable.related_item_ids:
        return True
    deliv_cat = normalize_category(deliverable.category)
    if deliv_cat == gap_category:
        return True
    # Timeline cross-cuts all unconfirmed deliverables only when no concrete deadline is confirmed.
    if (
        gap_category == "timeline_deadline"
        and deliverable.status != "confirmed"
        and (gap_id.startswith("miss_") or not has_confirmed_timeline)
    ):
        return True
    return False


def build_impact_graph(
    unclear_items: list[UnclearItem],
    missing_items: list[MissingItem],
    deliverables_checklist: list[DeliverableItem],
    *,
    has_confirmed_timeline: bool = False,
) -> ImpactGraph:
    """Construct a two-column React-Flow ImpactGraph (gaps at x=50, deliverables at x=420)."""
    nodes: list[ImpactGraphNode] = []
    edges: list[ImpactGraphEdge] = []

    gap_entries: list[tuple[str, str, str, str, str, str]] = []
    for item in unclear_items:
        gap_entries.append(
            (
                item.id,
                item.title,
                "unclear",
                item.status_label,
                normalize_category(item.category),
                item.reason,
            )
        )
    for item in missing_items:
        gap_entries.append(
            (
                item.id,
                item.title,
                "missing",
                item.status_label,
                normalize_category(item.category),
                item.description,
            )
        )

    deliverable_ids = {item.id for item in deliverables_checklist}
    outgoing_counts: dict[str, int] = {gap_id: 0 for gap_id, *_ in gap_entries}
    incoming_counts: dict[str, int] = {deliv.id: 0 for deliv in deliverables_checklist}

    for gap_id, _, _, _, gap_category, _ in gap_entries:
        for deliv in deliverables_checklist:
            if deliv.id not in deliverable_ids:
                continue
            if _deliverable_matches_gap(
                deliv,
                gap_id,
                gap_category,
                has_confirmed_timeline=has_confirmed_timeline,
            ):
                outgoing_counts[gap_id] += 1
                incoming_counts[deliv.id] += 1
                edges.append(
                    ImpactGraphEdge(
                        id=f"edge_{gap_id}_{deliv.id}",
                        source=gap_id,
                        target=deliv.id,
                        label="blocks",
                        type="smoothstep",
                        animated=True,
                    )
                )

    for idx, (gap_id, label, kind, status, category, detail) in enumerate(gap_entries):
        count = outgoing_counts[gap_id]
        nodes.append(
            ImpactGraphNode(
                id=gap_id,
                type="default",
                position=ImpactGraphPosition(x=50, y=idx * 130),
                data=ImpactGraphNodeData(
                    label=label,
                    kind=kind,  # type: ignore[arg-type]
                    status=status,
                    category=category,
                    detail=detail,
                    blocks_count=count,
                    blocked_count=0,
                ),
            )
        )

    for idx, deliv in enumerate(deliverables_checklist):
        nodes.append(
            ImpactGraphNode(
                id=deliv.id,
                type="default",
                position=ImpactGraphPosition(x=420, y=idx * 130),
                data=ImpactGraphNodeData(
                    label=deliv.title,
                    kind="deliverable",
                    status=deliv.status,
                    category=deliv.category,
                    detail=f"Source: {deliv.source}",
                    blocks_count=0,
                    blocked_count=incoming_counts[deliv.id],
                ),
            )
        )

    return ImpactGraph(nodes=nodes, edges=edges)


_TOPIC_OPTION_PRESETS: tuple[tuple[tuple[str, ...], str, tuple[str, str], tuple[str, str]], ...] = (
    (
        ("refund", "money back", "reimburse"),
        "What refund rule should apply when a customer cancels?",
        ("Full refund before cutoff window", "Refund allowed up to 24h before slot."),
        ("Partial fee or store credit only", "Deduct processing fee or issue credit."),
    ),
    (
        ("cancel", "cancellation", "reschedule"),
        "How should cancellations and rescheduling be handled?",
        ("Self-serve cancel before cutoff", "Automated cancellation within policy window."),
        ("Admin-approved cancellation request", "Manual review before confirming cancel."),
    ),
    (
        ("admin", "backoffice", "moderator", "staff"),
        "Which controls does the admin panel need for V1?",
        ("View & update orders/bookings only", "Simple status management dashboard."),
        ("Full CRUD, roles & analytics export", "Multi-role permissions and reports."),
    ),
    (
        ("payment", "upi", "stripe", "razorpay", "checkout", "billing"),
        "Which payment acceptance flow should be enabled in V1?",
        ("Single checkout gateway + instant receipt", "Fastest standard payment integration."),
        ("Multi-method checkout + split/partial pay", "Supports deposits, refunds, and retries."),
    ),
    (
        ("auth", "login", "signup", "role", "account", "permission"),
        "What authentication and user role model is required?",
        ("Email/OTP login for single user role", "Simple customer sign-in flow."),
        ("Social/SSO login + multi-role access", "Separate customer, staff, and admin roles."),
    ),
)

_STYLE_QUOTES: frozenset[str] = frozenset(
    {"modern", "clean", "nice", "good looking", "good-looking", "professional", "minimal", "something like"}
)


def _owner_options(cat: str) -> tuple[QuestionOption, QuestionOption]:
    """Build A/B owner options matching content or general ownership."""
    if cat == "content_owner":
        spec = _BASELINE_SPECS["content_owner"]
        return (
            QuestionOption(key="A", label=spec.option_a[0], description=spec.option_a[1]),
            QuestionOption(key="B", label=spec.option_b[0], description=spec.option_b[1]),
        )
    return (
        QuestionOption(
            key="A",
            label="Client team provides / owns this",
            description="Supplied directly by your team before build starts.",
        ),
        QuestionOption(
            key="B",
            label="Agency / dev team handles this",
            description="Drafted or managed by our team with your sign-off.",
        ),
    )


def _build_intent_aligned_options(
    question_text: str,
    cat: str,
) -> tuple[QuestionOption, QuestionOption] | None:
    """Return A/B options aligned to owner or timing question intent when detected."""
    if _OWNER_INTENT_RE.search(question_text):
        return _owner_options(cat)
    if _TIMING_INTENT_RE.search(question_text):
        return (
            QuestionOption(
                key="A",
                label="Ready before kickoff / within 1 week",
                description="Locks V1 milestone schedule immediately.",
            ),
            QuestionOption(
                key="B",
                label="Confirmed in Phase 1 / within 2–4 weeks",
                description="Target date locked prior to live launch.",
            ),
        )
    if _PROVIDE_INTENT_RE.search(question_text):
        return _owner_options(cat)
    return None


def _build_unclear_question_and_options(
    item: UnclearItem,
    cat: str,
) -> tuple[str, QuestionOption, QuestionOption]:
    """Generate a topic-matched question and intent-aligned A/B options for an unclear item."""
    suggested_q = _clean_inline_ws(item.suggested_question) if item.suggested_question else ""
    if suggested_q:
        intent_opts = _build_intent_aligned_options(suggested_q, cat)
        if intent_opts is not None:
            return (suggested_q, intent_opts[0], intent_opts[1])

    if item.source == "vague_lexicon" or item.title.startswith("Ambiguous Term:"):
        spec = _BASELINE_SPECS.get(cat, _BASELINE_SPECS["core_features"])
        if item.quote and item.quote.strip().lower() in _STYLE_QUOTES:
            return (
                f'You mentioned "{_clean_inline_ws(item.quote)}" — which visual direction & layout scope fits best?',
                QuestionOption(
                    key="A",
                    label="Clean minimalist 4–5 page template",
                    description="Fast build using shared reference links.",
                ),
                QuestionOption(
                    key="B",
                    label="Custom branded design system",
                    description="Bespoke UI components with brand guidelines.",
                ),
            )
        question_text = (
            f'You mentioned "{_clean_inline_ws(item.quote)}" — {spec.question[0].lower()}{spec.question[1:]}'
            if item.quote
            else spec.question
        )
        return (
            question_text,
            QuestionOption(key="A", label=spec.option_a[0], description=spec.option_a[1]),
            QuestionOption(key="B", label=spec.option_b[0], description=spec.option_b[1]),
        )

    combined = f"{item.title} {item.reason}".lower()
    for keywords, preset_q, opt_a, opt_b in _TOPIC_OPTION_PRESETS:
        if any(kw in combined for kw in keywords):
            question = suggested_q or preset_q
            return (
                question,
                QuestionOption(key="A", label=opt_a[0], description=opt_a[1]),
                QuestionOption(key="B", label=opt_b[0], description=opt_b[1]),
            )

    clean_title = _clean_inline_ws(item.title)
    if not suggested_q:
        fallback_intent = _build_intent_aligned_options(f"{item.title} {item.reason}", cat)
        if fallback_intent is not None:
            return (
                f"Who or when should {clean_title} be finalized for V1?",
                fallback_intent[0],
                fallback_intent[1],
            )

    question = suggested_q or f"What specific behavior should we lock in for {clean_title}?"
    return (
        question,
        QuestionOption(
            key="A",
            label=f"Standard V1 {clean_title} workflow",
            description="Minimal default behavior to launch on time.",
        ),
        QuestionOption(
            key="B",
            label=f"Configurable {clean_title} rules",
            description="Custom business rules and edge-case controls.",
        ),
    )


def build_quick_questions(
    project_type: ProjectType,
    unclear_items: list[UnclearItem],
    missing_items: list[MissingItem],
    deliverables_checklist: list[DeliverableItem],
    impact_graph: ImpactGraph,
    *,
    has_confirmed_timeline: bool = False,
) -> list[QuickQuestion]:
    """Build 2-4 concise A/B quick questions sorted by blocks_count descending then severity."""
    blocked_by_source: dict[str, list[str]] = {}
    for edge in impact_graph.edges:
        blocked_by_source.setdefault(edge.source, []).append(edge.target)

    valid_deliv_ids = {item.id for item in deliverables_checklist}
    candidates: list[tuple[int, int, str, QuickQuestion]] = []
    seen_unclear_topics: set[tuple[str, str]] = set()
    seen_vague_categories: set[str] = set()
    seen_categories: set[str] = set()

    # 1. Preserve distinct unclear topics even when sharing category or sentence span.
    for item in unclear_items:
        cat = normalize_category(item.category)
        is_vague_lexicon = item.source == "vague_lexicon" or item.title.startswith("Ambiguous Term:")
        if (
            has_confirmed_timeline
            and cat == "timeline_deadline"
            and item.quote
            and item.quote.strip().lower() in RELATIVE_URGENCY_TERMS
        ):
            continue
        if is_vague_lexicon and cat in seen_vague_categories:
            continue
        topic_key = (cat, " ".join(item.title.strip().lower().split()))
        if topic_key in seen_unclear_topics:
            continue

        seen_unclear_topics.add(topic_key)
        seen_categories.add(cat)
        if is_vague_lexicon:
            seen_vague_categories.add(cat)

        spec = _BASELINE_SPECS.get(cat, _BASELINE_SPECS["core_features"])
        blocked_ids = [
            did for did in blocked_by_source.get(item.id, []) if did in valid_deliv_ids
        ]
        blocks_count = len(blocked_ids)
        question_text, opt_a, opt_b = _build_unclear_question_and_options(item, cat)
        severity_rank = _SEVERITY_RANK.get(spec.severity, 1)
        candidates.append(
            (
                -blocks_count,
                severity_rank,
                item.id,
                QuickQuestion(
                    id=f"qq_{item.id}",
                    target_item_id=item.id,
                    question=question_text,
                    category=cat,
                    options=sorted([opt_a, opt_b], key=lambda opt: opt.key),
                    blocks_count=blocks_count,
                    blocked_deliverables=blocked_ids,
                ),
            )
        )

    # 2. Add missing mandatory baseline questions for any categories not yet covered.
    for item in missing_items:
        cat = normalize_category(item.category)
        if cat in seen_categories:
            continue
        spec = _BASELINE_SPECS.get(cat)
        if spec is None:
            continue
        seen_categories.add(cat)
        blocked_ids = [
            did for did in blocked_by_source.get(item.id, []) if did in valid_deliv_ids
        ]
        blocks_count = len(blocked_ids)
        severity_rank = _SEVERITY_RANK.get(item.severity, 1)
        candidates.append(
            (
                -blocks_count,
                severity_rank,
                item.id,
                QuickQuestion(
                    id=f"qq_{item.id}",
                    target_item_id=item.id,
                    question=spec.question,
                    category=cat,
                    options=[
                        QuestionOption(
                            key="A",
                            label=spec.option_a[0],
                            description=spec.option_a[1],
                        ),
                        QuestionOption(
                            key="B",
                            label=spec.option_b[0],
                            description=spec.option_b[1],
                        ),
                    ],
                    blocks_count=blocks_count,
                    blocked_deliverables=blocked_ids,
                ),
            )
        )

    candidates.sort(key=lambda entry: (entry[0], entry[1], entry[2]))
    selected = [entry[3] for entry in candidates[:4]]

    for fallback_qq in _FALLBACK_KICKOFF_QUESTIONS:
        if len(selected) >= 2:
            break
        selected.append(fallback_qq)

    return selected


def build_copy_ready_chat_message(
    project_type: ProjectType,
    confirmed_items: list[ConfirmedItem],
    quick_questions: list[QuickQuestion],
) -> str:
    """Format a concise, client-ready message for WhatsApp/Slack/Email with A/B choices."""
    project_label = _PROJECT_LABELS[project_type].lower()
    eligible = [
        item
        for item in confirmed_items
        if not _is_redundant_project_type_item(item, project_type)
    ]
    core_features = [
        item
        for item in eligible
        if normalize_category(item.category) == "core_features"
        and not _is_non_deliverable_constraint(item.title, item.category)
    ]
    other_scope = [
        item
        for item in eligible
        if item not in core_features
        and not _is_non_deliverable_constraint(item.title, item.category)
    ]
    constraints = [
        item
        for item in eligible
        if item not in core_features and item not in other_scope
    ]
    prioritized = [*core_features, *other_scope, *constraints]

    if prioritized:
        confirmed_summary = "; ".join(_clean_inline_ws(item.title) for item in prioritized[:4])
        intro = (
            f"Thanks for sharing the details for your {project_label}! "
            f"So far I have noted: {confirmed_summary}."
        )
    else:
        intro = (
            f"Thanks for reaching out about your {project_label}! "
            "To lock down an accurate timeline and quote without guesswork, could you reply A or B on these quick points?"
        )

    lines = [intro, ""]
    for idx, qq in enumerate(quick_questions, start=1):
        opt_a, opt_b = qq.options[0], qq.options[1]
        lines.append(f"{idx}. {_clean_inline_ws(qq.question)}")
        lines.append(
            f"   A) {_clean_inline_ws(opt_a.label)}  |  B) {_clean_inline_ws(opt_b.label)}"
        )
    lines.append("")
    lines.append("Reply with quick letters (e.g., 1A, 2B) and I will share a locked scope & timeline!")
    return sanitize_output_text("\n".join(lines))
