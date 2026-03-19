"""
PYOS Project Manager Agent
Agentic PM with two-layer intelligence: technical knowledge management
+ strategic analysis.

Architecture:
  Layer 1 (Technical):  scan -> index -> extract -> track state
  Layer 2 (Strategic):  contradictions -> industry lens -> blind spots -> risks

Commands:
  intake  -- Scan project directory, process new files, update knowledge index
  next    -- Prioritize next action with full context
  gaps    -- Detect knowledge gaps and unverified assumptions
  lens    -- Multi-perspective strategic analysis (3 lenses)
  status  -- Full cycle: intake -> gaps -> lens -> next
"""

import os
import json
from datetime import datetime
from dataclasses import dataclass, field
from typing import Optional
from enum import Enum
from pathlib import Path


# ── Types ──────────────────────────────────────────────

class FileType(Enum):
    PRESENTATION = "presentation"
    REGULATORY = "regulatory"
    FINANCIAL = "financial"
    PROPOSAL = "proposal"
    COMMUNICATIONS = "communications"
    NOTES = "notes"
    MARKETING = "marketing"
    RESEARCH = "research"
    TECHNICAL = "technical"
    UNKNOWN = "unknown"


class GapPriority(Enum):
    CRITICAL = "critical"     # Blocks roadmap items
    IMPORTANT = "important"   # Reduces risk
    NICE_TO_KNOW = "nice_to_know"


class RoadmapItemSource(Enum):
    EXPLICIT = "explicit"     # From user or documents
    IMPLIED = "implied"       # Inferred by PM agent -- needs user review


@dataclass
class ProjectFile:
    """Metadata for a processed file in the project."""
    path: str
    filename: str
    file_type: FileType = FileType.UNKNOWN
    processed_date: str = ""
    key_facts: list = field(default_factory=list)
    people_mentioned: list = field(default_factory=list)
    decisions: list = field(default_factory=list)
    deadlines: list = field(default_factory=list)
    open_questions: list = field(default_factory=list)
    connections: list = field(default_factory=list)
    # Layer 2
    contradictions: list = field(default_factory=list)
    blind_spots: list = field(default_factory=list)
    risk_flags: list = field(default_factory=list)


@dataclass
class KnowledgeGap:
    """A gap in the project's knowledge base."""
    description: str
    priority: GapPriority = GapPriority.NICE_TO_KNOW
    blocks: list = field(default_factory=list)  # Roadmap items this blocks
    risk: str = ""  # What could go wrong
    action: str = ""  # How to fill this gap


@dataclass
class RoadmapItem:
    """A task or milestone on the project roadmap."""
    title: str
    source: RoadmapItemSource = RoadmapItemSource.EXPLICIT
    priority: str = "medium"
    status: str = "open"  # open, in_progress, done, blocked
    blocked_by: list = field(default_factory=list)
    unblocks: list = field(default_factory=list)
    effort_estimate: str = ""
    deadline: str = ""
    notes: str = ""


@dataclass
class ProjectState:
    """Complete state of a project's knowledge base."""
    name: str
    path: str
    files: list = field(default_factory=list)
    gaps: list = field(default_factory=list)
    roadmap: list = field(default_factory=list)
    domain_context: dict = field(default_factory=dict)
    last_intake: str = ""


# ── Context Index Manager ──────────────────────────────

class ContextIndex:
    """
    Manages the CONTEXT_INDEX.md file -- the source of truth
    for what has been processed in a project.

    Format:
    | File | Type | Processed | Key Facts | Connections |
    """

    def __init__(self, project_path: str):
        self.project_path = project_path
        self.index_path = os.path.join(project_path, "CONTEXT_INDEX.md")

    def load(self) -> list[ProjectFile]:
        """Load existing index entries."""
        if not os.path.exists(self.index_path):
            return []

        entries = []
        with open(self.index_path) as f:
            content = f.read()

        # Parse markdown table rows
        for line in content.split("\n"):
            if line.startswith("| ") and not line.startswith("| File") and not line.startswith("|--"):
                parts = [p.strip() for p in line.split("|")[1:-1]]
                if len(parts) >= 3:
                    entries.append(ProjectFile(
                        path=parts[0],
                        filename=os.path.basename(parts[0]),
                        file_type=FileType(parts[1]) if parts[1] in [e.value for e in FileType] else FileType.UNKNOWN,
                        processed_date=parts[2] if len(parts) > 2 else "",
                    ))

        return entries

    def get_processed_paths(self) -> set[str]:
        """Return set of already-processed file paths."""
        entries = self.load()
        return {e.path for e in entries}

    def save(self, entries: list[ProjectFile]):
        """Write the index to disk."""
        lines = [
            "# Context Index",
            "",
            f"*Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M')}*",
            "",
            "| File | Type | Processed | Key Facts | Connections |",
            "|------|------|-----------|-----------|-------------|",
        ]

        for entry in entries:
            facts_str = "; ".join(entry.key_facts[:3]) if entry.key_facts else "-"
            conn_str = "; ".join(entry.connections[:3]) if entry.connections else "-"
            lines.append(
                f"| {entry.path} | {entry.file_type.value} | "
                f"{entry.processed_date} | {facts_str} | {conn_str} |"
            )

        lines.append("")
        with open(self.index_path, "w") as f:
            f.write("\n".join(lines))


# ── File Processor ─────────────────────────────────────

class FileProcessor:
    """
    Processes project files and extracts structured data.

    Layer 1: Technical extraction (facts, people, decisions, deadlines)
    Layer 2: Strategic enrichment (contradictions, blind spots, risks)

    In production, the LLM handles the actual extraction.
    This class defines the processing pipeline and data structures.
    """

    SUPPORTED_EXTENSIONS = {
        ".pdf": "pdf",
        ".md": "markdown",
        ".txt": "text",
        ".html": "html",
        ".htm": "html",
        ".docx": "docx",
        ".xlsx": "spreadsheet",
        ".csv": "data",
    }

    def classify_file(self, filename: str, content: str = "") -> FileType:
        """
        Classify a file based on name patterns and content.

        In production, the LLM reads the content and classifies.
        Here we show heuristic-based classification as fallback.
        """
        lower = filename.lower()

        patterns = {
            FileType.FINANCIAL: ["budget", "financial", "revenue", "p&l", "cashflow", "invoice"],
            FileType.REGULATORY: ["regulation", "compliance", "license", "legal", "permit"],
            FileType.PRESENTATION: ["deck", "pitch", "presentation", "slides"],
            FileType.PROPOSAL: ["proposal", "offer", "quotation", "bid"],
            FileType.MARKETING: ["marketing", "brand", "campaign", "social"],
            FileType.RESEARCH: ["research", "analysis", "report", "study"],
            FileType.COMMUNICATIONS: ["email", "letter", "memo", "minutes"],
            FileType.TECHNICAL: ["spec", "architecture", "design", "api"],
        }

        for file_type, keywords in patterns.items():
            if any(kw in lower for kw in keywords):
                return file_type

        return FileType.UNKNOWN

    def extract_layer_1(self, filepath: str, content: str) -> ProjectFile:
        """
        Layer 1: Technical extraction.

        Extracts:
        - File type classification
        - Key facts (5-10 bullet points)
        - People mentioned + roles
        - Decisions/commitments
        - Deadlines
        - Open questions
        - Connections to other documents

        In production, this is done by the LLM reading the file content.
        """
        filename = os.path.basename(filepath)
        file_type = self.classify_file(filename, content)

        return ProjectFile(
            path=filepath,
            filename=filename,
            file_type=file_type,
            processed_date=datetime.now().strftime("%Y-%m-%d"),
        )

    def enrich_layer_2(
        self, file_entry: ProjectFile, domain_context: dict, existing_index: list[ProjectFile]
    ) -> ProjectFile:
        """
        Layer 2: Strategic enrichment.

        Checks:
        - Contradictions with other documents in the index
        - Industry best practice gaps (from domain context)
        - Blind spots (what's NOT mentioned but should be)
        - Risk flags (regulatory, financial, operational)

        In production, the LLM cross-references the new file against
        the domain context and existing knowledge base.
        """
        # The LLM performs this analysis in production.
        # Key patterns it looks for:

        # 1. Contradictions: compare key facts with existing index entries
        # 2. Industry lens: what would a domain expert notice?
        # 3. Blind spots: standard sections/topics missing?
        # 4. Risk flags: regulatory compliance, financial exposure, etc.

        return file_entry


# ── Scoring Engine ─────────────────────────────────────

class PrioritizationEngine:
    """
    Scores roadmap items for the /next command.

    Factors:
    - Urgency (deadline pressure, blocking others)
    - Impact (moves project forward significantly)
    - Unblocking power (how many other items does this unblock)
    - Effort (inverse -- quick wins score higher for momentum)
    - Strategic alignment (matches domain context priorities)
    """

    def score(self, item: RoadmapItem, project_state: ProjectState) -> float:
        """Calculate priority score for a roadmap item."""
        urgency = self._score_urgency(item)
        impact = self._score_impact(item)
        unblocking = self._score_unblocking(item, project_state)
        effort_inverse = self._score_effort_inverse(item)
        alignment = self._score_alignment(item, project_state)

        return urgency * 0.3 + impact * 0.25 + unblocking * 0.2 + effort_inverse * 0.1 + alignment * 0.15

    def _score_urgency(self, item: RoadmapItem) -> float:
        """Score based on deadline pressure."""
        if not item.deadline:
            return 0.2

        try:
            deadline = datetime.strptime(item.deadline, "%Y-%m-%d")
            days_until = (deadline - datetime.now()).days

            if days_until < 0:
                return 1.0  # Overdue
            elif days_until == 0:
                return 0.9  # Today
            elif days_until <= 7:
                return 0.7  # This week
            elif days_until <= 14:
                return 0.5  # Next week
            else:
                return 0.3
        except ValueError:
            return 0.2

    def _score_impact(self, item: RoadmapItem) -> float:
        """Score based on declared priority."""
        priority_scores = {"critical": 1.0, "high": 0.8, "medium": 0.5, "low": 0.2}
        return priority_scores.get(item.priority, 0.3)

    def _score_unblocking(self, item: RoadmapItem, state: ProjectState) -> float:
        """Score based on how many other items this unblocks."""
        if not item.unblocks:
            return 0.2

        count = len(item.unblocks)
        if count >= 3:
            return 1.0
        elif count >= 2:
            return 0.7
        else:
            return 0.5

    def _score_effort_inverse(self, item: RoadmapItem) -> float:
        """Quick wins score higher (for momentum)."""
        effort_scores = {
            "5min": 1.0, "15min": 0.8, "30min": 0.6,
            "1h": 0.4, "2h": 0.3, "4h+": 0.1,
        }
        return effort_scores.get(item.effort_estimate, 0.5)

    def _score_alignment(self, item: RoadmapItem, state: ProjectState) -> float:
        """Score based on strategic alignment with domain context."""
        # In production, the LLM evaluates alignment
        return 0.5


# ── Lens Analysis ──────────────────────────────────────

class LensAnalyzer:
    """
    Multi-perspective strategic analysis.

    Three lenses:
    1. Industry Expert -- "What would the best consultant say?"
    2. Red Team -- "What can go wrong? What assumptions are unchecked?"
    3. Pattern Matcher -- "What personal patterns are active in this project?"
    """

    def expert_lens(self, state: ProjectState) -> list[str]:
        """
        Lens 1: Industry expert perspective.

        Reads all project context and asks:
        - What is being done right?
        - What is being done wrong?
        - What is being missed entirely?
        - How does this compare to industry best practices?

        In production, the LLM performs this analysis using
        the domain context and full project knowledge base.
        """
        return []

    def red_team_lens(self, state: ProjectState) -> list[str]:
        """
        Lens 2: Red team / contrarian perspective.

        Asks:
        - What can go wrong?
        - What assumptions are not verified?
        - Where is there groupthink?
        - What is everyone ignoring?
        - Worst case scenario?
        """
        return []

    def pattern_lens(self, state: ProjectState, coaching_log: str = "") -> list[str]:
        """
        Lens 3: Personal pattern matcher.

        Cross-references project activity with personal patterns:
        - What is being avoided?
        - Where is the comfort zone?
        - Where is energy leaking?
        - What would a breakthrough look like?

        This is the most distinctive feature of PYOS -- integrating
        personal behavioral data into project management.
        """
        return []


# ── Gap Detector ───────────────────────────────────────

class GapDetector:
    """
    Detects knowledge gaps in a project's information base.

    Process:
    1. Map what's covered (from CONTEXT_INDEX)
    2. Map what's expected (from domain context + roadmap needs)
    3. Diff = gaps
    4. Prioritize: gaps that BLOCK roadmap > nice-to-know
    5. Layer 2: unchecked assumptions, unresearched risks
    """

    def detect(self, state: ProjectState) -> list[KnowledgeGap]:
        """
        Detect gaps between covered knowledge and required knowledge.

        Returns prioritized list of gaps with suggested actions.
        """
        gaps = []

        # 1. Check roadmap items for required knowledge
        for item in state.roadmap:
            if item.status == "blocked":
                for blocker in item.blocked_by:
                    gaps.append(KnowledgeGap(
                        description=f"Missing information to unblock: {item.title}",
                        priority=GapPriority.CRITICAL,
                        blocks=[item.title],
                        action=f"Research: {blocker}",
                    ))

        # 2. Check domain context for expected documents
        expected = state.domain_context.get("expected_documents", [])
        covered = {f.file_type.value for f in state.files}
        for doc_type in expected:
            if doc_type not in covered:
                gaps.append(KnowledgeGap(
                    description=f"No {doc_type} document in project",
                    priority=GapPriority.IMPORTANT,
                    risk=f"Missing {doc_type} analysis could lead to blind spots",
                ))

        # 3. Check for unchecked assumptions
        # In production, the LLM reads all documents and infers
        # implicit assumptions that haven't been verified

        return sorted(gaps, key=lambda g: list(GapPriority).index(g.priority))


# ── Intake Pipeline ────────────────────────────────────

class IntakePipeline:
    """
    Full intake process: scan -> process -> enrich -> update state.

    This is the primary entry point for the /pm intake command.
    """

    def __init__(self, project_path: str):
        self.project_path = project_path
        self.index = ContextIndex(project_path)
        self.processor = FileProcessor()

    def scan_new_files(self) -> list[str]:
        """Find files that haven't been processed yet."""
        processed = self.index.get_processed_paths()
        new_files = []

        for root, dirs, files in os.walk(self.project_path):
            # Skip hidden directories and common non-content dirs
            dirs[:] = [d for d in dirs if not d.startswith(".") and d not in {"node_modules", "__pycache__", ".git"}]

            for filename in files:
                ext = Path(filename).suffix.lower()
                if ext in FileProcessor.SUPPORTED_EXTENSIONS:
                    filepath = os.path.join(root, filename)
                    rel_path = os.path.relpath(filepath, self.project_path)
                    if rel_path not in processed:
                        new_files.append(filepath)

        return new_files

    def process_file(self, filepath: str, domain_context: dict, existing: list) -> ProjectFile:
        """Process a single file through both layers."""
        # Read content (with format-specific handling)
        content = self._read_file(filepath)

        # Layer 1: Technical extraction
        entry = self.processor.extract_layer_1(filepath, content)

        # Layer 2: Strategic enrichment
        entry = self.processor.enrich_layer_2(entry, domain_context, existing)

        return entry

    def _read_file(self, filepath: str) -> str:
        """Read file content with format-specific handling."""
        ext = Path(filepath).suffix.lower()

        if ext == ".pdf":
            # Use pymupdf for PDF extraction
            try:
                import fitz
                doc = fitz.open(filepath)
                return "".join(page.get_text() for page in doc)
            except ImportError:
                return "[PDF reading requires pymupdf]"

        elif ext in {".md", ".txt", ".csv"}:
            with open(filepath, encoding="utf-8", errors="ignore") as f:
                return f.read()

        elif ext in {".html", ".htm"}:
            with open(filepath, encoding="utf-8", errors="ignore") as f:
                content = f.read()
            # Strip HTML tags for text extraction
            import re
            return re.sub(r"<[^>]+>", "", content)

        return ""

    def run(self, domain_context: dict = None) -> dict:
        """
        Execute full intake pipeline.

        Returns:
            {
                "new_files": int,
                "processed": list[ProjectFile],
                "gaps_found": int,
                "roadmap_items_implied": int,
            }
        """
        domain_context = domain_context or {}
        existing = self.index.load()
        new_files = self.scan_new_files()

        processed = []
        for filepath in new_files:
            entry = self.process_file(filepath, domain_context, existing)
            processed.append(entry)

        # Update index
        all_entries = existing + processed
        self.index.save(all_entries)

        return {
            "new_files": len(new_files),
            "processed": processed,
            "gaps_found": 0,  # Populated by LLM analysis
            "roadmap_items_implied": 0,  # Populated by LLM analysis
        }


# ── Command Router ─────────────────────────────────────

def run_command(command: str, project_path: str, **kwargs):
    """
    Route /pm commands to the appropriate handler.

    Commands:
      intake  -> IntakePipeline.run()
      next    -> PrioritizationEngine.score() for all roadmap items
      gaps    -> GapDetector.detect()
      lens    -> LensAnalyzer (3 lenses)
      status  -> intake -> gaps -> lens -> next (full cycle)
    """
    if command == "intake":
        pipeline = IntakePipeline(project_path)
        result = pipeline.run(kwargs.get("domain_context", {}))
        print(f"Intake complete: {result['new_files']} new files processed")
        return result

    elif command == "next":
        # Load project state, score all items, return top recommendation
        engine = PrioritizationEngine()
        state = _load_project_state(project_path)
        scored = [(item, engine.score(item, state)) for item in state.roadmap if item.status == "open"]
        scored.sort(key=lambda x: -x[1])
        if scored:
            top = scored[0]
            print(f"THE THING: {top[0].title} (score: {top[1]:.2f})")
        return scored

    elif command == "gaps":
        state = _load_project_state(project_path)
        detector = GapDetector()
        gaps = detector.detect(state)
        print(f"Gaps detected: {len(gaps)} ({sum(1 for g in gaps if g.priority == GapPriority.CRITICAL)} critical)")
        return gaps

    elif command == "lens":
        state = _load_project_state(project_path)
        analyzer = LensAnalyzer()
        return {
            "expert": analyzer.expert_lens(state),
            "red_team": analyzer.red_team_lens(state),
            "pattern": analyzer.pattern_lens(state),
        }

    elif command == "status":
        # Full cycle
        intake_result = run_command("intake", project_path, **kwargs)
        gaps = run_command("gaps", project_path)
        lenses = run_command("lens", project_path)
        next_items = run_command("next", project_path)
        return {
            "intake": intake_result,
            "gaps": gaps,
            "lenses": lenses,
            "next": next_items,
        }

    else:
        print(f"Unknown command: {command}")
        print("Available: intake, next, gaps, lens, status")


def _load_project_state(project_path: str) -> ProjectState:
    """Load complete project state from disk."""
    index = ContextIndex(project_path)
    state = ProjectState(
        name=os.path.basename(project_path),
        path=project_path,
        files=index.load(),
    )

    # Load gaps, roadmap, domain context from their respective files
    # In production, these are parsed from markdown files in the project directory

    return state


# ── Entry Point ────────────────────────────────────────

if __name__ == "__main__":
    import sys
    if len(sys.argv) < 3:
        print("Usage: python project_manager.py <command> <project_path>")
        print("Commands: intake, next, gaps, lens, status")
        sys.exit(1)

    command = sys.argv[1]
    project_path = sys.argv[2]
    run_command(command, project_path)
