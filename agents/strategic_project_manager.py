"""
PYOS Strategic Project Manager
Two-layer PM agent: technical knowledge management + strategic intelligence.

Architecture:
  Layer 1 (Technical KM):
    File scanning -> classification -> structured extraction -> index management
  Layer 2 (Strategic Intelligence):
    Contradiction detection -> 3-lens analysis -> blind spot identification ->
    risk flagging -> implied task generation

5 commands:
  intake  -- scan project directory, process new files, update knowledge index
  next    -- prioritize next action with full context
  gaps    -- detect knowledge gaps and unverified assumptions
  lens    -- multi-perspective strategic analysis
  status  -- full cycle: intake -> gaps -> lens -> next

This module defines data structures, scoring algorithms, lens frameworks,
and document processing pipelines. The actual agent execution happens
through Claude Code's Agent tool.
"""

import os
import re
from datetime import datetime
from dataclasses import dataclass, field
from typing import Optional
from enum import Enum
from pathlib import Path


# ── Enums ─────────────────────────────────────────────

class DocumentType(Enum):
    """Classification of project documents."""
    PRESENTATION = "presentation"    # Pitch decks, slide-based docs
    REGULATORY = "regulatory"        # Permits, licenses, compliance docs
    FINANCIAL = "financial"          # Budgets, projections, invoices
    PROPOSAL = "proposal"           # Business proposals, partnership offers
    TECHNICAL = "technical"         # Architecture docs, specs, diagrams
    LEGAL = "legal"                 # Contracts, agreements, terms
    COMMUNICATION = "communication"  # Emails, meeting notes, memos
    RESEARCH = "research"           # Market research, competitor analysis
    PLANNING = "planning"           # Roadmaps, timelines, milestones
    UNKNOWN = "unknown"


class FileFormat(Enum):
    PDF = "pdf"
    MARKDOWN = "md"
    HTML = "html"
    TEXT = "txt"
    DOCX = "docx"
    UNSUPPORTED = "unsupported"


class Priority(Enum):
    CRITICAL = 5
    HIGH = 4
    MEDIUM = 3
    LOW = 2
    BACKLOG = 1


class Urgency(Enum):
    OVERDUE = 5
    TODAY = 4
    THIS_WEEK = 3
    NEXT_WEEK = 2
    NO_DEADLINE = 1


class RiskLevel(Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MODERATE = "moderate"
    LOW = "low"
    UNKNOWN = "unknown"


class LensType(Enum):
    """Three strategic lenses for multi-perspective analysis."""
    INDUSTRY_EXPERT = "industry_expert"
    RED_TEAM = "red_team"
    PATTERN_MATCHER = "pattern_matcher"


class GapType(Enum):
    """Types of knowledge gaps."""
    MISSING_DATA = "missing_data"           # Expected document/data not present
    UNVERIFIED = "unverified"               # Claim exists but no supporting evidence
    CONTRADICTED = "contradicted"           # Two sources disagree
    OUTDATED = "outdated"                   # Information older than threshold
    INCOMPLETE = "incomplete"               # Partial information available
    ASSUMED = "assumed"                     # Implicit assumption not validated


class TaskSource(Enum):
    """How an implied task was generated."""
    DOCUMENT_ANALYSIS = "document_analysis"  # Extracted from document content
    GAP_DETECTION = "gap_detection"         # Generated to fill a knowledge gap
    CONTRADICTION = "contradiction"          # Generated to resolve conflicting info
    DEADLINE_DERIVED = "deadline_derived"    # Implied by an upcoming deadline
    RISK_MITIGATION = "risk_mitigation"     # Generated to address a risk flag
    LENS_INSIGHT = "lens_insight"           # Surfaced by strategic lens analysis


# ── Data Structures ───────────────────────────────────

@dataclass
class DocumentMetadata:
    """Metadata for a processed document."""
    filepath: str
    filename: str
    format: FileFormat
    doc_type: DocumentType
    processed_at: str = ""
    file_size_bytes: int = 0
    page_count: int = 0
    word_count: int = 0
    hash: str = ""  # For change detection


@dataclass
class ExtractedFact:
    """A single fact extracted from a document."""
    fact: str
    source_file: str
    category: str = ""  # financial, legal, technical, timeline, etc.
    confidence: str = "stated"  # stated, inferred, uncertain
    date_referenced: str = ""
    related_entities: list[str] = field(default_factory=list)


@dataclass
class PersonReference:
    """A person mentioned in project documents."""
    name: str
    role: str = ""
    organization: str = ""
    first_mentioned_in: str = ""
    context: str = ""


@dataclass
class Decision:
    """A decision or commitment found in documents."""
    description: str
    source_file: str
    date: str = ""
    decided_by: str = ""
    implications: list[str] = field(default_factory=list)
    status: str = "active"  # active, superseded, revoked


@dataclass
class Deadline:
    """A deadline extracted from documents."""
    description: str
    date: str
    source_file: str
    priority: Priority = Priority.MEDIUM
    dependencies: list[str] = field(default_factory=list)
    status: str = "upcoming"  # upcoming, imminent, overdue, completed


@dataclass
class DocumentExtraction:
    """Complete extraction from a single document."""
    metadata: DocumentMetadata
    key_facts: list[ExtractedFact] = field(default_factory=list)
    people: list[PersonReference] = field(default_factory=list)
    decisions: list[Decision] = field(default_factory=list)
    deadlines: list[Deadline] = field(default_factory=list)
    open_questions: list[str] = field(default_factory=list)
    connections: list[str] = field(default_factory=list)  # Links to other docs


@dataclass
class KnowledgeGap:
    """A detected gap in project knowledge."""
    description: str
    gap_type: GapType
    severity: RiskLevel = RiskLevel.UNKNOWN
    expected_source: str = ""  # What document/data should fill this
    discovered_in: str = ""  # Which document revealed this gap
    resolution_action: str = ""  # What to do about it


@dataclass
class RiskFlag:
    """A risk identified through analysis."""
    description: str
    risk_level: RiskLevel
    category: str = ""  # regulatory, financial, operational, reputational
    source: str = ""
    mitigation: str = ""
    deadline: str = ""


@dataclass
class ImpliedTask:
    """A task generated from document analysis."""
    description: str
    source: TaskSource
    priority_score: float = 0.0
    urgency: Urgency = Urgency.NO_DEADLINE
    generated_from: str = ""  # Source document or analysis
    rationale: str = ""
    blocking: list[str] = field(default_factory=list)  # What this unblocks


@dataclass
class LensAnalysis:
    """Output from a single strategic lens."""
    lens: LensType
    observations: list[str] = field(default_factory=list)
    risks: list[RiskFlag] = field(default_factory=list)
    blind_spots: list[str] = field(default_factory=list)
    recommendations: list[str] = field(default_factory=list)


@dataclass
class ContextIndex:
    """The master knowledge index for a project."""
    project_name: str
    last_updated: str = ""
    documents_processed: list[DocumentMetadata] = field(default_factory=list)
    total_facts: int = 0
    total_decisions: int = 0
    total_deadlines: int = 0
    total_gaps: int = 0
    coverage_areas: list[str] = field(default_factory=list)  # What's covered
    expected_areas: list[str] = field(default_factory=list)  # What should be covered


# ── File Processing Pipeline ──────────────────────────

class DocumentProcessor:
    """
    Processes project files into structured extractions.

    Pipeline:
      detect format -> classify type -> extract content ->
      structured extraction -> Layer 2 enrichment -> update index
    """

    FORMAT_MAP = {
        ".pdf": FileFormat.PDF,
        ".md": FileFormat.MARKDOWN,
        ".html": FileFormat.HTML,
        ".htm": FileFormat.HTML,
        ".txt": FileFormat.TEXT,
        ".docx": FileFormat.DOCX,
    }

    # Keywords for document type classification
    TYPE_SIGNALS: dict[DocumentType, list[str]] = {
        DocumentType.PRESENTATION: ["slide", "deck", "presentation", "pitch"],
        DocumentType.REGULATORY: [
            "permit", "license", "regulation", "compliance",
            "authority", "approval", "certification",
        ],
        DocumentType.FINANCIAL: [
            "budget", "revenue", "cost", "projection", "invoice",
            "financial", "profit", "margin", "capex", "opex",
        ],
        DocumentType.PROPOSAL: ["proposal", "offer", "partnership", "agreement draft"],
        DocumentType.TECHNICAL: [
            "architecture", "specification", "technical", "diagram",
            "api", "schema", "infrastructure",
        ],
        DocumentType.LEGAL: [
            "contract", "agreement", "terms", "clause",
            "liability", "indemnity", "jurisdiction",
        ],
        DocumentType.COMMUNICATION: [
            "meeting", "minutes", "memo", "email",
            "call notes", "follow-up",
        ],
        DocumentType.RESEARCH: [
            "market", "competitor", "analysis", "benchmark",
            "survey", "research", "landscape",
        ],
        DocumentType.PLANNING: [
            "roadmap", "timeline", "milestone", "gantt",
            "plan", "phase", "sprint",
        ],
    }

    def detect_format(self, filepath: str) -> FileFormat:
        """Detect file format from extension."""
        ext = Path(filepath).suffix.lower()
        return self.FORMAT_MAP.get(ext, FileFormat.UNSUPPORTED)

    def classify_type(self, filepath: str, content_preview: str = "") -> DocumentType:
        """
        Classify document type from filename and content preview.

        Uses keyword matching. In production, the LLM refines
        this classification after reading the full content.
        """
        text = (Path(filepath).stem + " " + content_preview).lower()

        scores: dict[DocumentType, int] = {}
        for doc_type, signals in self.TYPE_SIGNALS.items():
            score = sum(1 for signal in signals if signal in text)
            if score > 0:
                scores[doc_type] = score

        if scores:
            return max(scores, key=scores.get)
        return DocumentType.UNKNOWN

    def scan_directory(self, directory: str) -> list[str]:
        """
        Scan a project directory for processable files.

        Skips hidden files, build artifacts, and virtual environments.
        """
        skip_dirs = {".git", ".venv", "node_modules", "__pycache__", ".next", "dist", "build"}
        processable = []

        for root, dirs, files in os.walk(directory):
            # Skip hidden/build directories
            dirs[:] = [d for d in dirs if d not in skip_dirs and not d.startswith(".")]

            for filename in files:
                filepath = os.path.join(root, filename)
                fmt = self.detect_format(filepath)
                if fmt != FileFormat.UNSUPPORTED:
                    processable.append(filepath)

        return sorted(processable)

    def build_metadata(self, filepath: str) -> DocumentMetadata:
        """Build metadata for a file."""
        stat = os.stat(filepath) if os.path.exists(filepath) else None
        return DocumentMetadata(
            filepath=filepath,
            filename=Path(filepath).name,
            format=self.detect_format(filepath),
            doc_type=self.classify_type(filepath),
            processed_at=datetime.now().isoformat(),
            file_size_bytes=stat.st_size if stat else 0,
        )

    def extract(self, filepath: str) -> DocumentExtraction:
        """
        Extract structured data from a document.

        In production, this sends the document content to the LLM
        with extraction instructions. Here we define the structure.

        The LLM extracts:
        - 5-10 key facts (bullets)
        - People mentioned + roles
        - Decisions/commitments with dates
        - Deadlines
        - Open questions
        - Connections to other documents
        """
        metadata = self.build_metadata(filepath)
        return DocumentExtraction(metadata=metadata)


# ── Prioritization Engine ─────────────────────────────

class PrioritizationEngine:
    """
    Scores tasks using a weighted multi-factor formula.

    score = urgency * impact * unblocking * (1/effort) * alignment

    Each factor is scored 1-5 and multiplied.
    The formula deliberately over-weights urgency and unblocking
    to surface bottleneck-clearing work.
    """

    # Factor weights -- how much each dimension matters
    WEIGHTS = {
        "urgency": 2.0,      # Time pressure multiplied
        "impact": 1.5,       # Business impact
        "unblocking": 1.8,   # How many things does this unblock?
        "effort": 0.8,       # Inverse: lower effort = higher score
        "alignment": 1.0,    # Strategic alignment
    }

    def score_task(
        self,
        urgency: int,
        impact: int,
        unblocking: int,
        effort: int,
        alignment: int,
    ) -> float:
        """
        Calculate priority score for a task.

        Args:
            urgency: 1-5 (1=no deadline, 5=overdue)
            impact: 1-5 (1=trivial, 5=critical business impact)
            unblocking: 1-5 (1=standalone, 5=blocks many downstream tasks)
            effort: 1-5 (1=trivial, 5=massive effort)
            alignment: 1-5 (1=tangential, 5=core strategic priority)

        Returns:
            float: priority score (higher = do first)

        The effort factor is inverted: high effort lowers the score,
        biasing toward quick wins when other factors are equal.
        """
        # Clamp all inputs to 1-5
        urgency = max(1, min(5, urgency))
        impact = max(1, min(5, impact))
        unblocking = max(1, min(5, unblocking))
        effort = max(1, min(5, effort))
        alignment = max(1, min(5, alignment))

        # Invert effort: effort of 1 -> multiplier of 5, effort of 5 -> multiplier of 1
        effort_inverted = 6 - effort

        score = (
            (urgency * self.WEIGHTS["urgency"])
            * (impact * self.WEIGHTS["impact"])
            * (unblocking * self.WEIGHTS["unblocking"])
            * (effort_inverted * self.WEIGHTS["effort"])
            * (alignment * self.WEIGHTS["alignment"])
        )

        return round(score, 1)

    def rank_tasks(self, tasks: list[ImpliedTask]) -> list[ImpliedTask]:
        """
        Sort tasks by priority score, highest first.

        Tasks without scores get scored using defaults
        (medium urgency, medium impact, standalone, medium effort,
        medium alignment).
        """
        for task in tasks:
            if task.priority_score == 0.0:
                task.priority_score = self.score_task(
                    urgency=task.urgency.value,
                    impact=3,
                    unblocking=len(task.blocking) + 1,
                    effort=3,
                    alignment=3,
                )

        return sorted(tasks, key=lambda t: t.priority_score, reverse=True)

    def explain_score(
        self,
        urgency: int,
        impact: int,
        unblocking: int,
        effort: int,
        alignment: int,
    ) -> str:
        """
        Generate human-readable explanation of why a task scored as it did.

        Useful for debugging prioritization and building user trust.
        """
        score = self.score_task(urgency, impact, unblocking, effort, alignment)

        factors = []
        if urgency >= 4:
            factors.append("time-critical")
        if impact >= 4:
            factors.append("high business impact")
        if unblocking >= 3:
            factors.append("unblocks downstream work")
        if effort <= 2:
            factors.append("quick win")
        if alignment >= 4:
            factors.append("strategically aligned")

        if urgency <= 2 and impact <= 2:
            factors.append("low urgency and low impact -- consider deferring")

        explanation = f"Score: {score:.1f} -- "
        if factors:
            explanation += ", ".join(factors)
        else:
            explanation += "medium priority across all dimensions"

        return explanation


# ── Gap Detection Engine ──────────────────────────────

class GapDetector:
    """
    Detects knowledge gaps by comparing what IS known vs what SHOULD be known.

    For each project domain, defines expected knowledge areas.
    Compares against the context index to find gaps.
    """

    # Generic expected knowledge areas for business projects
    EXPECTED_AREAS: dict[str, list[str]] = {
        "market": [
            "target market definition",
            "market size / TAM",
            "competitor landscape",
            "customer segments",
            "pricing benchmarks",
        ],
        "financial": [
            "revenue model",
            "cost structure",
            "break-even analysis",
            "funding requirements",
            "financial projections (12-36 months)",
        ],
        "legal_regulatory": [
            "required permits/licenses",
            "regulatory compliance status",
            "legal entity structure",
            "key contracts/agreements",
            "insurance requirements",
        ],
        "operations": [
            "team structure / key roles",
            "technology stack",
            "supplier/vendor relationships",
            "operational workflow",
            "quality assurance process",
        ],
        "strategy": [
            "value proposition",
            "competitive advantage / moat",
            "go-to-market strategy",
            "growth strategy",
            "risk assessment",
        ],
    }

    def detect_gaps(
        self,
        index: ContextIndex,
        domain_focus: Optional[list[str]] = None,
    ) -> list[KnowledgeGap]:
        """
        Compare covered areas against expected areas.

        Returns list of gaps sorted by severity.
        """
        gaps = []
        domains = domain_focus or list(self.EXPECTED_AREAS.keys())

        covered_lower = {a.lower() for a in index.coverage_areas}

        for domain in domains:
            expected = self.EXPECTED_AREAS.get(domain, [])
            for area in expected:
                # Check if any covered area matches (fuzzy)
                is_covered = any(
                    self._fuzzy_match(area, covered)
                    for covered in covered_lower
                )
                if not is_covered:
                    gaps.append(KnowledgeGap(
                        description=f"Missing: {area}",
                        gap_type=GapType.MISSING_DATA,
                        severity=RiskLevel.MODERATE,
                        expected_source=f"Expected in {domain} documentation",
                    ))

        return sorted(gaps, key=lambda g: self._severity_rank(g.severity), reverse=True)

    def detect_contradictions(
        self,
        extractions: list[DocumentExtraction],
    ) -> list[KnowledgeGap]:
        """
        Find contradictions across documents.

        Compares facts from different sources. When two documents
        state conflicting information about the same entity,
        flag it as a contradiction gap.
        """
        gaps = []
        # Group facts by category
        facts_by_category: dict[str, list[ExtractedFact]] = {}
        for extraction in extractions:
            for fact in extraction.key_facts:
                category = fact.category or "general"
                if category not in facts_by_category:
                    facts_by_category[category] = []
                facts_by_category[category].append(fact)

        # In production, the LLM compares facts within each category
        # to detect contradictions. Here we define the structure.
        return gaps

    def detect_outdated(
        self,
        extractions: list[DocumentExtraction],
        threshold_days: int = 180,
    ) -> list[KnowledgeGap]:
        """
        Flag information older than threshold.

        For dynamic domains (market data, regulatory status),
        old information may be actively misleading.
        """
        gaps = []
        now = datetime.now()

        for extraction in extractions:
            if extraction.metadata.processed_at:
                try:
                    processed = datetime.fromisoformat(extraction.metadata.processed_at)
                    age_days = (now - processed).days
                    if age_days > threshold_days:
                        gaps.append(KnowledgeGap(
                            description=(
                                f"Outdated: {extraction.metadata.filename} "
                                f"({age_days} days old)"
                            ),
                            gap_type=GapType.OUTDATED,
                            severity=RiskLevel.LOW,
                            discovered_in=extraction.metadata.filepath,
                            resolution_action="Re-verify or update with current data",
                        ))
                except (ValueError, TypeError):
                    pass

        return gaps

    def _fuzzy_match(self, expected: str, covered: str) -> bool:
        """Simple fuzzy matching -- checks if key terms overlap."""
        expected_terms = set(expected.lower().split())
        covered_terms = set(covered.lower().split())
        overlap = expected_terms & covered_terms
        return len(overlap) >= max(1, len(expected_terms) // 2)

    def _severity_rank(self, level: RiskLevel) -> int:
        ranks = {
            RiskLevel.CRITICAL: 4,
            RiskLevel.HIGH: 3,
            RiskLevel.MODERATE: 2,
            RiskLevel.LOW: 1,
            RiskLevel.UNKNOWN: 0,
        }
        return ranks.get(level, 0)


# ── Strategic Lens Framework ──────────────────────────

class StrategicLensEngine:
    """
    Applies three strategic lenses to project knowledge.

    Each lens simulates a different expert perspective:
    1. Industry Expert -- best practices, benchmarks, what leaders do
    2. Red Team / Contrarian -- what could go wrong, adversarial scenarios
    3. Pattern Matcher -- historical analogies, common failure patterns

    The combination surfaces blind spots that no single perspective catches.
    """

    LENS_PROMPTS: dict[LensType, str] = {
        LensType.INDUSTRY_EXPERT: """
You are an industry expert reviewing this project's knowledge base.

PROJECT CONTEXT:
{context_summary}

YOUR LENS:
Apply deep industry knowledge to assess this project:
1. How does this compare to industry best practices?
2. What benchmarks should they be tracking?
3. What do successful players in this space do differently?
4. What industry-specific risks are they not accounting for?
5. What partnerships or resources are standard but missing here?

FLAG:
- Gaps vs industry standard
- Unrealistic assumptions given market norms
- Missing operational elements that competitors have
- Pricing/positioning misalignment with market reality
""",

        LensType.RED_TEAM: """
You are a red team analyst. Your job is to find everything that could go wrong.

PROJECT CONTEXT:
{context_summary}

YOUR LENS:
Think adversarially:
1. What are the single points of failure?
2. What happens if the key assumption is wrong?
3. What's the worst realistic scenario in 6 months?
4. Where is the team most vulnerable to external shocks?
5. What would a hostile competitor do to undermine this?
6. What regulatory changes could invalidate the plan?

FLAG:
- Unmitigated risks
- Dependencies on single entities (people, partners, suppliers)
- Assumptions treated as facts
- Missing contingency plans
- Optimism bias in projections
""",

        LensType.PATTERN_MATCHER: """
You are a pattern matcher. Compare this project to historical analogies.

PROJECT CONTEXT:
{context_summary}

YOUR LENS:
Look for recurring patterns:
1. What similar projects/companies have you seen before?
2. What were the common failure modes in analogous situations?
3. What were the unexpected success factors?
4. What phase is this project in, and what typically goes wrong at this phase?
5. Are there signs of common traps?
   - Premature scaling
   - Feature creep
   - Founder burnout
   - Market timing mismatch
   - Over-engineering vs under-engineering

FLAG:
- Pattern matches to known failure modes
- Signs of phase-typical mistakes
- Opportunities from analogous success stories
- Behavioral patterns that predict outcomes
""",
    }

    def analyze(
        self,
        lens: LensType,
        context_summary: str,
    ) -> LensAnalysis:
        """
        Run a single strategic lens analysis.

        In production, this sends the lens prompt to the LLM
        with the project context. Here we define the structure.
        """
        return LensAnalysis(lens=lens)

    def run_all_lenses(self, context_summary: str) -> list[LensAnalysis]:
        """Run all three lenses and combine results."""
        return [self.analyze(lens, context_summary) for lens in LensType]

    def build_lens_prompt(self, lens: LensType, context_summary: str) -> str:
        """Build the prompt for a specific lens."""
        template = self.LENS_PROMPTS[lens]
        return template.format(context_summary=context_summary)


# ── Layer 2: Strategic Enrichment ─────────────────────

class StrategicEnrichment:
    """
    Layer 2 processing: adds strategic intelligence on top of
    raw fact extraction.

    Takes Document extraction (Layer 1 output) and produces:
    - Contradictions with existing knowledge
    - Risk flags
    - Blind spots (what's NOT mentioned but should be)
    - Implied tasks
    """

    def enrich(
        self,
        extraction: DocumentExtraction,
        existing_index: ContextIndex,
    ) -> dict:
        """
        Apply Layer 2 enrichment to a document extraction.

        Returns dict with enrichment results.
        """
        return {
            "contradictions": self._detect_local_contradictions(extraction, existing_index),
            "risk_flags": self._assess_risks(extraction),
            "blind_spots": self._identify_blind_spots(extraction),
            "implied_tasks": self._generate_implied_tasks(extraction),
        }

    def _detect_local_contradictions(
        self,
        extraction: DocumentExtraction,
        index: ContextIndex,
    ) -> list[str]:
        """
        Check new extraction against existing knowledge for contradictions.

        In production, the LLM compares key facts against the
        existing context index and flags discrepancies.
        """
        return []

    def _assess_risks(self, extraction: DocumentExtraction) -> list[RiskFlag]:
        """
        Assess risks from document content.

        Looks for:
        - Deadlines without clear ownership
        - Financial commitments without confirmed funding
        - Regulatory requirements without compliance evidence
        - Dependencies on entities not yet confirmed
        """
        risks = []

        # Check for deadlines without clear ownership
        for deadline in extraction.deadlines:
            if not deadline.dependencies:
                risks.append(RiskFlag(
                    description=f"Deadline '{deadline.description}' has no clear dependencies/ownership",
                    risk_level=RiskLevel.MODERATE,
                    category="operational",
                    source=extraction.metadata.filepath,
                ))

        # Check for open questions that might be risks
        for question in extraction.open_questions:
            q_lower = question.lower()
            risk_signals = ["legal", "compliance", "permit", "approval", "funding", "deadline"]
            if any(signal in q_lower for signal in risk_signals):
                risks.append(RiskFlag(
                    description=f"Unresolved question with risk implications: {question}",
                    risk_level=RiskLevel.MODERATE,
                    category="unknown",
                    source=extraction.metadata.filepath,
                ))

        return risks

    def _identify_blind_spots(self, extraction: DocumentExtraction) -> list[str]:
        """
        Identify what's NOT mentioned but should be.

        Based on document type, certain information is expected.
        If a financial document has revenue projections but no
        cost structure, that's a blind spot.
        """
        blind_spots = []
        doc_type = extraction.metadata.doc_type

        expected_by_type: dict[DocumentType, list[str]] = {
            DocumentType.FINANCIAL: ["cost structure", "cash flow", "break-even"],
            DocumentType.PROPOSAL: ["timeline", "deliverables", "pricing", "risks"],
            DocumentType.REGULATORY: ["compliance timeline", "renewal dates", "penalties"],
            DocumentType.PLANNING: ["milestones", "dependencies", "resource allocation"],
        }

        expected = expected_by_type.get(doc_type, [])
        fact_text = " ".join(f.fact.lower() for f in extraction.key_facts)

        for item in expected:
            if item not in fact_text:
                blind_spots.append(
                    f"[{doc_type.value}] Expected but not found: {item}"
                )

        return blind_spots

    def _generate_implied_tasks(self, extraction: DocumentExtraction) -> list[ImpliedTask]:
        """
        Generate tasks implied by document analysis.

        Sources of implied tasks:
        - Open questions that need answers
        - Deadlines that need preparation
        - Decisions that need follow-up actions
        - Connections to other documents that need review
        """
        tasks = []

        # Open questions -> research/clarification tasks
        for question in extraction.open_questions:
            tasks.append(ImpliedTask(
                description=f"Resolve: {question}",
                source=TaskSource.DOCUMENT_ANALYSIS,
                generated_from=extraction.metadata.filepath,
                rationale="Open question found during document analysis",
            ))

        # Deadlines -> preparation tasks
        for deadline in extraction.deadlines:
            tasks.append(ImpliedTask(
                description=f"Prepare for: {deadline.description} (due {deadline.date})",
                source=TaskSource.DEADLINE_DERIVED,
                urgency=self._deadline_to_urgency(deadline.date),
                generated_from=extraction.metadata.filepath,
                rationale=f"Deadline approaching: {deadline.date}",
            ))

        # Connections -> review tasks
        for connection in extraction.connections:
            tasks.append(ImpliedTask(
                description=f"Review connected document: {connection}",
                source=TaskSource.DOCUMENT_ANALYSIS,
                generated_from=extraction.metadata.filepath,
                rationale="Cross-reference identified during intake",
            ))

        return tasks

    def _deadline_to_urgency(self, date_str: str) -> Urgency:
        """Convert a deadline date string to urgency level."""
        try:
            deadline = datetime.strptime(date_str, "%Y-%m-%d")
            days_until = (deadline - datetime.now()).days
            if days_until < 0:
                return Urgency.OVERDUE
            elif days_until == 0:
                return Urgency.TODAY
            elif days_until <= 7:
                return Urgency.THIS_WEEK
            elif days_until <= 14:
                return Urgency.NEXT_WEEK
            else:
                return Urgency.NO_DEADLINE
        except (ValueError, TypeError):
            return Urgency.NO_DEADLINE


# ── Command Orchestrator ──────────────────────────────

class ProjectManager:
    """
    Orchestrates the 5 PM commands.

    Commands:
      intake -- scan, process, index
      next   -- prioritize next action
      gaps   -- detect knowledge gaps
      lens   -- strategic analysis
      status -- full cycle
    """

    def __init__(self, project_dir: str):
        self.project_dir = project_dir
        self.processor = DocumentProcessor()
        self.prioritizer = PrioritizationEngine()
        self.gap_detector = GapDetector()
        self.lens_engine = StrategicLensEngine()
        self.enrichment = StrategicEnrichment()
        self.index = ContextIndex(project_name=Path(project_dir).name)

    def intake(self) -> dict:
        """
        Command: intake

        1. Scan project directory for new/changed files
        2. Classify each file
        3. Extract structured data
        4. Apply Layer 2 enrichment
        5. Update context index

        Returns summary of what was processed.
        """
        files = self.processor.scan_directory(self.project_dir)
        processed_paths = {d.filepath for d in self.index.documents_processed}
        new_files = [f for f in files if f not in processed_paths]

        extractions = []
        for filepath in new_files:
            extraction = self.processor.extract(filepath)
            enriched = self.enrichment.enrich(extraction, self.index)
            extractions.append((extraction, enriched))
            self.index.documents_processed.append(extraction.metadata)

        self.index.last_updated = datetime.now().isoformat()

        return {
            "total_files_found": len(files),
            "new_files_processed": len(new_files),
            "extractions": len(extractions),
        }

    def next(self, tasks: Optional[list[ImpliedTask]] = None) -> list[ImpliedTask]:
        """
        Command: next

        Prioritize all implied tasks and return top 3.
        Uses the weighted scoring formula.
        """
        if tasks is None:
            tasks = []

        ranked = self.prioritizer.rank_tasks(tasks)
        top_3 = ranked[:3]

        for task in top_3:
            explanation = self.prioritizer.explain_score(
                urgency=task.urgency.value,
                impact=3,
                unblocking=len(task.blocking) + 1,
                effort=3,
                alignment=3,
            )
            task.rationale = explanation

        return top_3

    def gaps(self, extractions: Optional[list[DocumentExtraction]] = None) -> list[KnowledgeGap]:
        """
        Command: gaps

        Detect knowledge gaps by comparing covered vs expected areas.
        """
        gaps = self.gap_detector.detect_gaps(self.index)

        if extractions:
            gaps.extend(self.gap_detector.detect_contradictions(extractions))
            gaps.extend(self.gap_detector.detect_outdated(extractions))

        return gaps

    def lens(self, context_summary: str) -> list[LensAnalysis]:
        """
        Command: lens

        Run all three strategic lenses on the project knowledge.
        """
        return self.lens_engine.run_all_lenses(context_summary)

    def status(self) -> dict:
        """
        Command: status

        Full cycle: intake -> gaps -> lens -> next.
        Returns comprehensive project intelligence.
        """
        # Step 1: Intake
        intake_result = self.intake()

        # Step 2: Gap detection
        gaps = self.gaps()

        # Step 3: Generate implied tasks from gaps
        gap_tasks = [
            ImpliedTask(
                description=f"Fill gap: {gap.description}",
                source=TaskSource.GAP_DETECTION,
                urgency=Urgency.THIS_WEEK if gap.severity in (RiskLevel.CRITICAL, RiskLevel.HIGH)
                    else Urgency.NO_DEADLINE,
                rationale=gap.resolution_action or "Knowledge gap detected",
            )
            for gap in gaps[:10]  # Cap at 10 to avoid overwhelm
        ]

        # Step 4: Lens analysis
        context_summary = self._build_context_summary()
        lens_results = self.lens(context_summary)

        # Step 5: Prioritize
        next_actions = self.next(gap_tasks)

        return {
            "intake": intake_result,
            "gaps_found": len(gaps),
            "top_gaps": gaps[:5],
            "lens_analyses": len(lens_results),
            "next_actions": next_actions,
            "index_summary": {
                "documents": len(self.index.documents_processed),
                "last_updated": self.index.last_updated,
            },
        }

    def _build_context_summary(self) -> str:
        """Build a text summary of the current context index for lens analysis."""
        lines = [
            f"Project: {self.index.project_name}",
            f"Documents processed: {len(self.index.documents_processed)}",
            f"Coverage: {', '.join(self.index.coverage_areas) or 'unknown'}",
            f"Known gaps: {self.index.total_gaps}",
            f"Active deadlines: {self.index.total_deadlines}",
            f"Open decisions: {self.index.total_decisions}",
        ]
        return "\n".join(lines)


# ── Index Renderer ────────────────────────────────────

class IndexRenderer:
    """Renders context index and gap analysis as markdown."""

    def render_index(self, index: ContextIndex) -> str:
        """Render CONTEXT_INDEX.md"""
        lines = [
            f"# Context Index: {index.project_name}",
            f"*Last updated: {index.last_updated}*",
            "",
            "## Documents Processed",
            "",
            "| File | Type | Format | Processed |",
            "|------|------|--------|-----------|",
        ]

        for doc in index.documents_processed:
            lines.append(
                f"| {doc.filename} | {doc.doc_type.value} "
                f"| {doc.format.value} | {doc.processed_at[:10]} |"
            )

        lines.extend([
            "",
            f"## Coverage",
            "",
        ])
        for area in index.coverage_areas:
            lines.append(f"- {area}")

        lines.extend([
            "",
            "## Statistics",
            "",
            f"- Facts extracted: {index.total_facts}",
            f"- Decisions tracked: {index.total_decisions}",
            f"- Deadlines tracked: {index.total_deadlines}",
            f"- Gaps identified: {index.total_gaps}",
        ])

        return "\n".join(lines)

    def render_gaps(self, gaps: list[KnowledgeGap]) -> str:
        """Render GAPS.md"""
        lines = [
            "# Knowledge Gaps",
            f"*{len(gaps)} gaps detected*",
            "",
        ]

        by_severity: dict[str, list[KnowledgeGap]] = {}
        for gap in gaps:
            key = gap.severity.value
            if key not in by_severity:
                by_severity[key] = []
            by_severity[key].append(gap)

        for severity in ["critical", "high", "moderate", "low", "unknown"]:
            group = by_severity.get(severity, [])
            if group:
                lines.append(f"## {severity.upper()}")
                lines.append("")
                for gap in group:
                    lines.append(f"- [{gap.gap_type.value}] {gap.description}")
                    if gap.resolution_action:
                        lines.append(f"  - Action: {gap.resolution_action}")
                lines.append("")

        return "\n".join(lines)


# ── Entry Point ───────────────────────────────────────

def run_pm(command: str, project_dir: str = "."):
    """
    Execute a PM command.

    In production, this is invoked by the AI orchestrator (Claude Code)
    which handles actual file reading and LLM-based extraction.
    This module provides the structure, scoring, and orchestration logic.

    Args:
        command: one of intake, next, gaps, lens, status
        project_dir: path to project directory
    """
    pm = ProjectManager(project_dir)

    if command == "intake":
        result = pm.intake()
        print(f"Intake complete: {result['new_files_processed']} new files processed")
        print(f"Total files in project: {result['total_files_found']}")

    elif command == "next":
        tasks = pm.next()
        print("Top 3 next actions:")
        for i, task in enumerate(tasks, 1):
            print(f"  {i}. {task.description} (score: {task.priority_score})")

    elif command == "gaps":
        gaps = pm.gaps()
        print(f"Knowledge gaps detected: {len(gaps)}")
        for gap in gaps[:5]:
            print(f"  [{gap.severity.value}] {gap.description}")

    elif command == "lens":
        context = pm._build_context_summary()
        analyses = pm.lens(context)
        print(f"Lens analyses completed: {len(analyses)}")
        for analysis in analyses:
            print(f"  - {analysis.lens.value}: {len(analysis.observations)} observations")

    elif command == "status":
        result = pm.status()
        print(f"Status cycle complete:")
        print(f"  Documents: {result['index_summary']['documents']}")
        print(f"  Gaps: {result['gaps_found']}")
        print(f"  Next actions: {len(result['next_actions'])}")

    else:
        print(f"Unknown command: {command}")
        print("Available: intake, next, gaps, lens, status")


if __name__ == "__main__":
    import sys
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    directory = sys.argv[2] if len(sys.argv) > 2 else "."
    run_pm(cmd, directory)
