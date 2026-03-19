"""
PYOS Deep Research Pipeline
Multi-agent ensemble research with cross-reference triangulation,
convergence checking, and adversarial review.

Architecture:
  3 independent scouts (analytical, contrarian, pragmatic)
  --> triangulation engine
  --> convergence check (quality gate)
  --> synthesis + fact-check
  --> structured report with YAML frontmatter

This module defines the data structures and orchestration logic.
The actual agent execution happens through Claude Code's Agent tool,
but the pipeline structure, prompt templates, and scoring logic
are defined here.
"""

import os
import re
from datetime import datetime
from dataclasses import dataclass, field
from typing import Optional
from enum import Enum


# ── Types ──────────────────────────────────────────────

class Confidence(Enum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    UNKNOWN = "UNKNOWN"


class SourceTier(Enum):
    TIER_1 = 1  # Peer-reviewed, official docs, regulatory filings, raw data
    TIER_2 = 2  # Established media, industry reports, expert interviews
    TIER_3 = 3  # Blog posts, forums, Wikipedia, press releases


class ScoutStyle(Enum):
    ANALYTICAL = "analytical"
    CONTRARIAN = "contrarian"
    PRAGMATIC = "pragmatic"


class ConvergenceStatus(Enum):
    CONVERGED = "CONVERGED"        # 2+ scouts agree
    CONTESTED = "CONTESTED"        # Some support, some contradict
    SINGLE_SOURCE = "SINGLE_SOURCE"  # Only one scout found this


@dataclass
class Source:
    """A single source with metadata."""
    url: str
    title: str
    date: str = ""
    author: str = ""
    tier: SourceTier = SourceTier.TIER_3
    scout: str = ""  # Which scout found this


@dataclass
class Finding:
    """A single research finding with provenance."""
    claim: str
    confidence: Confidence = Confidence.UNKNOWN
    sources: list = field(default_factory=list)
    scout: str = ""
    contradicted_by: list = field(default_factory=list)
    notes: str = ""


@dataclass
class ScoutResult:
    """Results from a single scout agent."""
    style: ScoutStyle
    findings: list = field(default_factory=list)
    sources: list = field(default_factory=list)
    gaps_identified: list = field(default_factory=list)
    contradictions_found: list = field(default_factory=list)
    search_count: int = 0


@dataclass
class ConvergenceEntry:
    """One row in the convergence table."""
    claim: str
    scout_a: str = ""  # "supports" | "contradicts" | "not found"
    scout_b: str = ""
    scout_c: str = ""
    status: ConvergenceStatus = ConvergenceStatus.SINGLE_SOURCE


@dataclass
class ResearchReport:
    """Complete research output."""
    query: str
    date: str = ""
    sub_questions: list = field(default_factory=list)
    scout_results: list = field(default_factory=list)
    convergence_table: list = field(default_factory=list)
    convergence_rate: float = 0.0
    findings: list = field(default_factory=list)
    fact_checks: list = field(default_factory=list)
    unknowns: list = field(default_factory=list)
    overall_confidence: Confidence = Confidence.UNKNOWN
    source_count: int = 0


# ── Scout Prompt Templates ─────────────────────────────

SCOUT_PROMPTS = {
    ScoutStyle.ANALYTICAL: """
You are a research scout. Your task: investigate the following sub-questions
using web search and web fetch.

SUB-QUESTIONS:
{sub_questions}

REASONING STYLE:
Reason STRICTLY analytically. Start with definitions, classifications,
hierarchies. Search for meta-analyses, systematic reviews, official data.
Structure findings by taxonomies. Priority: accuracy, completeness,
primary sources.

SOURCE RULES:
- Execute 3-5 searches PER sub-question (different phrasings, angles)
- Minimum 8 unique sources total
- For EACH source record: URL, title, date, author, source tier (1/2/3)
- TIER 1 (highest weight): peer-reviewed papers, official docs, regulatory filings
- TIER 2 (good weight): established media, industry reports, expert interviews
- TIER 3 (corroboration only): blog posts, forums, Wikipedia, press releases
- NO load-bearing claim rests on Tier 3 alone

DEPTH-FIRST RECURSION:
After initial retrieval, for each sub-question:
  -> extract key findings
  -> identify GAPS: "what do I still not know?"
  -> identify CONTRADICTIONS: "where do sources disagree?"
  -> generate 2-3 follow-up searches targeting gaps
  -> recurse (max 2 levels deep)

OUTPUT FORMAT:
Return findings as a structured list organized by sub-question.
Each finding with: claim, source URL, source tier, date, confidence (HIGH/MED/LOW).
Flag contradictions explicitly. Note gaps where evidence is thin.
""",

    ScoutStyle.CONTRARIAN: """
You are a research scout. Your task: investigate the following sub-questions
using web search and web fetch.

SUB-QUESTIONS:
{sub_questions}

REASONING STYLE:
Reason as a SKEPTIC. For every popular thesis, search for refutations.
Ask: "what if the conventional wisdom is wrong?" Priority: negative findings,
null results, failed replications, minority views WITH evidence,
counter-narratives.

SOURCE RULES:
[same as analytical scout]

DEPTH-FIRST RECURSION:
[same as analytical scout, but with emphasis on searching for
counter-evidence at each recursion level]

OUTPUT FORMAT:
[same as analytical scout, with additional field: "counter_to" --
which mainstream claim does this finding challenge?]
""",

    ScoutStyle.PRAGMATIC: """
You are a research scout. Your task: investigate the following sub-questions
using web search and web fetch.

SUB-QUESTIONS:
{sub_questions}

REASONING STYLE:
Reason PRAGMATICALLY. For every finding immediately ask:
"what specifically to do with this?" Search for cost-effectiveness,
implementation barriers, real-world case studies, benchmarks.
Priority: actionable insights, not theoretical knowledge.

SOURCE RULES:
[same as analytical scout]

DEPTH-FIRST RECURSION:
[same as analytical scout, but follow-up searches focus on
implementation details and practical constraints]

OUTPUT FORMAT:
[same as analytical scout, with additional field: "actionable_implication" --
what decision or action does this finding enable?]
""",
}


# ── Perspective Multiplication (STORM Method) ──────────

def generate_perspectives(topic: str) -> dict[str, list[str]]:
    """
    Generate expert perspectives for a topic.

    The STORM method simulates multiple expert viewpoints to avoid
    blind spots. Each perspective generates its own set of questions,
    ensuring comprehensive coverage that a single viewpoint would miss.

    Returns a dict of perspective_name -> list of questions.
    """
    # In production, this is generated by the LLM based on the topic.
    # Here we show the structure:
    perspectives = {
        "economist": [
            "What is the total addressable market?",
            "What are the unit economics?",
            "What's the growth trajectory?",
        ],
        "practitioner": [
            "What approaches work in practice?",
            "What's the typical user journey?",
            "What are the common failure modes?",
        ],
        "regulator": [
            "What licenses or certifications are required?",
            "What's the legal landscape?",
            "What compliance risks exist?",
        ],
        "skeptic": [
            "What's the actual failure rate?",
            "What do credible critics say?",
            "What's being overhyped?",
        ],
    }
    return perspectives


# ── Triangulation Engine ───────────────────────────────

class TriangulationEngine:
    """
    Cross-references findings across all scout streams.

    This is where most research fails. Most agents COLLECT.
    The triangulation engine CROSS-REFERENCES.
    """

    def frequency_analysis(self, scout_results: list[ScoutResult]) -> list[ConvergenceEntry]:
        """
        Analyze how often each claim appears across scout streams.

        - Found in 3/3 streams -> HIGH confidence
        - Found in 2/3 streams -> MEDIUM confidence
        - Found in 1/3 only -> LOW confidence, needs corroboration
        - Scouts contradict -> FLAG explicitly
        """
        # Collect all claims with their scout provenance
        all_claims = {}
        for result in scout_results:
            for finding in result.findings:
                claim_key = self._normalize_claim(finding.claim)
                if claim_key not in all_claims:
                    all_claims[claim_key] = {
                        "claim": finding.claim,
                        "scouts": {},
                    }
                all_claims[claim_key]["scouts"][result.style.value] = "supports"

        # Check for contradictions
        for result in scout_results:
            for contradiction in result.contradictions_found:
                claim_key = self._normalize_claim(contradiction)
                if claim_key in all_claims:
                    all_claims[claim_key]["scouts"][result.style.value] = "contradicts"

        # Build convergence table
        entries = []
        for claim_data in all_claims.values():
            scouts = claim_data["scouts"]
            entry = ConvergenceEntry(
                claim=claim_data["claim"],
                scout_a=scouts.get("analytical", "not found"),
                scout_b=scouts.get("contrarian", "not found"),
                scout_c=scouts.get("pragmatic", "not found"),
            )

            # Determine status
            support_count = sum(1 for v in scouts.values() if v == "supports")
            has_contradiction = any(v == "contradicts" for v in scouts.values())

            if has_contradiction:
                entry.status = ConvergenceStatus.CONTESTED
            elif support_count >= 2:
                entry.status = ConvergenceStatus.CONVERGED
            else:
                entry.status = ConvergenceStatus.SINGLE_SOURCE

            entries.append(entry)

        return entries

    def calculate_convergence_rate(self, entries: list[ConvergenceEntry]) -> float:
        """
        Calculate agreement rate across all claims.

        convergence_rate = CONVERGED_claims / total_claims

        >= 0.70 -> proceed to synthesis
        0.50-0.69 -> run additional targeted search on contested claims
        < 0.50 -> flag entire topic as genuinely uncertain
        """
        if not entries:
            return 0.0
        converged = sum(
            1 for e in entries if e.status == ConvergenceStatus.CONVERGED
        )
        return converged / len(entries)

    def primary_source_trace(self, finding: Finding) -> Finding:
        """
        For every important claim from a secondary source,
        attempt to find the PRIMARY source.

        Check: does the primary source actually say what the
        secondary claims? Telephone-game distortion is the #1
        cause of wrong conclusions.
        """
        # In production, this triggers additional web searches
        # to find the original paper/report/data that secondary
        # sources are citing.
        return finding

    def temporal_validation(self, finding: Finding) -> Finding:
        """
        Check if information is still current.

        For dynamic fields (tech, markets, regulations):
        anything > 2 years old needs re-verification.
        """
        if finding.sources:
            for source in finding.sources:
                if source.date:
                    try:
                        source_date = datetime.strptime(source.date[:10], "%Y-%m-%d")
                        age_days = (datetime.now() - source_date).days
                        if age_days > 730:  # > 2 years
                            finding.notes += f" [STALE: source from {source.date[:10]}]"
                    except ValueError:
                        pass
        return finding

    def _normalize_claim(self, claim: str) -> str:
        """Normalize claim text for comparison."""
        return re.sub(r"\s+", " ", claim.lower().strip())[:200]


# ── Fact-Check Engine ──────────────────────────────────

class FactChecker:
    """
    Verifies the top-N numerical/quantitative claims in the synthesis.

    Checks for:
    - Numbers from sources quoted correctly?
    - Units of measurement correct?
    - Confusion between relative vs absolute?
    - Confidence ratings honest given evidence?
    """

    def verify_claim(self, claim: str, source_url: str) -> dict:
        """
        Verify a single quantitative claim against its source.

        Returns:
            {
                "claim": str,
                "source": str,
                "verified": bool | "partial",
                "correction": str | None,
                "confidence": Confidence,
            }
        """
        # In production, this fetches the source URL and
        # compares the claim against the actual content
        return {
            "claim": claim,
            "source": source_url,
            "verified": None,
            "correction": None,
            "confidence": Confidence.UNKNOWN,
        }

    def adversarial_checklist(self, report: ResearchReport) -> list[tuple[str, bool]]:
        """
        Run adversarial review checklist on the final report.

        Returns list of (check_description, passed: bool).
        """
        checks = [
            ("Every load-bearing claim has 2+ sources (or marked LOW)?", None),
            ("Counter-evidence was actively sought via contrarian scout?", None),
            ("Source hierarchy respected (no tier-3-only claims)?", None),
            ("Confidence levels assigned honestly (not inflated)?", None),
            ("Dates checked (no stale data presented as current)?", None),
            ("Primary sources traced where possible?", None),
            ("Unknowns stated explicitly (not hidden)?", None),
            ("Executive summary is accurate to the full report?", None),
            ("Fact-check table completed for top numerical claims?", None),
            ("Convergence rate calculated and reported?", None),
        ]
        # In production, each check is evaluated against the report content
        return checks


# ── Report Renderer ────────────────────────────────────

class ReportRenderer:
    """Renders the final research report in markdown with YAML frontmatter."""

    def render(self, report: ResearchReport) -> str:
        """Generate the full markdown report."""
        lines = []

        # YAML frontmatter
        lines.append("---")
        lines.append(f'query: "{report.query}"')
        lines.append(f"date: {report.date}")
        lines.append(f"sources: {report.source_count}")
        lines.append("scouts: 3 (analytical, contrarian, pragmatic)")
        lines.append(f"convergence: {report.convergence_rate:.0%}")
        lines.append(f"confidence: {report.overall_confidence.value}")
        lines.append("---")
        lines.append("")

        # Title
        slug = re.sub(r"[^a-z0-9]+", " ", report.query.lower()).strip()
        lines.append(f"# {slug.title()}")
        lines.append("")

        # Executive summary
        lines.append("## Executive Summary")
        lines.append("")
        lines.append("> [3-5 bullet points synthesized from converged findings]")
        lines.append("")

        # Key findings
        lines.append("## Key Findings")
        lines.append("")
        for i, finding in enumerate(report.findings, 1):
            conf = finding.confidence.value
            lines.append(f"{i}. [{conf}] {finding.claim}")
            if finding.contradicted_by:
                lines.append(f"   - Contested by: {', '.join(finding.contradicted_by)}")
        lines.append("")

        # Convergence map
        lines.append("## Convergence Map")
        lines.append("")
        lines.append(f"Agreement rate: {report.convergence_rate:.0%}")
        lines.append("")
        lines.append("| # | Claim | Scout A | Scout B | Scout C | Status |")
        lines.append("|---|-------|---------|---------|---------|--------|")
        for i, entry in enumerate(report.convergence_table, 1):
            lines.append(
                f"| {i} | {entry.claim[:50]} | {entry.scout_a} | "
                f"{entry.scout_b} | {entry.scout_c} | {entry.status.value} |"
            )
        lines.append("")

        # Source map
        lines.append("## Source Map")
        lines.append("")
        all_sources = []
        for sr in report.scout_results:
            for s in sr.sources:
                all_sources.append(s)
        for source in all_sources:
            tier_label = f"T{source.tier.value}"
            lines.append(f"- [{tier_label}] [{source.scout}] {source.title} -- {source.url}")
        lines.append("")

        # Unknowns
        lines.append("## Unknowns & Limitations")
        lines.append("")
        for unknown in report.unknowns:
            lines.append(f"- {unknown}")
        lines.append("")

        return "\n".join(lines)

    def save(self, report: ResearchReport, output_dir: str = "./research") -> str:
        """
        Save report to disk with standardized naming.

        Naming convention: YYMMDD_topic_slug.md
        """
        os.makedirs(output_dir, exist_ok=True)

        date_prefix = datetime.now().strftime("%y%m%d")
        slug = re.sub(r"[^a-z0-9]+", "_", report.query.lower().strip())[:40]
        slug = slug.strip("_")
        filename = f"{date_prefix}_{slug}.md"
        filepath = os.path.join(output_dir, filename)

        content = self.render(report)
        with open(filepath, "w") as f:
            f.write(content)

        return filepath


# ── Pipeline Orchestrator ──────────────────────────────

class ResearchPipeline:
    """
    Orchestrates the full deep research pipeline.

    Phases:
    0. Scope lock (clarify query)
    1. Decomposition (break into sub-questions)
    2. Parallel scouts (3 independent agents)
    3. Triangulation (cross-reference findings)
    4. Convergence check (quality gate)
    5. Synthesis (structured report)
    6. Fact-check & adversarial review
    7. Save to disk
    """

    def __init__(self):
        self.triangulator = TriangulationEngine()
        self.fact_checker = FactChecker()
        self.renderer = ReportRenderer()

    def decompose(self, query: str, depth: str = "deep") -> list[str]:
        """
        Phase 1: Break query into 3-7 independent sub-questions.

        For each sub-question, define:
        - 2-3 search angles
        - What constitutes a STRONG vs WEAK answer
        - Most authoritative source type

        In production, this is done by the LLM. Here we define
        the structure the LLM should follow.
        """
        # The LLM generates these based on the query
        return []

    def build_scout_prompt(self, style: ScoutStyle, sub_questions: list[str]) -> str:
        """Build the prompt for a single scout agent."""
        template = SCOUT_PROMPTS[style]
        formatted_questions = "\n".join(f"  {i+1}. {q}" for i, q in enumerate(sub_questions))
        return template.format(sub_questions=formatted_questions)

    def run_triangulation(self, scout_results: list[ScoutResult]) -> tuple[list, float]:
        """
        Phase 3-4: Triangulate and check convergence.

        Returns (convergence_table, convergence_rate).
        """
        table = self.triangulator.frequency_analysis(scout_results)
        rate = self.triangulator.calculate_convergence_rate(table)

        # Apply temporal validation to all findings
        for result in scout_results:
            for i, finding in enumerate(result.findings):
                result.findings[i] = self.triangulator.temporal_validation(finding)

        return table, rate

    def should_re_search(self, convergence_rate: float) -> bool:
        """
        Quality gate: determine if additional searching is needed.

        >= 0.70 -> proceed
        0.50-0.69 -> targeted re-search on contested claims
        < 0.50 -> flag uncertainty, still proceed but note prominently
        """
        return 0.50 <= convergence_rate < 0.70

    def run_fact_check(self, report: ResearchReport) -> ResearchReport:
        """Phase 6: Verify top quantitative claims and run adversarial checklist."""
        # Verify top-10 numerical claims
        quantitative = [
            f for f in report.findings
            if any(char.isdigit() for char in f.claim)
        ][:10]

        report.fact_checks = [
            self.fact_checker.verify_claim(f.claim, f.sources[0].url if f.sources else "")
            for f in quantitative
        ]

        # Run adversarial checklist
        checklist = self.fact_checker.adversarial_checklist(report)
        # If any check fails, the pipeline should revisit that phase
        # In production, this triggers re-processing

        return report

    def save_report(self, report: ResearchReport, output_dir: str = "./research") -> str:
        """Phase 7: Save to disk with YAML frontmatter."""
        return self.renderer.save(report, output_dir)


# ── Configuration Shortcuts ────────────────────────────

MODIFIERS = {
    "--quick": "Single-agent mode, skip convergence check, lighter triangulation",
    "--deep": "Full pipeline, all phases, all scouts",
    "--compare": "Structured comparison table as primary output",
    "--numbers": "Prioritize quantitative data and statistics",
    "--contrarian": "Extra weight to adversarial review",
    "--brief": "Executive summary only, max 500 words",
    "--sources-only": "Skip synthesis, return annotated source list",
    "--single": "Force single-agent mode (no scouts)",
}


def parse_modifiers(query: str) -> tuple[str, set[str]]:
    """Extract modifiers from the query string."""
    modifiers = set()
    clean_query = query
    for mod in MODIFIERS:
        if mod in query:
            modifiers.add(mod)
            clean_query = clean_query.replace(mod, "").strip()
    return clean_query, modifiers


# ── Entry Point ────────────────────────────────────────

def run_research(query: str):
    """
    Execute the full deep research pipeline.

    In production, this is invoked by the AI orchestrator (Claude Code)
    which handles the actual agent spawning and web search execution.
    This module provides the structure, prompts, and scoring logic.
    """
    clean_query, modifiers = parse_modifiers(query)

    pipeline = ResearchPipeline()

    # Phase 1: Decomposition
    sub_questions = pipeline.decompose(clean_query)

    # Phase 2: Build scout prompts (executed by AI orchestrator)
    if "--quick" not in modifiers and "--single" not in modifiers:
        scout_prompts = {
            style: pipeline.build_scout_prompt(style, sub_questions)
            for style in ScoutStyle
        }
        print(f"Deploying 3 scouts with {len(sub_questions)} sub-questions each")
    else:
        print("Single-agent mode: skipping parallel scouts")

    # Phases 3-7 are orchestrated by the AI agent using the
    # data structures and logic defined in this module.

    print(f"Research pipeline initialized for: {clean_query}")
    print(f"Modifiers: {modifiers or 'none (full pipeline)'}")


if __name__ == "__main__":
    import sys
    query = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else "example research query"
    run_research(query)
