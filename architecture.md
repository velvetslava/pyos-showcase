# PYOS Architecture

## System Overview

PYOS operates as a three-layer system: data ingestion, agent processing, and output generation. The core insight is that personal data becomes actionable only when cross-referenced across domains.

```
+-----------------------------------------------------------------------+
|                          PYOS RUNTIME                                  |
|                                                                        |
|  +-----------------+    +------------------+    +------------------+   |
|  |   DATA LAYER    |    |   AGENT LAYER    |    |  OUTPUT LAYER    |   |
|  |                 |    |                  |    |                  |   |
|  |  Health API  ---+--->| Morning Briefing +--->| daily_focus.md   |   |
|  |  Calendar    ---+--->|                  |    |                  |   |
|  |  Email       ---+--->| Research Pipeline+--->| research/*.md    |   |
|  |  Tasks       ---+--->|                  |    |                  |   |
|  |  Messaging   ---+--->| Project Manager  +--->| dashboard.html   |   |
|  |  Journal     ---+--->|                  |    |                  |   |
|  |                 |    |  Prioritization  |    | task_snapshot.md  |   |
|  +-----------------+    +------------------+    +------------------+   |
|                                                                        |
+-----------------------------------------------------------------------+
```

## Data Layer

### Ingestion Pattern

Every data source follows the same pattern:

```python
def pull_source(config: SourceConfig) -> SourceData:
    """
    1. Authenticate (OAuth2 token refresh or API key)
    2. Fetch raw data (REST API / sync API)
    3. Normalize to internal schema
    4. Return structured data
    """
```

All data is normalized to markdown for human readability and version control. Binary data (health metrics) is converted to structured markdown tables.

### Data Sources

#### Health Wearable API

```
Endpoints:
  /recovery   -> recovery_score, resting_hr, hrv
  /sleep      -> sleep_score, total_hours, stage_breakdown
  /strain     -> strain_score, avg_heart_rate

Token Management:
  - OAuth2 with refresh token
  - Auto-refresh on 401
  - Fallback: manual re-auth flow
```

#### Calendar (Google Calendar API v3)

```
Scope: primary calendar, 7-day window
Output: events grouped by day, with time conflicts flagged
Multi-account: supports N accounts via separate OAuth credentials
```

#### Email (Gmail API v1)

```
Query: is:unread -category:promotions -category:social -category:updates
Output: sender (cleaned) + subject, max 15 per account
Purpose: surface urgent communications, not inbox management
```

#### Task Management (Sync API)

```
Pattern: full sync -> local snapshot -> structured markdown
Output: tasks grouped by domain/project hierarchy
Metadata preserved: priority, labels, due dates, descriptions
Incremental: sync token for delta updates
```

#### Messaging (Telethon / API client)

```
Pattern: incremental sync -> local SQLite -> query layer
Storage: SQLite for efficient querying (not markdown -- volume too high)
Queries: digest (14-day summary), export, statistics
Access: READ-ONLY. No write operations ever.
```

### Sync Architecture

```
                   FULL SYNC (first run)
                         |
                         v
            +------------------------+
            |  Source API (REST/Sync) |
            +------------------------+
                         |
                         v
            +------------------------+
            |   Local Storage        |
            |   (MD files / SQLite)  |
            +------------------------+
                         |
                         v
            +------------------------+
            | INCREMENTAL SYNC       |
            | (sync_token / offset)  |
            +------------------------+
                         |
                         v
            +------------------------+
            |   Query Layer          |
            |   (instant, from DB)   |
            +------------------------+
```

Key principle: **never hit the API for reads after initial sync.** All queries run against local storage.

---

## Agent Layer

### Agent Types

PYOS defines three agent archetypes. Each is implemented as a skill file (YAML frontmatter + markdown prompt) that the AI orchestrator executes.

#### 1. Morning Briefing Agent

**Purpose:** Generate a diagnostic daily focus by cross-referencing all data streams.

**Pipeline:**

```
Phase 0: Infrastructure check (permissions, connectivity)
Phase 1: Context load (identity, preferences, patterns -- silent)
Phase 2: Data pull (tasks, health, calendar, email, messaging -- silent)
Phase 3: Diagnosis (prioritization + cross-domain conflict detection)
Phase 4: Output (status block + diagnostic briefing)
```

**Cross-domain conflict detection matrix:**

| Stream A | Stream B | Conflict Pattern |
|----------|----------|-----------------|
| Tasks | Health | High workload planned but recovery is low |
| Tasks | Calendar | Deep work needed but meeting-heavy day |
| Tasks | Journal | Planned task matches yesterday's avoidance pattern |
| Tasks | Messaging | Active conversation thread with no follow-up task |
| Overdue | Priorities | Multiple overdue items in high-priority domain |
| Calendar | Calendar | Time conflicts across multiple accounts |
| Health | Journal | Low energy reported but ambitious plan |

**Prioritization algorithm:**

```
score = domain_weight * deadline_pressure * blocking_factor

Modulated by health:
  recovery < 33%  -> capacity = 1 task
  recovery 33-66% -> capacity = 2 tasks
  recovery > 66%  -> capacity = 3 tasks (max)
```

#### 2. Deep Research Pipeline

**Purpose:** Produce triangulated intelligence reports using multi-agent ensemble.

**Architecture: 3-Scout Ensemble**

```
Phase 0: Scope lock (clarify query, constraints, depth)
Phase 1: Decomposition (3-7 independent sub-questions)
Phase 2: Parallel scouts (3 agents, different reasoning styles)
Phase 3: Triangulation (cross-reference all streams)
Phase 4: Convergence check (quality gate)
Phase 5: Synthesis (structured report)
Phase 6: Fact-check & adversarial review
Phase 7: Save to disk with YAML frontmatter
```

**Scout reasoning styles:**

| Scout | Style | Focus |
|-------|-------|-------|
| A | Analytical | Definitions, taxonomies, meta-analyses, primary sources |
| B | Contrarian | Refutations, negative findings, minority views with evidence |
| C | Pragmatic | Implementation, cost-effectiveness, case studies, benchmarks |

**Source hierarchy:**

```
Tier 1 (highest): Peer-reviewed papers, official docs, regulatory filings, raw data
Tier 2 (good):    Established media, industry reports, expert interviews
Tier 3 (corroboration only): Blog posts, forums, Wikipedia, press releases

Rule: No load-bearing claim rests on Tier 3 alone.
```

**Convergence scoring:**

```
Finding in 3/3 scouts -> HIGH confidence
Finding in 2/3 scouts -> MEDIUM confidence
Finding in 1/3 scouts -> LOW confidence, needs corroboration
Scouts contradict     -> FLAG explicitly, present both sides

Agreement rate >= 0.70 -> proceed to synthesis
Agreement rate 0.50-0.69 -> targeted re-search on contested claims
Agreement rate < 0.50 -> flag entire topic as genuinely uncertain
```

**Depth-first recursion:**

Each scout performs recursive search:
```
Initial search -> extract findings -> identify GAPS ->
  generate follow-up queries -> search again (max 2 levels)
```

#### 3. Project Manager Agent

**Purpose:** Maintain project knowledge base, detect gaps, provide strategic intelligence.

**Commands:**

| Command | Function |
|---------|----------|
| `intake` | Scan project directory, process new files, update knowledge index |
| `next` | Prioritize next action with full context |
| `gaps` | Detect knowledge gaps and unverified assumptions |
| `lens` | Multi-perspective strategic analysis |
| `status` | Full cycle: intake -> gaps -> lens -> next |

**Two-layer intelligence:**

```
Layer 1 -- Technical Knowledge Management:
  - File scanning and classification (PDF, MD, HTML)
  - Fact extraction (key facts, people, decisions, deadlines)
  - Cross-document connection mapping
  - State tracking via index files

Layer 2 -- Strategic Intelligence:
  - Contradiction detection across documents
  - Industry best-practice gap analysis
  - Risk flagging (regulatory, financial, operational)
  - Blind spot identification (what's NOT mentioned but should be)
  - Personal pattern matching (avoidance, comfort zone detection)
```

**File processing pipeline:**

```
New file detected
     |
     v
Classify type (presentation, regulatory, financial, proposal, etc.)
     |
     v
Extract structured data:
  - Key facts (5-10 bullets)
  - People mentioned + roles
  - Decisions/commitments
  - Deadlines
  - Open questions
  - Connections to other documents
     |
     v
Layer 2 enrichment:
  - Check against domain context
  - Flag contradictions with existing knowledge
  - Industry lens analysis
  - Blind spot detection
     |
     v
Update state files:
  - CONTEXT_INDEX.md (what's been processed)
  - GAPS.md (new questions discovered)
  - ROADMAP.md (implied tasks, marked for review)
```

#### 4. Medical Research Ensemble

**Purpose:** Produce evidence-graded medical/health research through adversarial multi-cycle ensemble.

**Architecture: 3-Cycle Adversarial Ensemble**

```
+========================================================================+
|                        MEDICAL RESEARCH ENSEMBLE                        |
|                                                                         |
|  CYCLE 1: DISCOVERY                                                     |
|  +----------------+  +----------------+  +----------------+             |
|  | Scout          |  | Scout          |  | Scout          |             |
|  | (Analytical)   |  | (Contrarian)   |  | (Mechanistic)  |             |
|  | [BALANCED]     |  | [BALANCED]     |  | [BALANCED]     |             |
|  +-------+--------+  +-------+--------+  +-------+--------+             |
|          |                    |                    |                     |
|  +-------+--------+  +-------+--------+                                 |
|  | Scout          |  | Interaction    |                                 |
|  | (Pragmatic)    |  | Mapper         |                                 |
|  | [BALANCED]     |  | [BALANCED]     |                                 |
|  +-------+--------+  +-------+--------+                                 |
|          |____________________|____________________|                    |
|                               |                                         |
|                               v                                         |
|  CYCLE 2: ADVERSARIAL                                                   |
|  +----------------+  +----------------+  +----------------+             |
|  | CRITIC         |  | Statistician   |  | Deep Diver     |             |
|  | [DEEP]         |  | [BALANCED]     |  | [DEEP]         |             |
|  | *QUALITY GATE* |  |                |  | (if contested) |             |
|  +-------+--------+  +-------+--------+  +-------+--------+             |
|          |____________________|____________________|                    |
|                               |                                         |
|                               v                                         |
|  CYCLE 3: CONVERGENCE                                                   |
|  +----------------+  +----------------+  +----------------+             |
|  | Domain         |  | Synthesizer    |  | FACT CHECKER   |             |
|  | Reviewer(s)    |  | [DEEP]         |  | [FAST]         |             |
|  | [DEEP]         |  |                |  | *QUALITY GATE* |             |
|  +-------+--------+  +-------+--------+  +-------+--------+             |
|          |____________________|____________________|                    |
|                               |                                         |
|                               v                                         |
|  +----------------------------------------------------------------+    |
|  |                    ENSEMBLE REPORT                              |    |
|  |  - Evidence-graded findings (GRADE-inspired)                    |    |
|  |  - Safety profiles by population                                |    |
|  |  - Interaction matrix with severity                             |    |
|  |  - Dosage recommendations with evidence backing                 |    |
|  |  - Convergence rate + quality gate status                       |    |
|  +----------------------------------------------------------------+    |
+=========================================================================+
```

**Model tier routing (token optimization):**

| Tier | Model Class | Used For | Est. Tokens |
|------|------------|----------|-------------|
| FAST | Haiku-class | Verification, formatting, simple lookups | ~4K |
| BALANCED | Sonnet-class | Search, extraction, summarization | ~15K |
| DEEP | Opus-class | Synthesis, adversarial review, complex reasoning | ~30K |

**8 specialized roles:**

| Role | Cycle | Model Tier | Quality Gate? |
|------|-------|-----------|---------------|
| Scout (x4 with different reasoning styles) | Discovery | BALANCED | No |
| Interaction Mapper | Discovery | BALANCED | No |
| Critic | Adversarial | DEEP | Yes (mandatory) |
| Statistician | Adversarial | BALANCED | No |
| Deep Diver | Adversarial | DEEP | Conditional |
| Domain Reviewer | Convergence | DEEP | No |
| Synthesizer | Convergence | DEEP | No |
| Fact Checker | Convergence | FAST | Yes (mandatory) |

**Medical-specific outputs:**
- Evidence grading (GRADE-inspired): Strong > Moderate > Limited > Very Limited > Insufficient
- Safety profiles per population (healthy adults, elderly, renal patients, etc.)
- Interaction matrix (drug-nutrient-condition) with severity grading
- Dosage recommendations with evidence backing and population context
- Mandatory medical disclaimer on all outputs

#### 5. Strategic Project Manager

**Purpose:** Two-layer project management: technical knowledge management + strategic intelligence.

**Architecture:**

```
+=========================================================================+
|                     STRATEGIC PROJECT MANAGER                            |
|                                                                          |
|  COMMANDS:                                                               |
|  +--------+  +--------+  +--------+  +--------+  +--------+            |
|  | intake |  |  next  |  |  gaps  |  |  lens  |  | status |            |
|  +---+----+  +---+----+  +---+----+  +---+----+  +---+----+            |
|      |           |           |           |           |                   |
|      +-----------|-----------|-----------|-----------|                   |
|                  |           |           |           |                   |
|  LAYER 1: TECHNICAL KM                                                   |
|  +----------------------------------------------------------------+     |
|  |                                                                 |     |
|  |  scan directory -> classify files -> extract structured data    |     |
|  |                                                                 |     |
|  |  Extraction per document:                                       |     |
|  |    - Key facts (5-10 bullets)                                   |     |
|  |    - People mentioned + roles                                   |     |
|  |    - Decisions/commitments with dates                           |     |
|  |    - Deadlines                                                  |     |
|  |    - Open questions                                             |     |
|  |    - Connections to other documents                              |     |
|  |                                                                 |     |
|  |  State files: CONTEXT_INDEX.md, GAPS.md, ROADMAP.md            |     |
|  +----------------------------------------------------------------+     |
|                  |                                                       |
|                  v                                                       |
|  LAYER 2: STRATEGIC INTELLIGENCE                                         |
|  +----------------------------------------------------------------+     |
|  |                                                                 |     |
|  |  Contradiction detection (cross-document)                       |     |
|  |  Risk flagging (regulatory, financial, operational)             |     |
|  |  Blind spot identification (what's NOT mentioned)               |     |
|  |  Implied task generation (from analysis)                        |     |
|  |                                                                 |     |
|  |  3-LENS ANALYSIS:                                               |     |
|  |  +------------------+ +------------------+ +------------------+ |     |
|  |  | Industry Expert  | | Red Team         | | Pattern Matcher  | |     |
|  |  | - best practices | | - failure modes  | | - historical     | |     |
|  |  | - benchmarks     | | - adversarial    | |   analogies      | |     |
|  |  | - what leaders   | |   scenarios      | | - phase-typical  | |     |
|  |  |   do differently | | - single points  | |   mistakes       | |     |
|  |  |                  | |   of failure      | | - success factors| |     |
|  |  +------------------+ +------------------+ +------------------+ |     |
|  +----------------------------------------------------------------+     |
|                  |                                                       |
|                  v                                                       |
|  PRIORITIZATION ENGINE                                                   |
|  +----------------------------------------------------------------+     |
|  |  score = urgency * impact * unblocking * (1/effort) * alignment |     |
|  |                                                                 |     |
|  |  Weights: urgency=2.0, impact=1.5, unblocking=1.8,            |     |
|  |           effort=0.8 (inverted), alignment=1.0                  |     |
|  |                                                                 |     |
|  |  Output: ranked task list, top 3 with explanations             |     |
|  +----------------------------------------------------------------+     |
+=========================================================================+
```

**Gap detection:**

| Gap Type | Description | Example |
|----------|------------|---------|
| MISSING_DATA | Expected document/data not present | No competitor analysis found |
| UNVERIFIED | Claim exists without supporting evidence | Revenue projection without model |
| CONTRADICTED | Two sources disagree | Different timelines in different docs |
| OUTDATED | Information older than threshold | Market data > 6 months old |
| INCOMPLETE | Partial information available | Budget with no cost breakdown |
| ASSUMED | Implicit assumption not validated | "Permits will be granted" |

**Document type classification:**

Files are classified using keyword matching on filename and content preview: presentation, regulatory, financial, proposal, technical, legal, communication, research, planning.

**How it fits together:**

The Strategic PM integrates with other PYOS agents:
- Morning Briefing consumes the PM's task list and gap analysis
- Research Pipeline can be triggered by gaps the PM identifies
- Medical Ensemble can be triggered for health-related project gaps
- All outputs feed back into the PM's knowledge index

---

## Prompt Engineering Patterns

### 1. Weighted Scoring Prompts

Instead of asking an LLM to "prioritize," provide an explicit scoring formula:

```
score = weight_A * factor_B * multiplier_C

weight_A: [defined enum with numerical values]
factor_B: [defined enum with numerical values]
multiplier_C: [defined enum with numerical values]
```

This constrains the LLM to systematic evaluation rather than vibes-based ranking.

### 2. Perspective Multiplication (STORM Method)

For complex topics, simulate multiple expert viewpoints to avoid blind spots:

```
economist:    "What's the market size? Unit economics?"
practitioner: "What actually works in practice?"
regulator:    "What's the legal landscape?"
skeptic:      "What's the failure rate? What do critics say?"
```

Each perspective generates its own questions, ensuring comprehensive coverage.

### 3. Adversarial Self-Review

Every research output runs through a mandatory checklist:

```
- [ ] Every load-bearing claim has 2+ sources?
- [ ] Counter-evidence was actively sought?
- [ ] Source hierarchy respected?
- [ ] Confidence levels honest (not inflated)?
- [ ] Dates checked (no stale data as current)?
- [ ] Unknowns stated explicitly (not hidden)?
```

### 4. Three-Level Reading

For qualitative analysis (journal entries, meeting notes), read on three levels:

```
Level 1 (Surface):  What is literally stated
Level 2 (Subtext):  What truth is being avoided, what role is being protected
Level 3 (Meta):     What pattern is trying to emerge, what assumption is crumbling
```

Respond from levels 2 and 3. Level 1 is what the user already knows.

### 5. Anti-Maximizer Guards

Explicit prompt instructions to prevent over-optimization:

```
MAX 3 tasks in "DO TODAY". Two = ideal. One = OK if heavy.
"DON'T TOUCH TODAY" section = protection against doing everything.
If recovery is red and plan has 5 tasks -> "pick one, the rest is illusion of control."
```

### 6. Conflict Detection Templates

Structure cross-domain analysis as explicit intersection checks:

```
stream_A x stream_B -> what friction pattern to look for
```

This turns vague "holistic analysis" into systematic conflict detection.

---

## Integration Patterns

### OAuth2 Token Management

```python
def get_token(credential_path: str) -> str:
    """
    1. Load stored token
    2. Check expiry
    3. If expired: use refresh_token to get new access_token
    4. If refresh fails: prompt for manual re-auth
    5. Save updated token
    """
```

Key learnings:
- Some APIs require `client_secret_post` (in body), not `client_secret_basic` (in header)
- Python's urllib may fail with certain TLS configurations -- httpx is more reliable
- Always request `offline` scope to get refresh tokens

### Multi-Account Support

```python
def pull_data(account_ids: list[str]) -> list[AccountData]:
    """
    Each account has its own OAuth credentials.
    Pull in sequence (not parallel) to avoid rate limits.
    Merge results with account labels for attribution.
    """
```

### Error Handling Philosophy

```
API returns error    -> log, skip this source, continue with others
Token expired        -> auto-refresh, retry once
Auth completely dead -> note in output ("source unavailable"), don't block briefing
Data is stale        -> include with staleness warning
No data at all       -> assume medium baseline, proceed
```

The system should always produce output, even with partial data. A briefing with 3/5 sources is better than no briefing.

---

## Skill System Architecture

Skills are the agent definitions. Each skill is a markdown file with YAML frontmatter:

```yaml
---
name: skill-name
description: What this skill does
user-invocable: true
allowed-tools: WebSearch, WebFetch, Agent, Read, Write, Bash
---

# Skill prompt content here
[Full prompt with phases, rules, output format]
```

Skills are loaded on-demand by the AI orchestrator. They define:
- What tools the agent can use
- The full execution pipeline (phases/steps)
- Output format and quality gates
- Style and tone rules
- Error handling and fallback behavior

### Skill Composition

Skills can invoke other skills:
```
/session-start -> calls morning_pull.py -> reads task_snapshot ->
  applies prioritization prompt -> generates daily_focus
```

This creates composable agent pipelines without hardcoded dependencies.

---

## File System as State

PYOS uses the file system as its primary state store:

```
State File              Purpose                     Updated By
-----------             -------                     ----------
outputs/daily_focus.md  Today's priorities          Morning briefing agent
outputs/task_snapshot.md Current task state          Task sync script
outputs/morning_data.md Raw data pull               Morning pull script
tracks/context.md       Domain weights & rules      Manual (lifecycle changes)
tracks/journal.md       Evening reflections         Journal agent
research/*.md           Saved research reports      Research pipeline
*/CONTEXT_INDEX.md      Project knowledge base      PM agent (intake)
*/GAPS.md               Knowledge gaps              PM agent (gaps)
*/ROADMAP.md            Project roadmap             PM agent (intake/next)
```

**Why files, not a database?**
- Human-readable without tooling
- Version-controlled (git)
- Grep-able across the entire system
- No schema migrations
- AI agents read/write markdown natively
- Exception: messaging sync uses SQLite because volume demands efficient querying

---

## Deployment

Currently runs as a local system:
- Python scripts triggered by cron or on-demand
- Claude Code as the AI orchestrator (interactive CLI)
- All data stored locally (no cloud dependencies beyond API calls)

Future considerations:
- Mobile bot for voice access (voice -> STT -> task creation)
- VPS deployment for 24/7 bot availability
- Scheduled cron jobs for data pulls
