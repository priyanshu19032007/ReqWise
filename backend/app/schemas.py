from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

ProjectType = Literal["website", "web_app", "mobile_app", "general"]
MatchType = Literal["exact", "case_insensitive", "normalized", "fuzzy_normalized", "regex_backup"]
UnclearSource = Literal[
    "llm",
    "verifier",
    "regex",
    "rule",
    "demoted_unverified_quote",
    "vague_lexicon",
]
SeverityLevel = Literal["high", "medium", "low"]
DeliverableStatus = Literal["confirmed", "needs_clarification", "to_be_confirmed"]
DeliverableSource = Literal["client_text", "rule_baseline", "llm_inferred"]
RegexFindingKind = Literal["fact", "ambiguity", "contact", "constraint", "integration"]
GraphNodeKind = Literal["confirmed", "unclear", "missing", "deliverable", "question"]
AnalysisMode = Literal["llm_plus_rules", "rules_fallback"]


def validate_span_indices(start_idx: int | None, end_idx: int | None) -> None:
    """Validate that span indices are paired and satisfy 0 <= start_idx < end_idx."""
    if (start_idx is None) != (end_idx is None):
        raise ValueError("start_idx and end_idx must both be set or both be None.")
    if start_idx is not None and end_idx is not None:
        if start_idx < 0 or start_idx >= end_idx:
            raise ValueError(
                f"Indices must satisfy 0 <= start_idx < end_idx (got start_idx={start_idx}, end_idx={end_idx})."
            )


class _IndexedSpanModel(BaseModel):
    """Shared base model enforcing character span invariants when indices are present."""

    start_idx: int | None = None
    end_idx: int | None = None

    @model_validator(mode="after")
    def _validate_indices(self) -> _IndexedSpanModel:
        validate_span_indices(self.start_idx, self.end_idx)
        return self


class AnalyzeTextRequest(BaseModel):
    """Request body for analyzing raw client requirement text."""

    model_config = ConfigDict(str_strip_whitespace=False, extra="forbid")

    raw_text: str = Field(..., min_length=5, max_length=50000)
    project_type: ProjectType = "website"

    @field_validator("raw_text")
    @classmethod
    def _validate_raw_text(cls, value: str) -> str:
        cleaned = value.replace("\x00", "")
        if len(cleaned.strip()) < 5:
            raise ValueError("raw_text must contain at least 5 non-whitespace characters.")
        return cleaned


class LLMConfirmedCandidate(BaseModel):
    """Confirmed requirement candidate emitted by Pass 1 Gemini extraction."""

    title: str = Field(..., min_length=1)
    category: str = Field(..., min_length=1)
    exact_quote: str = Field(..., min_length=1)
    summary: str = Field(..., min_length=1)


class LLMUnclearCandidate(BaseModel):
    """Ambiguous requirement candidate emitted by Pass 1 Gemini extraction."""

    title: str = Field(..., min_length=1)
    category: str = Field(..., min_length=1)
    reason: str = Field(..., min_length=1)
    exact_quote: str | None = None
    suggested_question: str | None = None


class LLMDeliverableCandidate(BaseModel):
    """Deliverable detected or implied in client text by Pass 1 Gemini extraction."""

    title: str = Field(..., min_length=1)
    category: str = "deliverable"
    evidence_quote: str | None = None
    notes: str = ""


class LLMExtractionPayload(BaseModel):
    """Structured output schema for Pass 1 requirement extraction."""

    confirmed_candidates: list[LLMConfirmedCandidate] = Field(default_factory=list)
    unclear_candidates: list[LLMUnclearCandidate] = Field(default_factory=list)
    detected_deliverables: list[LLMDeliverableCandidate] = Field(default_factory=list)


class DemoteAction(BaseModel):
    """Patch action demoting a confirmed candidate to unclear."""

    item_id: str = Field(..., min_length=1)
    reason: str = Field(..., min_length=1)


class LayerPatchPayload(BaseModel):
    """Patch-only structured output returned by relay Layers 2+."""

    add_confirmed: list[LLMConfirmedCandidate] = Field(default_factory=list)
    add_unclear: list[LLMUnclearCandidate] = Field(default_factory=list)
    demote_to_unclear: list[DemoteAction] = Field(default_factory=list)
    remove_ids: list[str] = Field(default_factory=list)
    add_deliverables: list[str] = Field(default_factory=list)


class ConfirmedItem(_IndexedSpanModel):
    """Verified requirement grounded by an exact or normalized span in raw_text."""

    id: str = Field(..., min_length=1)
    title: str = Field(..., min_length=1)
    category: str = Field(..., min_length=1)
    summary: str = Field(..., min_length=1)
    quote: str = Field(..., min_length=1)
    start_idx: int
    end_idx: int
    match_type: MatchType


class UnclearItem(_IndexedSpanModel):
    """Ambiguous item or unverified LLM candidate requiring client clarification."""

    id: str = Field(..., min_length=1)
    title: str = Field(..., min_length=1)
    category: str = Field(..., min_length=1)
    reason: str = Field(..., min_length=1)
    quote: str | None = None
    start_idx: int | None = None
    end_idx: int | None = None
    source: UnclearSource = "llm"
    demoted_from_confirmed: bool = False
    status_label: str = "Needs Clarification"
    suggested_question: str | None = None


class MissingItem(BaseModel):
    """Expected project requirement absent from the client input."""

    id: str = Field(..., min_length=1)
    title: str = Field(..., min_length=1)
    category: str = Field(..., min_length=1)
    description: str = Field(..., min_length=1)
    severity: SeverityLevel = "medium"
    status_label: Literal["To Be Confirmed"] = "To Be Confirmed"


class RegexFinding(_IndexedSpanModel):
    """Deterministic pattern match extracted from raw_text."""

    id: str = Field(..., min_length=1)
    rule_id: str = Field(..., min_length=1)
    kind: RegexFindingKind
    label: str = Field(..., min_length=1)
    matched_text: str = Field(..., min_length=1)
    start_idx: int
    end_idx: int


class BriefSection(BaseModel):
    """Logical section of the structured draft project brief."""

    heading: str = Field(..., min_length=1)
    confirmed: list[str] = Field(default_factory=list)
    to_be_confirmed: list[str] = Field(default_factory=list)


class DraftBrief(BaseModel):
    """Live-updating draft scope brief containing only verified facts and explicit TBC gaps."""

    title: str = Field(..., min_length=1)
    project_type: ProjectType
    summary: str = Field(..., min_length=1)
    sections: list[BriefSection] = Field(default_factory=list)
    markdown: str = Field(..., min_length=1)


class DeliverableItem(BaseModel):
    """Actionable deliverable entry with verification readiness status."""

    id: str = Field(..., min_length=1)
    title: str = Field(..., min_length=1)
    category: str = Field(..., min_length=1)
    status: DeliverableStatus
    source: DeliverableSource = "client_text"
    related_item_ids: list[str] = Field(default_factory=list)


class ImpactGraphPosition(BaseModel):
    """2D canvas coordinates for a React-Flow node."""

    x: float
    y: float


class ImpactGraphNodeData(BaseModel):
    """Domain payload carried by a React-Flow node."""

    label: str = Field(..., min_length=1)
    kind: GraphNodeKind
    status: str = Field(..., min_length=1)
    category: str = ""
    detail: str = ""
    blocks_count: int = Field(default=0, ge=0)
    blocked_count: int = Field(default=0, ge=0)


class ImpactGraphNode(BaseModel):
    """React-Flow compatible node descriptor."""

    id: str = Field(..., min_length=1)
    type: str = "default"
    position: ImpactGraphPosition
    data: ImpactGraphNodeData


class ImpactGraphEdge(BaseModel):
    """React-Flow compatible directed edge descriptor."""

    id: str = Field(..., min_length=1)
    source: str = Field(..., min_length=1)
    target: str = Field(..., min_length=1)
    label: str | None = None
    type: str = "smoothstep"
    animated: bool = False


class ImpactGraph(BaseModel):
    """React-Flow dependency graph connecting gaps, questions, and deliverables."""

    nodes: list[ImpactGraphNode] = Field(default_factory=list)
    edges: list[ImpactGraphEdge] = Field(default_factory=list)


class QuestionOption(BaseModel):
    """Single A/B choice option for resolving an unclear or missing item."""

    key: Literal["A", "B"]
    label: str = Field(..., min_length=1)
    description: str = ""


class QuickQuestion(BaseModel):
    """Rapid A/B clarification prompt showing downstream deliverables blocked."""

    id: str = Field(..., min_length=1)
    target_item_id: str = Field(..., min_length=1)
    question: str = Field(..., min_length=1)
    category: str = Field(..., min_length=1)
    options: list[QuestionOption] = Field(..., min_length=2, max_length=2)
    blocks_count: int = Field(..., ge=0)
    blocked_deliverables: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validate_ab_options(self) -> QuickQuestion:
        if [option.key for option in self.options] != ["A", "B"]:
            raise ValueError("QuickQuestion options must contain keys ['A', 'B'] in order.")
        return self


class AnalysisMeta(BaseModel):
    """Non-sensitive execution metadata for the analysis run."""

    analysis_mode: AnalysisMode
    model: str | None = None
    verifier_demoted_count: int = Field(default=0, ge=0)
    processing_time_ms: float = Field(default=0.0, ge=0.0)
    char_count: int = Field(..., ge=0)
    source_type: Literal["text", "file"] = "text"
    stateless_privacy: bool = True
    stateless_verified: bool = True
    processed_at_utc: str = ""
    fallback_mode: bool = False
    llm_retries_used: int = Field(default=0, ge=0)
    pipeline_steps_executed: list[str] = Field(default_factory=list)
    layer_mode: str = "relay"
    layers_executed: list[str] = Field(default_factory=list)
    layers_skipped: list[str] = Field(default_factory=list)
    layer_trace: list[dict[str, str | int]] = Field(default_factory=list)
    change_log: list[dict[str, str | int]] = Field(default_factory=list)
    pii_masked_count: int = Field(default=0, ge=0)
    warnings: list[str] = Field(default_factory=list)


PipelineMeta = AnalysisMeta


class AnalyzeResponse(BaseModel):
    """Complete verified requirement analysis payload returned by ReqWise."""

    raw_text: str
    project_type: ProjectType
    readiness_score: int = Field(..., ge=0, le=100)
    confirmed_items: list[ConfirmedItem] = Field(default_factory=list)
    unclear_items: list[UnclearItem] = Field(default_factory=list)
    missing_items: list[MissingItem] = Field(default_factory=list)
    regex_findings: list[RegexFinding] = Field(default_factory=list)
    draft_brief: DraftBrief
    deliverables_checklist: list[DeliverableItem] = Field(default_factory=list)
    impact_graph: ImpactGraph
    quick_questions: list[QuickQuestion] = Field(default_factory=list)
    copy_ready_chat_message: str
    meta: AnalysisMeta


class HealthResponse(BaseModel):
    """Health check response for service readiness."""

    status: Literal["ok"] = "ok"
    service: str = "reqwise-backend"
    version: str = "0.1.0"
    llm_configured: bool = False
    stateless_mode: bool = True
    stateless: bool = True
    database: Literal["none"] = "none"
