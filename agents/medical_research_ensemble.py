"""
PYOS Medical Research Ensemble
Multi-cycle adversarial ensemble with 10-15 specialized agent roles,
source tier hierarchy, and token-optimized model routing.

Architecture:
  8 specialized roles across 3 research cycles
  --> adversarial cross-validation
  --> convergence with agreement rate thresholds
  --> quality gates (Critic + Fact-Checker mandatory)
  --> structured output with confidence scoring

This extends the base research pipeline with domain-specific
medical research patterns: interaction mapping, dosage matrices,
population-specific safety profiles, and evidence grading.

Example use case: "Is creatine monohydrate safe for daily
supplementation? What are the interaction risks?"

The actual agent execution happens through Claude Code's Agent tool.
This module defines data structures, role orchestration, prompt
templates, and scoring logic.
"""

import re
from datetime import datetime
from dataclasses import dataclass, field
from typing import Optional
from enum import Enum


# ── Enums ─────────────────────────────────────────────

class Confidence(Enum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    UNKNOWN = "UNKNOWN"
    CONFLICTING = "CONFLICTING"


class SourceTier(Enum):
    """Medical source hierarchy -- stricter than general research."""
    TIER_1 = 1  # Peer-reviewed RCTs, Cochrane reviews, FDA/EMA docs, clinical guidelines
    TIER_2 = 2  # Established medical media, institutional reports, expert consensus
    TIER_3 = 3  # Health blogs, forums, supplement company sites, press releases


class ReasoningStyle(Enum):
    """Cognitive diversity across agents reduces correlated errors."""
    ANALYTICAL = "analytical"       # Taxonomies, mechanisms, primary literature
    CONTRARIAN = "contrarian"       # Counter-evidence, failed trials, minority views
    MECHANISTIC = "mechanistic"     # Biochemical pathways, pharmacokinetics, dose-response
    SYSTEMS = "systems"             # Multi-organ interactions, feedback loops, cascades
    PRAGMATIC = "pragmatic"         # Clinical practice, real-world outcomes, cost-effectiveness


class AgentRole(Enum):
    """Specialized roles in the medical research ensemble."""
    SCOUT = "scout"                 # Primary literature search
    CRITIC = "critic"               # Adversarial review (mandatory quality gate)
    STATISTICIAN = "statistician"   # Study quality, sample sizes, effect sizes, p-hacking
    DEEP_DIVER = "deep_diver"       # Mechanism deep-dives on key claims
    SYNTHESIZER = "synthesizer"     # Cross-stream integration
    INTERACTION_MAPPER = "interaction_mapper"  # Drug-nutrient-condition interactions
    DOMAIN_REVIEWER = "domain_reviewer"        # Specialist lens (cardiology, nephrology, etc.)
    FACT_CHECKER = "fact_checker"    # Final verification (mandatory quality gate)


class ModelTier(Enum):
    """Token optimization: different models for different cognitive loads."""
    FAST = "fast"       # Haiku-class: verification, simple lookups, formatting
    BALANCED = "balanced"  # Sonnet-class: search, extraction, summarization
    DEEP = "deep"       # Opus-class: synthesis, adversarial review, complex reasoning


class CyclePhase(Enum):
    DISCOVERY = "discovery"         # Cycle 1: broad search, initial findings
    ADVERSARIAL = "adversarial"     # Cycle 2: challenge, counter-evidence, gaps
    CONVERGENCE = "convergence"     # Cycle 3: resolve conflicts, synthesize, grade


class EvidenceGrade(Enum):
    """Simplified evidence grading (inspired by GRADE framework)."""
    STRONG = "strong"           # Multiple large RCTs, consistent results
    MODERATE = "moderate"       # Some RCTs with limitations, consistent observational
    LIMITED = "limited"         # Few studies, small samples, mixed results
    VERY_LIMITED = "very_limited"  # Case reports, expert opinion, mechanistic only
    INSUFFICIENT = "insufficient"  # No direct evidence


# ── Data Structures ───────────────────────────────────

@dataclass
class MedicalSource:
    """A source with medical-specific metadata."""
    url: str
    title: str
    tier: SourceTier
    date: str = ""
    authors: str = ""
    journal: str = ""
    study_type: str = ""  # RCT, meta-analysis, cohort, case-report, review
    sample_size: Optional[int] = None
    population: str = ""  # healthy adults, elderly, athletes, renal patients, etc.
    scout_id: str = ""
    funding_noted: bool = False  # conflict of interest flag


@dataclass
class MedicalFinding:
    """A finding with medical-specific fields."""
    claim: str
    confidence: Confidence = Confidence.UNKNOWN
    evidence_grade: EvidenceGrade = EvidenceGrade.INSUFFICIENT
    sources: list[MedicalSource] = field(default_factory=list)
    scout_id: str = ""
    mechanism: str = ""  # biochemical mechanism if known
    population_specific: str = ""  # does this apply to a specific population?
    dosage_context: str = ""  # at what dosage does this finding apply?
    contradicted_by: list[str] = field(default_factory=list)
    notes: str = ""


@dataclass
class InteractionEntry:
    """Drug/nutrient/condition interaction."""
    substance_a: str
    substance_b: str
    interaction_type: str  # synergistic, antagonistic, contraindicated, neutral
    severity: str  # mild, moderate, severe, critical
    mechanism: str = ""
    evidence_grade: EvidenceGrade = EvidenceGrade.INSUFFICIENT
    population_specific: str = ""
    sources: list[MedicalSource] = field(default_factory=list)


@dataclass
class DosageProfile:
    """Dosage-response profile."""
    substance: str
    purpose: str
    recommended_range: str  # e.g., "3-5g/day"
    upper_limit: str = ""
    loading_protocol: str = ""
    timing: str = ""
    population: str = "healthy adults"
    evidence_grade: EvidenceGrade = EvidenceGrade.INSUFFICIENT
    sources: list[MedicalSource] = field(default_factory=list)


@dataclass
class SafetyProfile:
    """Population-specific safety assessment."""
    population: str
    risk_level: str  # low, moderate, elevated, high, contraindicated
    known_risks: list[str] = field(default_factory=list)
    monitoring_recommended: list[str] = field(default_factory=list)
    evidence_grade: EvidenceGrade = EvidenceGrade.INSUFFICIENT
    notes: str = ""


@dataclass
class AgentConfig:
    """Configuration for a single agent in the ensemble."""
    role: AgentRole
    reasoning_style: ReasoningStyle
    model_tier: ModelTier
    cycle: CyclePhase
    focus_areas: list[str] = field(default_factory=list)
    max_searches: int = 5
    is_quality_gate: bool = False


@dataclass
class CycleResult:
    """Results from one research cycle."""
    cycle: CyclePhase
    findings: list[MedicalFinding] = field(default_factory=list)
    interactions: list[InteractionEntry] = field(default_factory=list)
    dosage_profiles: list[DosageProfile] = field(default_factory=list)
    safety_profiles: list[SafetyProfile] = field(default_factory=list)
    gaps_identified: list[str] = field(default_factory=list)
    contradictions: list[str] = field(default_factory=list)
    agents_used: list[AgentConfig] = field(default_factory=list)


@dataclass
class EnsembleReport:
    """Complete medical research ensemble output."""
    query: str
    date: str = ""
    cycles_completed: int = 0
    total_agents_deployed: int = 0
    findings: list[MedicalFinding] = field(default_factory=list)
    interactions: list[InteractionEntry] = field(default_factory=list)
    dosage_profiles: list[DosageProfile] = field(default_factory=list)
    safety_profiles: list[SafetyProfile] = field(default_factory=list)
    convergence_rate: float = 0.0
    overall_evidence_grade: EvidenceGrade = EvidenceGrade.INSUFFICIENT
    quality_gate_passed: bool = False
    unknowns: list[str] = field(default_factory=list)
    disclaimers: list[str] = field(default_factory=list)
    source_count: int = 0


# ── Agent Role Definitions ────────────────────────────

# Maps each role to its model tier and quality gate status.
# Token optimization: expensive models only where deep reasoning is needed.

ROLE_MODEL_MAP: dict[AgentRole, ModelTier] = {
    AgentRole.SCOUT: ModelTier.BALANCED,          # Search + extraction
    AgentRole.CRITIC: ModelTier.DEEP,             # Adversarial reasoning
    AgentRole.STATISTICIAN: ModelTier.BALANCED,   # Numerical analysis
    AgentRole.DEEP_DIVER: ModelTier.DEEP,         # Mechanism deep-dives
    AgentRole.SYNTHESIZER: ModelTier.DEEP,        # Cross-stream integration
    AgentRole.INTERACTION_MAPPER: ModelTier.BALANCED,  # Structured lookup
    AgentRole.DOMAIN_REVIEWER: ModelTier.DEEP,    # Specialist reasoning
    AgentRole.FACT_CHECKER: ModelTier.FAST,        # Verification lookups
}

QUALITY_GATE_ROLES = {AgentRole.CRITIC, AgentRole.FACT_CHECKER}


# ── Agent Prompt Templates ────────────────────────────

AGENT_PROMPTS: dict[AgentRole, str] = {
    AgentRole.SCOUT: """
You are a medical research scout. Search for evidence on:

QUERY: {query}
SUB-QUESTIONS: {sub_questions}

REASONING STYLE: {reasoning_style}

SEARCH RULES:
- Execute 3-5 searches PER sub-question (different phrasings)
- Prioritize: PubMed, Cochrane Library, clinical guidelines, FDA/EMA databases
- For EACH source record: URL, title, date, authors, journal, study type, sample size
- Apply source tier classification (T1: RCTs/guidelines, T2: media/reports, T3: blogs)
- NO load-bearing claim rests on Tier 3 alone
- Flag study funding sources where visible (conflict of interest)

MEDICAL-SPECIFIC EXTRACTION:
- Note population studied (healthy adults, athletes, elderly, patients with X)
- Note dosage/concentration used in studies
- Note duration of intervention
- Note adverse events reported (even if "none significant")
- Note whether findings are dose-dependent

DEPTH-FIRST RECURSION:
After initial retrieval, per sub-question:
  -> extract findings with mechanism where known
  -> identify GAPS: "what population wasn't studied?"
  -> identify CONTRADICTIONS: "which studies disagree and why?"
  -> generate 2-3 follow-up searches targeting gaps
  -> recurse (max 2 levels)

OUTPUT: structured findings with full provenance chain.
""",

    AgentRole.CRITIC: """
You are an adversarial medical research critic. Your job is to CHALLENGE
the findings from the discovery cycle.

FINDINGS TO CHALLENGE:
{findings_summary}

YOUR MANDATE:
1. For EVERY major claim, search for counter-evidence
2. Check: are the cited studies actually well-designed?
   - Sample size adequate for the claimed effect?
   - Control group appropriate?
   - Duration sufficient?
   - Population generalizable?
3. Look for publication bias: are null results being ignored?
4. Check for industry funding bias in cited studies
5. Search for retracted papers, corrections, or subsequent contradictions
6. Identify claims that rest on a single study or author group

WHAT TO FLAG:
- Claims with weaker evidence than presented
- Missing caveats that change the practical conclusion
- Populations where the finding may NOT apply
- Dose-dependency not accounted for
- Temporal limitations (old studies, pre-dating new evidence)

This is a MANDATORY quality gate. The report cannot proceed
without your review completing.
""",

    AgentRole.STATISTICIAN: """
You are a medical statistician reviewing research findings.

FINDINGS:
{findings_summary}

YOUR MANDATE:
1. For each quantitative claim, verify:
   - Effect size: clinically meaningful or just statistically significant?
   - Confidence intervals: narrow enough to be useful?
   - Sample size: adequate power for the claimed effect?
   - p-values: any signs of p-hacking or multiple comparisons?
2. For meta-analyses: check heterogeneity (I-squared), funnel plot asymmetry
3. For relative vs absolute risk: ensure correct framing
   - "50% reduction" from 0.002 to 0.001 = different than from 0.20 to 0.10
4. Flag any NNT (number needed to treat) calculations
5. Note effect sizes in standard units where possible

OUTPUT: annotated findings with statistical quality assessment.
""",

    AgentRole.DEEP_DIVER: """
You are a biochemistry deep-diver. For key claims, trace the mechanism.

CLAIMS TO INVESTIGATE:
{key_claims}

YOUR MANDATE:
1. For each claim, map the biochemical pathway
2. Identify: what molecular mechanism makes this plausible/implausible?
3. Are there known pharmacokinetic factors that limit the effect?
   - Bioavailability, half-life, tissue distribution
4. Are there feedback loops that would attenuate the effect at steady state?
5. What organ systems are involved and what are the rate-limiting steps?

OUTPUT: mechanism maps with plausibility assessment.
""",

    AgentRole.SYNTHESIZER: """
You are the synthesis engine. Integrate all cycle results.

CYCLE 1 (Discovery): {cycle_1_summary}
CYCLE 2 (Adversarial): {cycle_2_summary}
CYCLE 3 (Convergence data): {convergence_data}

YOUR MANDATE:
1. Identify claims that survived adversarial review
2. Grade evidence using simplified GRADE framework:
   - STRONG: multiple large RCTs, consistent
   - MODERATE: some RCTs with limitations, consistent observational
   - LIMITED: few studies, small samples, mixed
   - VERY LIMITED: case reports, expert opinion, mechanistic only
   - INSUFFICIENT: no direct evidence
3. Build the final findings list with honest confidence levels
4. Construct safety profiles per population
5. Map interactions with severity grading
6. Generate dosage recommendations with evidence backing
7. List unknowns explicitly -- what we CANNOT answer

OUTPUT: structured report ready for rendering.
""",

    AgentRole.INTERACTION_MAPPER: """
You are a drug-nutrient-condition interaction mapper.

SUBSTANCE/TOPIC: {query}
KNOWN MEDICATIONS OF INTEREST: {medications_context}

YOUR MANDATE:
1. Search interaction databases for known interactions
2. For each interaction found:
   - Classify: synergistic, antagonistic, contraindicated, neutral
   - Grade severity: mild, moderate, severe, critical
   - Note mechanism (competition for enzymes, altered absorption, etc.)
   - Note population-specificity
3. Check for interactions with common medication classes:
   - Blood thinners, statins, ACE inhibitors, SSRIs, NSAIDs, metformin
4. Check condition-specific contraindications:
   - Renal impairment, liver disease, pregnancy, pediatric

OUTPUT: interaction matrix with severity and evidence grading.
""",

    AgentRole.DOMAIN_REVIEWER: """
You are a domain specialist reviewing findings through a {domain} lens.

FINDINGS:
{findings_summary}

YOUR MANDATE:
1. Apply {domain} expertise to assess findings
2. Flag anything that contradicts established {domain} guidelines
3. Identify {domain}-specific risks not covered by generalist review
4. Note monitoring recommendations specific to {domain}
5. Assess whether dosage recommendations are appropriate for
   patients in {domain} contexts

OUTPUT: specialist assessment with recommendations.
""",

    AgentRole.FACT_CHECKER: """
You are the final fact-checker. Verify the top claims before publication.

CLAIMS TO VERIFY:
{top_claims}

YOUR MANDATE:
1. For each claim, locate the ORIGINAL source (not secondary citations)
2. Verify: does the primary source actually say what we claim?
3. Check: are numbers quoted correctly? Units correct?
4. Check: publication date -- is information current?
5. Verify: any retractions or major corrections since publication?
6. Cross-check dosage recommendations against at least 2 clinical guidelines

ADVERSARIAL CHECKLIST:
- [ ] Every load-bearing claim has 2+ Tier 1 sources (or marked LIMITED)?
- [ ] Counter-evidence was actively sought in Cycle 2?
- [ ] Source hierarchy respected (no Tier 3 only claims)?
- [ ] Confidence levels honest (not inflated)?
- [ ] Population specificity noted where relevant?
- [ ] Interaction risks mapped?
- [ ] Unknowns stated explicitly?
- [ ] Medical disclaimer included?

This is a MANDATORY quality gate.
""",
}


# ── Ensemble Orchestrator ─────────────────────────────

class MedicalResearchEnsemble:
    """
    Orchestrates 3-cycle adversarial medical research ensemble.

    Cycle 1 (DISCOVERY):
      Deploy 3-5 scouts with diverse reasoning styles.
      Deploy interaction mapper.
      Goal: broad evidence collection.

    Cycle 2 (ADVERSARIAL):
      Deploy critic (mandatory).
      Deploy statistician.
      Deploy deep diver on contested claims.
      Goal: challenge, verify, identify weaknesses.

    Cycle 3 (CONVERGENCE):
      Deploy domain reviewer(s).
      Deploy synthesizer.
      Deploy fact-checker (mandatory).
      Goal: resolve conflicts, grade evidence, produce report.

    Token budget is managed by assigning model tiers per role.
    Quality gates (Critic, Fact-Checker) must pass for report to ship.
    """

    def __init__(self):
        self.cycle_results: list[CycleResult] = []
        self.all_agents: list[AgentConfig] = []

    def plan_cycle_1(self, query: str, sub_questions: list[str]) -> list[AgentConfig]:
        """
        Plan Cycle 1: Discovery.

        Deploy scouts with different reasoning styles for cognitive diversity.
        Add interaction mapper for medical-specific coverage.

        Returns list of agent configs to deploy in parallel.
        """
        agents = [
            AgentConfig(
                role=AgentRole.SCOUT,
                reasoning_style=ReasoningStyle.ANALYTICAL,
                model_tier=ModelTier.BALANCED,
                cycle=CyclePhase.DISCOVERY,
                focus_areas=["meta-analyses", "clinical guidelines", "primary literature"],
                max_searches=5,
            ),
            AgentConfig(
                role=AgentRole.SCOUT,
                reasoning_style=ReasoningStyle.CONTRARIAN,
                model_tier=ModelTier.BALANCED,
                cycle=CyclePhase.DISCOVERY,
                focus_areas=["negative findings", "failed trials", "adverse events"],
                max_searches=5,
            ),
            AgentConfig(
                role=AgentRole.SCOUT,
                reasoning_style=ReasoningStyle.MECHANISTIC,
                model_tier=ModelTier.BALANCED,
                cycle=CyclePhase.DISCOVERY,
                focus_areas=["biochemical pathways", "pharmacokinetics", "dose-response"],
                max_searches=5,
            ),
            AgentConfig(
                role=AgentRole.SCOUT,
                reasoning_style=ReasoningStyle.PRAGMATIC,
                model_tier=ModelTier.BALANCED,
                cycle=CyclePhase.DISCOVERY,
                focus_areas=["clinical practice", "real-world outcomes", "cost-effectiveness"],
                max_searches=4,
            ),
            AgentConfig(
                role=AgentRole.INTERACTION_MAPPER,
                reasoning_style=ReasoningStyle.SYSTEMS,
                model_tier=ModelTier.BALANCED,
                cycle=CyclePhase.DISCOVERY,
                focus_areas=["drug interactions", "nutrient interactions", "contraindications"],
                max_searches=4,
            ),
        ]
        self.all_agents.extend(agents)
        return agents

    def plan_cycle_2(self, cycle_1_result: CycleResult) -> list[AgentConfig]:
        """
        Plan Cycle 2: Adversarial.

        Deploy critic (mandatory quality gate) to challenge all findings.
        Deploy statistician to verify quantitative claims.
        Deploy deep diver on key contested claims.

        Cycle 2 agents receive Cycle 1 findings as input.
        """
        agents = [
            AgentConfig(
                role=AgentRole.CRITIC,
                reasoning_style=ReasoningStyle.CONTRARIAN,
                model_tier=ModelTier.DEEP,  # Deep model for adversarial reasoning
                cycle=CyclePhase.ADVERSARIAL,
                focus_areas=["counter-evidence", "study quality", "publication bias"],
                max_searches=5,
                is_quality_gate=True,
            ),
            AgentConfig(
                role=AgentRole.STATISTICIAN,
                reasoning_style=ReasoningStyle.ANALYTICAL,
                model_tier=ModelTier.BALANCED,
                cycle=CyclePhase.ADVERSARIAL,
                focus_areas=["effect sizes", "sample adequacy", "p-hacking detection"],
                max_searches=3,
            ),
        ]

        # Deploy deep diver only if there are contested claims worth investigating
        if cycle_1_result.contradictions:
            agents.append(
                AgentConfig(
                    role=AgentRole.DEEP_DIVER,
                    reasoning_style=ReasoningStyle.MECHANISTIC,
                    model_tier=ModelTier.DEEP,
                    cycle=CyclePhase.ADVERSARIAL,
                    focus_areas=[c[:100] for c in cycle_1_result.contradictions[:3]],
                    max_searches=3,
                )
            )

        self.all_agents.extend(agents)
        return agents

    def plan_cycle_3(
        self,
        cycle_1_result: CycleResult,
        cycle_2_result: CycleResult,
        domains: Optional[list[str]] = None,
    ) -> list[AgentConfig]:
        """
        Plan Cycle 3: Convergence.

        Deploy domain reviewer(s) for specialist assessment.
        Deploy synthesizer for final integration.
        Deploy fact-checker (mandatory quality gate).

        Args:
            domains: specialist domains to review through
                     (e.g., ["nephrology", "cardiology"])
        """
        agents = []

        # Domain reviewers (optional, based on topic)
        for domain in (domains or []):
            agents.append(
                AgentConfig(
                    role=AgentRole.DOMAIN_REVIEWER,
                    reasoning_style=ReasoningStyle.ANALYTICAL,
                    model_tier=ModelTier.DEEP,
                    cycle=CyclePhase.CONVERGENCE,
                    focus_areas=[domain],
                    max_searches=2,
                )
            )

        # Synthesizer -- integrates everything
        agents.append(
            AgentConfig(
                role=AgentRole.SYNTHESIZER,
                reasoning_style=ReasoningStyle.SYSTEMS,
                model_tier=ModelTier.DEEP,  # Deep model for complex synthesis
                cycle=CyclePhase.CONVERGENCE,
                focus_areas=["integration", "evidence grading", "safety profiles"],
                max_searches=0,  # Synthesizer works from existing data
            )
        )

        # Fact-checker -- mandatory quality gate
        agents.append(
            AgentConfig(
                role=AgentRole.FACT_CHECKER,
                reasoning_style=ReasoningStyle.ANALYTICAL,
                model_tier=ModelTier.FAST,  # Fast model for verification lookups
                cycle=CyclePhase.CONVERGENCE,
                focus_areas=["claim verification", "source validation"],
                max_searches=5,
                is_quality_gate=True,
            )
        )

        self.all_agents.extend(agents)
        return agents

    def build_agent_prompt(self, config: AgentConfig, context: dict) -> str:
        """
        Build the prompt for a specific agent based on its role and context.

        Context dict should contain relevant data from previous cycles.
        """
        template = AGENT_PROMPTS.get(config.role, "")
        if not template:
            raise ValueError(f"No prompt template for role: {config.role}")

        # Build the format kwargs from context
        format_kwargs = {
            "query": context.get("query", ""),
            "sub_questions": self._format_list(context.get("sub_questions", [])),
            "reasoning_style": config.reasoning_style.value,
            "findings_summary": context.get("findings_summary", ""),
            "key_claims": context.get("key_claims", ""),
            "cycle_1_summary": context.get("cycle_1_summary", ""),
            "cycle_2_summary": context.get("cycle_2_summary", ""),
            "convergence_data": context.get("convergence_data", ""),
            "medications_context": context.get("medications_context", "general population"),
            "domain": config.focus_areas[0] if config.focus_areas else "general medicine",
            "top_claims": context.get("top_claims", ""),
        }

        return template.format(**format_kwargs)

    def _format_list(self, items: list[str]) -> str:
        return "\n".join(f"  {i+1}. {item}" for i, item in enumerate(items))


# ── Convergence Engine (Medical-Specific) ─────────────

class MedicalConvergenceEngine:
    """
    Cross-references findings across all cycles and agents.

    Medical-specific additions to base triangulation:
    - Population-specific convergence (finding may converge for
      healthy adults but diverge for renal patients)
    - Dose-dependent convergence
    - Mechanism-backed confidence boost
    """

    def calculate_convergence(
        self,
        cycle_results: list[CycleResult],
    ) -> tuple[float, list[dict]]:
        """
        Calculate agreement rate across all claims from all cycles.

        Returns (convergence_rate, convergence_table).

        Thresholds:
          >= 0.70 -> proceed to final synthesis
          0.50-0.69 -> targeted re-search on contested claims
          < 0.50 -> flag as genuinely uncertain, still produce report
        """
        all_claims: dict[str, dict] = {}

        for cycle_result in cycle_results:
            for finding in cycle_result.findings:
                key = self._normalize_claim(finding.claim)
                if key not in all_claims:
                    all_claims[key] = {
                        "claim": finding.claim,
                        "supporting_agents": [],
                        "contradicting_agents": [],
                        "evidence_grade": finding.evidence_grade,
                        "population": finding.population_specific,
                    }

                if finding.contradicted_by:
                    all_claims[key]["contradicting_agents"].append(finding.scout_id)
                else:
                    all_claims[key]["supporting_agents"].append(finding.scout_id)

        # Build convergence table
        table = []
        converged_count = 0

        for key, data in all_claims.items():
            supporters = len(data["supporting_agents"])
            challengers = len(data["contradicting_agents"])

            if challengers > 0:
                status = "CONTESTED"
            elif supporters >= 2:
                status = "CONVERGED"
                converged_count += 1
            else:
                status = "SINGLE_SOURCE"

            table.append({
                "claim": data["claim"],
                "supporting": supporters,
                "challenging": challengers,
                "status": status,
                "evidence_grade": data["evidence_grade"].value,
                "population": data["population"],
            })

        total = len(table) if table else 1
        rate = converged_count / total

        return rate, table

    def check_quality_gates(self, cycle_results: list[CycleResult]) -> tuple[bool, list[str]]:
        """
        Verify that mandatory quality gate agents completed their review.

        Both Critic and Fact-Checker must have run and produced output.
        Returns (passed, list of issues).
        """
        issues = []
        critic_ran = False
        fact_checker_ran = False

        for result in cycle_results:
            for agent in result.agents_used:
                if agent.role == AgentRole.CRITIC:
                    critic_ran = True
                if agent.role == AgentRole.FACT_CHECKER:
                    fact_checker_ran = True

        if not critic_ran:
            issues.append("CRITICAL: Critic (adversarial review) did not complete")
        if not fact_checker_ran:
            issues.append("CRITICAL: Fact-Checker did not complete")

        return (len(issues) == 0), issues

    def _normalize_claim(self, claim: str) -> str:
        return re.sub(r"\s+", " ", claim.lower().strip())[:200]


# ── Token Budget Estimator ────────────────────────────

class TokenBudget:
    """
    Estimates and tracks token usage across the ensemble.

    Different model tiers have different costs. The ensemble
    optimizes by using expensive models only where deep
    reasoning is genuinely needed.
    """

    # Approximate tokens per agent invocation (input + output)
    TIER_ESTIMATES = {
        ModelTier.FAST: 4_000,      # Haiku: verification, formatting
        ModelTier.BALANCED: 15_000,  # Sonnet: search, extraction
        ModelTier.DEEP: 30_000,      # Opus: synthesis, adversarial review
    }

    # Relative cost multipliers
    TIER_COST_MULTIPLIER = {
        ModelTier.FAST: 1.0,
        ModelTier.BALANCED: 5.0,
        ModelTier.DEEP: 25.0,
    }

    def estimate_total(self, agents: list[AgentConfig]) -> dict:
        """
        Estimate total token usage and relative cost for the ensemble.

        Returns:
            {
                "total_tokens": int,
                "by_tier": {ModelTier: int},
                "relative_cost": float,  # normalized to fast-only baseline
                "agent_count": int,
            }
        """
        by_tier: dict[ModelTier, int] = {}
        total_cost = 0.0

        for agent in agents:
            tier = agent.model_tier
            tokens = self.TIER_ESTIMATES[tier]
            by_tier[tier] = by_tier.get(tier, 0) + tokens
            total_cost += tokens * self.TIER_COST_MULTIPLIER[tier]

        total_tokens = sum(by_tier.values())
        # Baseline: if all agents used FAST tier
        baseline_cost = total_tokens * self.TIER_COST_MULTIPLIER[ModelTier.FAST]

        return {
            "total_tokens": total_tokens,
            "by_tier": {t.value: count for t, count in by_tier.items()},
            "relative_cost": total_cost / baseline_cost if baseline_cost else 0,
            "agent_count": len(agents),
        }


# ── Report Renderer ───────────────────────────────────

class MedicalReportRenderer:
    """Renders the final medical research report in markdown."""

    MANDATORY_DISCLAIMER = (
        "This report is for informational purposes only and does not constitute "
        "medical advice. Consult a qualified healthcare provider before making "
        "any changes to supplementation, medication, or treatment protocols."
    )

    def render(self, report: EnsembleReport) -> str:
        lines = []

        # YAML frontmatter
        lines.append("---")
        lines.append(f'query: "{report.query}"')
        lines.append(f"date: {report.date}")
        lines.append(f"sources: {report.source_count}")
        lines.append(f"agents_deployed: {report.total_agents_deployed}")
        lines.append(f"cycles: {report.cycles_completed}")
        lines.append(f"convergence: {report.convergence_rate:.0%}")
        lines.append(f"evidence_grade: {report.overall_evidence_grade.value}")
        lines.append(f"quality_gate: {'PASSED' if report.quality_gate_passed else 'FAILED'}")
        lines.append("---")
        lines.append("")

        # Disclaimer
        lines.append(f"> **DISCLAIMER:** {self.MANDATORY_DISCLAIMER}")
        lines.append("")

        # Title
        slug = re.sub(r"[^a-z0-9]+", " ", report.query.lower()).strip()
        lines.append(f"# {slug.title()}")
        lines.append("")

        # Executive summary
        lines.append("## Executive Summary")
        lines.append("")
        lines.append(f"Evidence grade: **{report.overall_evidence_grade.value}**")
        lines.append(f"Convergence rate: **{report.convergence_rate:.0%}**")
        lines.append(f"Quality gate: **{'PASSED' if report.quality_gate_passed else 'FAILED'}**")
        lines.append("")

        # Key findings
        lines.append("## Key Findings")
        lines.append("")
        for i, finding in enumerate(report.findings, 1):
            conf = finding.confidence.value
            grade = finding.evidence_grade.value
            lines.append(f"{i}. [{conf} | {grade}] {finding.claim}")
            if finding.population_specific:
                lines.append(f"   - Population: {finding.population_specific}")
            if finding.dosage_context:
                lines.append(f"   - Dosage context: {finding.dosage_context}")
            if finding.mechanism:
                lines.append(f"   - Mechanism: {finding.mechanism}")
            if finding.contradicted_by:
                lines.append(f"   - Contested by: {', '.join(finding.contradicted_by)}")
        lines.append("")

        # Safety profiles
        if report.safety_profiles:
            lines.append("## Safety Profiles by Population")
            lines.append("")
            lines.append("| Population | Risk Level | Evidence | Key Risks | Monitoring |")
            lines.append("|-----------|-----------|----------|-----------|------------|")
            for sp in report.safety_profiles:
                risks = "; ".join(sp.known_risks[:3]) if sp.known_risks else "none identified"
                monitoring = "; ".join(sp.monitoring_recommended[:2]) if sp.monitoring_recommended else "standard"
                lines.append(
                    f"| {sp.population} | {sp.risk_level} | {sp.evidence_grade.value} "
                    f"| {risks} | {monitoring} |"
                )
            lines.append("")

        # Interactions
        if report.interactions:
            lines.append("## Interaction Map")
            lines.append("")
            lines.append("| Substance A | Substance B | Type | Severity | Mechanism |")
            lines.append("|------------|------------|------|----------|-----------|")
            for ix in report.interactions:
                lines.append(
                    f"| {ix.substance_a} | {ix.substance_b} | {ix.interaction_type} "
                    f"| {ix.severity} | {ix.mechanism[:60]} |"
                )
            lines.append("")

        # Dosage
        if report.dosage_profiles:
            lines.append("## Dosage Recommendations")
            lines.append("")
            for dp in report.dosage_profiles:
                lines.append(f"**{dp.substance}** ({dp.purpose})")
                lines.append(f"- Range: {dp.recommended_range}")
                if dp.upper_limit:
                    lines.append(f"- Upper limit: {dp.upper_limit}")
                if dp.loading_protocol:
                    lines.append(f"- Loading: {dp.loading_protocol}")
                if dp.timing:
                    lines.append(f"- Timing: {dp.timing}")
                lines.append(f"- Population: {dp.population}")
                lines.append(f"- Evidence: {dp.evidence_grade.value}")
                lines.append("")

        # Unknowns
        if report.unknowns:
            lines.append("## Unknowns & Limitations")
            lines.append("")
            for unknown in report.unknowns:
                lines.append(f"- {unknown}")
            lines.append("")

        return "\n".join(lines)


# ── Pipeline Entry Point ──────────────────────────────

def run_medical_research(query: str, domains: Optional[list[str]] = None):
    """
    Execute the full 3-cycle medical research ensemble.

    In production, this is invoked by the AI orchestrator (Claude Code)
    which handles actual agent spawning and web search execution.
    This module provides the structure, prompts, scoring, and
    orchestration logic.

    Args:
        query: medical research question (e.g., "creatine safety profile")
        domains: specialist domains for review (e.g., ["nephrology"])
    """
    ensemble = MedicalResearchEnsemble()
    convergence_engine = MedicalConvergenceEngine()
    budget = TokenBudget()

    # Decompose into sub-questions (done by LLM in production)
    sub_questions = []  # LLM generates 3-7 sub-questions

    # Cycle 1: Discovery
    cycle_1_agents = ensemble.plan_cycle_1(query, sub_questions)
    print(f"Cycle 1 (Discovery): deploying {len(cycle_1_agents)} agents")
    # Agents execute in parallel via AI orchestrator
    cycle_1_result = CycleResult(cycle=CyclePhase.DISCOVERY, agents_used=cycle_1_agents)

    # Cycle 2: Adversarial
    cycle_2_agents = ensemble.plan_cycle_2(cycle_1_result)
    print(f"Cycle 2 (Adversarial): deploying {len(cycle_2_agents)} agents")
    cycle_2_result = CycleResult(cycle=CyclePhase.ADVERSARIAL, agents_used=cycle_2_agents)

    # Cycle 3: Convergence
    cycle_3_agents = ensemble.plan_cycle_3(cycle_1_result, cycle_2_result, domains)
    print(f"Cycle 3 (Convergence): deploying {len(cycle_3_agents)} agents")
    cycle_3_result = CycleResult(cycle=CyclePhase.CONVERGENCE, agents_used=cycle_3_agents)

    # Check convergence
    all_results = [cycle_1_result, cycle_2_result, cycle_3_result]
    rate, table = convergence_engine.calculate_convergence(all_results)
    print(f"Convergence rate: {rate:.0%}")

    # Quality gate check
    passed, issues = convergence_engine.check_quality_gates(all_results)
    if not passed:
        for issue in issues:
            print(f"  QUALITY GATE: {issue}")

    # Token budget estimate
    all_agents = cycle_1_agents + cycle_2_agents + cycle_3_agents
    estimate = budget.estimate_total(all_agents)
    print(f"Total agents: {estimate['agent_count']}")
    print(f"Estimated tokens: {estimate['total_tokens']:,}")
    print(f"Cost multiplier vs fast-only: {estimate['relative_cost']:.1f}x")


if __name__ == "__main__":
    import sys
    query = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else "creatine monohydrate safety profile"
    run_medical_research(query, domains=["nephrology", "cardiology"])
