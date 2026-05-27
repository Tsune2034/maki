# MAKI: A PLC-Inspired Agent Kernel Intelligence for Autonomous AI Systems

**Author:** Daisuke Tsunemori  
**Affiliation:** Independent Researcher  
**Date:** 2026-05-27  
**Version:** Draft v0.1

---

## Abstract

We present MA Agent Kernel Intelligence (MAKI), a novel AI agent kernel architecture inspired by Programmable Logic Controller (PLC) design philosophy. Existing agent operating systems such as AIOS (arXiv:2403.16971) adopt traditional OS scheduling concepts (FIFO/RR queues) to manage LLM-based agents. In contrast, MAKI transfers the deterministic scan-cycle loop, changeover-contact (C-contact) failsafe switching, Emergency Off (EMO) bus, and EtherCAT-style frame chaining from industrial control systems directly into the AI agent kernel layer. Experimental results over N=60 runs (success rate 100%, bilingual JA/EN comparison) demonstrate that MAKI achieves stable, reproducible agent execution with low token variance (CV = 2.6–4.9%). Furthermore, English-language tasks consume 22.5% fewer tokens than Japanese-language tasks, providing an empirical optimization guideline for multilingual deployments. To our knowledge, MAKI is the first AI agent kernel architecture designed from PLC engineering principles, offering deterministic control semantics absent in prior LLM-based agent systems.

---

## 1. Introduction

The rapid proliferation of large language model (LLM)-based agent frameworks has created a demand for kernel-level resource management and execution control. AIOS (Mei et al., 2024) established the concept of an LLM Agent Operating System by introducing an AIOS kernel with scheduling, context management, memory management, and access control components. However, AIOS scheduling is based on FIFO and round-robin (RR) disciplines inherited from conventional operating systems—disciplines designed for deterministic, non-probabilistic tasks, whereas LLM inference is inherently non-deterministic and latency-variable.

Industrial control systems, in particular Programmable Logic Controllers (PLCs), have addressed deterministic real-time control of non-deterministic physical processes for over five decades. The PLC scan cycle—a fixed-interval loop consisting of input scan, program execution, and output update—provides a deterministic execution boundary around non-deterministic physical sensor inputs. PLC design also codifies failsafe patterns: changeover contacts (C-contacts) that switch between a primary contact (A-contact) and a normally-closed backup contact (B-contact) upon fault detection, and Emergency Off (EMO) buses that propagate stop signals across all process chambers simultaneously.

We propose MA Agent Kernel Intelligence (MAKI), which transfers these PLC engineering principles to the AI agent kernel domain. MAKI wraps non-deterministic LLM inference inside a deterministic scan-cycle loop, implements C-contact switching between LLM backends (A-contact: OpenRouter/GPT-4o; B-contact: Gemini CLI) for failsafe fallback while preserving agent persona, and implements a singleton EMO Bus for system-wide agent halt propagation. Agent chain execution follows an EtherCAT-style frame model in which a data frame passes through each agent node and returns to the kernel with accumulated results—a pattern analogous to the EtherCAT distributed clock frame in industrial fieldbus networks.

The primary contributions of this paper are:

1. **PLC-to-AI kernel transfer**: To our knowledge, the first formalization of PLC scan cycle, C-contact, EMO, and EtherCAT frame concepts as an AI agent kernel architecture.
2. **Empirical stability evaluation**: N=60 runs demonstrating 100% success rate and low CV (2.6–4.9%) across both Japanese and English task languages.
3. **Bilingual token efficiency finding**: English-language prompts reduce total token consumption by 22.5% relative to semantically equivalent Japanese prompts on GPT-4o, providing an actionable optimization guideline.

---

## 2. Related Work

### 2.1 AI Agent Operating Systems

AIOS (Mei et al., 2024, arXiv:2403.16971) is the most directly related prior work. AIOS introduces an LLM-specific kernel layer providing agent scheduling (FIFO/RR), context management, memory management, storage management, tool management, and access control. AIOS was accepted at COLM 2025 and represents the state of the art in agent OS design. MAKI differs from AIOS in its scheduling discipline (scan-cycle vs. FIFO/RR), failsafe architecture (C-contact vs. none), and emergency stop mechanism (EMO Bus vs. none).

### 2.2 PLC and AI Integration

Agents4PLC (arXiv:2410.14209) and related works (arXiv:2412.02410) use LLM-based agents to *generate* PLC code—the direction is AI→PLC. MAKI operates in the opposite direction: PLC design philosophy→AI kernel. These two research lines are complementary but address fundamentally different problems.

### 2.3 Deterministic Agent Architectures

Bhattarai and Vu [2026] argue that cascading hallucination amplification in multi-step agent systems necessitates deterministic boundaries. MAKI's scan-cycle kernel directly instantiates this requirement: the kernel boundary is a fixed-interval scan loop that gates all agent activation. Wen et al. [2026] propose a governance-first execution architecture with reactive risk monitoring; MAKI's approach is proactive—the scan cycle itself enforces governance at every iteration, rather than observing state transitions after the fact.

### 2.4 Real-Time and Deterministic AI Execution

Rosen and Rosen [2026] address reproducibility via execution lineage graphs. MAKI addresses reproducibility via fixed-interval scan cycles and run-level logging (EQ log + Process log + Trend log), achieving CV < 5% across N=60 repeated runs of identical tasks.

---

## 3. MAKI Architecture

MAKI is structured in four layers: (1) the Scan-Cycle Kernel, (2) the Priority Ladder, (3) the C-Contact Switching Layer, and (4) the EtherCAT Frame Chain.

### 3.1 Scan-Cycle Kernel

The kernel executes a fixed-interval scan loop (default SCAN_INTERVAL = 1.0 s) analogous to the PLC scan cycle. Each scan evaluates five rungs in priority order:

- **Rung 0 (EMO)**: If EMO Bus is active, halt all agents immediately.
- **Rung 1 (Legal Interlock)**: If a legal hold flag is set, suspend non-exempt agents.
- **Rung 2 (Timeout)**: Agents exceeding their allocated scan budget receive a budget warning.
- **Rung 3 (Cost)**: Agents whose token consumption exceeds `cost_budget` are downgraded to sleeping state.
- **Rung 4 (Priority Scheduler)**: Remaining agents are evaluated by priority: `emo(0) > legal_hold(1) > running(2) > ready(3) > sleeping(4)`.

This rung structure mirrors PLC Ladder Logic, where higher-priority rungs preempt lower-priority rungs within a single scan. The result is a deterministic control boundary around non-deterministic LLM inference.

### 3.2 Priority Ladder

Agent states follow the Priority Ladder:

```
EMO (0) → Legal Interlock (1) → Running (2) → Ready (3) → Sleeping (4)
```

State transitions are governed by token budget consumption, task completion, and EMO Bus status. This state machine is inspired by PLC program scan state management, where each I/O module reports its status before the program rung executes.

### 3.3 C-Contact Switching (Failsafe Fallback)

Each agent is assigned an initial contact point:

- **A-contact**: OpenRouter API (GPT-4o). Primary execution path.
- **B-contact**: Gemini CLI (local). Normally-closed backup, activated on A-contact failure.

Upon A-contact failure (API timeout, quota exhaustion, or output length below threshold), the kernel invokes `AgentContext.switch_contact("B", reason=...)`, preserving the agent's persona and memory state while redirecting inference to the B-contact backend. This pattern is directly derived from the PLC changeover contact (C-contact), which provides a maintained signal path on primary relay failure.

### 3.4 EMO Bus

The EMO Bus is a process-scoped singleton (`EMO_BUS = EMOBus()`) that propagates an emergency stop signal to all registered agents. It can be triggered by:

- Both A-contact and B-contact failure on any agent.
- Explicit operator invocation (`EMO_BUS.trigger(reason)`).

Once triggered, the EMO Bus can only be released by an authorized operator (`Tsune2034`), preventing automatic restart. This mirrors industrial EMO circuit design, where emergency stops require deliberate human intervention to clear.

### 3.5 EtherCAT Frame Chain

Agent chain execution follows an EtherCAT-style frame model. A `frame` dictionary is initialized at the kernel and passed sequentially through each agent node (researcher → critic → ...). Each agent writes its output to a designated slot in the frame (`frame["slots"]["researcher"] = output`), and the kernel collects the completed frame at chain end. This pattern mirrors EtherCAT's distributed clock frame, which passes through each node on the fieldbus ring and returns to the master with accumulated process data.

**Note (analogy scope)**: The EtherCAT frame chain in MAKI is an *architectural analogy* — it captures the conceptual pattern of sequential, accumulative data passing through a node chain. MAKI does not implement the EtherCAT industrial fieldbus protocol (IEC 61158-12), does not use EtherCAT hardware, and no EtherCAT protocol overhead is measured in this paper. The analogy is used solely to describe the kernel-level frame-passing design pattern.

### 3.6 Logging Architecture

MAKI implements a three-tier logging system inspired by semiconductor process equipment logging conventions:

- **EQ Log** (permanent): System-level events (EMO triggers, contact switches, kernel start/stop).
- **Process Log** (30-day rotation, 90-day deletion): Per-agent run records (tokens, elapsed time, score).
- **Trend Log** (CSV): Per-scan-cycle statistics (agent state counts, cost, CIIE score).

---

## 4. Experimental Evaluation

### 4.1 Setup

All experiments use the MAKI kernel with:
- A-contact: OpenRouter API, model `openai/gpt-4o`, max_tokens=400
- B-contact: Gemini CLI (local)
- Agents: researcher (budget=8,000 tokens) → critic (budget=5,000 tokens)
- Warmup: 3 dummy scans before data collection (to eliminate first-effect bias)

Experiments were conducted by Tsune2034. All raw data and code are available at: `https://github.com/Tsune2034/maki`

### 4.2 Fixed-Task Stability (N=30, Japanese)

To evaluate reproducibility, we ran N=30 identical runs of the following fixed task (Japanese):

> "PLCスキャンサイクルをAIエージェントカーネルのループに転用する設計は有効か？根拠を含めて100字以内で答えてください。"

Results are shown in Table 1.

**Table 1: Fixed-Task Stability (N=30, Japanese)**

| Metric | Mean | SD (population, N=30) | CV% | Min | Max |
|---|---|---|---|---|---|
| researcher tokens | 361.6 | 6.4 | 1.8% | 348 | 373 |
| critic tokens | 504.9 | 33.3 | 6.6% | 427 | 562 |
| total tokens | 866.5 | 35.8 | 4.1% | 788 | 922 |

Success rate: 100% (30/30) on this single controlled task. A-contact used exclusively. EMO Bus: not triggered. First-effect bias: not detected (warmup effective). **Note**: This 100% rate reflects kernel stability for a single, short, well-specified task — it is a proof-of-concept validation, not a claim of general reliability across arbitrary task domains.

Figure 1 shows the per-run token consumption for both agents across N=30 runs, illustrating the low variance of the researcher agent (CV = 1.8%) relative to the critic agent (CV = 6.6%). The critic's higher variance is consistent with the variable complexity of evaluation outputs.

![Figure 1: Per-Run Token Consumption (N=30, Fixed Task, Japanese)](figures/figure1_fixed_task.png)

### 4.3 Bilingual Comparison (N=30: JA×15 + EN×15)

To evaluate language dependency, we ran N=15 runs each for semantically equivalent Japanese (JA) and English (EN) prompts:

- **JA**: "PLCスキャンサイクルをAIエージェントカーネルのループに転用する設計は有効か？根拠を含めて100字以内で答えてください。"
- **EN**: "Is it effective to repurpose PLC scan cycles as the main loop of an AI agent kernel? Answer in under 100 characters with reasoning."

Results are shown in Table 2.

**Table 2: Bilingual Comparison (N=15 per language)**

| Metric | JA (mean) | EN (mean) | Difference |
|---|---|---|---|
| researcher tokens | 361.7 | 297.6 | **−17.7%** |
| researcher CV% | 2.2% | 0.6% | EN more stable |
| critic tokens | 511.3 | 379.1 | **−25.8%** |
| critic CV% | 7.7% | 4.4% | EN more stable |
| total tokens | 872.9 | 676.7 | **−22.5%** |
| total CV% | 4.9% | 2.6% | EN more stable |
| researcher elapsed (s) | 2.2 | 1.7 | −23% |

Success rate: 100% (15/15) for both languages on this single controlled task. Figure 2 shows the token distribution comparison between JA and EN runs.

![Figure 2: Token Consumption — Japanese vs English (N=15 each)](figures/figure2_bilingual.png)

A Welch two-sample t-test comparing total tokens (JA vs. EN) yields t(18.6)=16.44, p<0.001, confirming the 22.5% token reduction is statistically significant. The magnitude of the difference (SD_JA=42.8, SD_EN=17.5) reflects not only tokenization differences but also output verbosity: English-language GPT-4o responses to this task were shorter and more uniform.

The 22.5% token reduction for English inputs is consistent with GPT-4o's training data composition, where English represents a larger fraction of the training corpus, resulting in more compact tokenization of semantically equivalent content. **Note**: This finding is based on a single JA/EN task pair; generalizability across diverse task types requires multi-task replication. This finding provides a practical guideline: for cost-sensitive MAKI deployments, English prompts should be preferred when bilingual output quality is acceptable.

---

## 5. Discussion

### 5.1 MAKI vs. AIOS

The key architectural distinction between MAKI and AIOS (Mei et al., 2024) lies in the scheduling and failsafe layers. AIOS adopts FIFO/RR scheduling from conventional OS design—a reasonable first approximation, but one that inherits the assumption of deterministic, uniform-latency tasks. LLM inference violates this assumption: response latency varies by 1–10× across runs for identical prompts (as observed in our experiments: researcher elapsed range 1.6–7.8 s). MAKI's scan-cycle kernel does not attempt to predict LLM latency; instead, it enforces a fixed-interval governance boundary that treats LLM inference as a black-box I/O device—exactly as PLCs treat physical sensors.

AIOS does not define a failsafe switching mechanism or an emergency stop bus. MAKI's C-contact and EMO Bus provide these properties, enabling graceful degradation (A→B contact) and hard stop (EMO) without manual intervention at the kernel level.

### 5.2 Determinism and Reproducibility

Across N=60 runs of a single controlled task, MAKI achieved 100% success rate and CV < 5% for total token consumption. This reproducibility is attributable to the warmup protocol (3 dummy scans eliminating first-effect bias, validated in the N=50 qualification run) and the fixed system prompt architecture (EDS files: `skills/researcher.md`, `skills/critic.md`), which constrains output format and length. These results constitute a proof-of-concept validation of the PLC-to-AI transfer architecture; generalizability to diverse task domains is deferred to Phase 2 multi-task evaluation.

### 5.3 Control Architecture Evolution: From Cascade to Ratio-Mix

The current MAKI v0.1 kernel operates in a **cascade control** mode: the kernel (outer loop) monitors total token consumption while individual agents (inner loops) are governed by their own `cost_budget`. This two-level hierarchy — outer kernel TC, inner agent TC — is the direct equivalent of cascade temperature control in semiconductor process equipment, where an outer thermocouple governs an inner heater in a two-stage feedback loop.

Semiconductor process engineering distinguishes three control modes, each appropriate to different process regimes:

**Feedforward (FF) control** — high-speed on/off switching (SSR-type). MAKI's current qualification protocol (warmup scans, PRE/POST check) is feedforward: conditions are established *before* process execution begins, not corrected in response to output error. C-contact switching is also feedforward: upon A-contact failure, the kernel switches to B-contact without waiting for output quality assessment.

**Feedback (PID) control** — error-driven correction after each measurement. MAKI does not yet implement scan-to-scan feedback: if token consumption in scan N exceeds target, no automatic correction is applied to scan N+1. This is the primary open-loop gap in the current implementation.

**Ratio-Mix control** — simultaneous combination of FF, FB, and cascade control, weighted by process regime. In semiconductor thermal control, ratio-mix is required when multiple interacting process variables (temperature, pressure, plasma power, susceptor gap) must be co-regulated. The equivalent in MAKI is a kernel managing multiple parallel agent chains simultaneously, where each chain's token rate, latency, and output quality must be jointly optimized.

**Design recommendation for MAKI Stage 6:** The current single-chain cascade architecture is appropriate for sequential agent pipelines (researcher → critic). When the kernel scales to manage N parallel chains — the Agent OS stage — ratio-mix control becomes necessary. The kernel must simultaneously apply:
- FF pre-conditioning (warmup, EDS file loading) per chain
- FB token-rate correction scan-to-scan per agent
- Cascade outer/inner budget allocation across chains
- Ratio weighting between chains based on task priority (Priority Ladder)

This evolution from cascade to ratio-mix is the kernel-level equivalent of semiconductor cluster tool integration: individual PM-level control (cascade) is insufficient once multiple PMs operate concurrently within a shared vacuum environment.

### 5.4 Development Methodology and Future Roadmap

MAKI v0.1 was developed using an **exploration-first methodology**: implement, qualify, measure, then refine. This approach is appropriate for initial architecture validation — analogous to characterizing a new semiconductor process by running wafers and measuring film properties before establishing a formal process model. The result is a validated baseline (N=60, 100% success rate, CV < 5%) that confirms the PLC-to-AI transfer concept.

The next development phase, however, requires a **theory-first methodology**: define the control model formally, validate it via simulation, then implement. This transition is necessary for the following reasons:

1. **Complexity threshold**: Ratio-mix control combining FF, FB, and cascade components cannot be reliably tuned by empirical trial-and-error — parameter interactions require model-based analysis.
2. **Kernel root risk**: The scan-cycle kernel is the architectural root. Errors discovered during implementation of multi-chain parallel execution require changes to the kernel core, which is high-cost to retrofit.
3. **Semiconductor precedent**: Complex multi-step processes (cluster tool integration, multi-layer film stacks) are universally preceded by TCAD (Technology Computer-Aided Design) simulation in the semiconductor industry. The MAKI equivalent is a kernel simulator that replaces LLM inference with deterministic mocks.

**Proposed Phase 2 roadmap:**

*Step 1 — Formal control model*: Define FF, FB, cascade, and ratio-mix control equations for the MAKI scan kernel. Specify transition conditions between control modes (e.g., when chain count N > 1, shift from cascade to ratio-mix).

*Step 2 — MAKI Simulator*: Replace LLM backends with mock agents (deterministic latency and token profiles derived from N=60 empirical data). Run 10,000+ simulated scans to:
- Find optimal PID parameters (Kp, Ki, Kd) for token-rate feedback
- Predict throughput and EMO propagation latency under N=4, 8 parallel chains
- Optimize ratio-mix weights for Priority Ladder state distributions

*Step 3 — Prior art and literature review*: Before implementation, conduct a targeted search for related work on ratio-mix control in AI systems, multi-agent scheduling with feedback, and any concurrent MAKI-equivalent architectures. This step is non-optional: discovering a conflicting prior implementation after coding the kernel core requires a costly rework of the architectural root. The semiconductor industry equivalent is patent clearance before committing to a new process module design — skipping it risks complete redesign at the integration stage.

*Step 4 — Validated implementation*: Apply simulator-verified parameters and prior-art-cleared design decisions to project.yaml and implement multi-chain parallel execution against the validated control model.

This methodology — exploration-first for v0.1, theory-first for v0.2 — mirrors the two-phase qualification protocol already embedded in MAKI's design: dummy runs establish the baseline (exploration), PRE/POST checks enforce the spec (theory-verified boundary conditions).

### 5.5 Limitations

Current MAKI implementation uses a single-threaded scan cycle; parallel agent execution within a single scan is not yet implemented. The EtherCAT frame chain is currently sequential (researcher → critic), and bidirectional communication between agents within a frame has not been evaluated. The kernel operates in open-loop (feedforward + cascade only); scan-to-scan feedback correction (PID equivalent) and ratio-mix control are planned for Phase 2 following the theory-first methodology described in Section 5.4.

**Single-task evaluation**: The N=60 experiments (N=30 stability + N=15+15 bilingual) use a single fixed task ("Is it effective to repurpose PLC scan cycles as the main loop of an AI agent kernel?"). The 100% success rate and CV metrics reflect kernel behavior for this specific task under identical conditions; they do not claim generality across arbitrary task domains. Multi-task validation with diverse goals is needed before claiming general kernel reliability.

**Single operator**: All N=60 runs were conducted by a single operator (the author). This introduces potential demand characteristics in task selection and data interpretation. Independent replication is required.

**No baseline comparison**: MAKI is not benchmarked against AIOS, LangChain, AutoGen, or any other agent framework. The architectural distinctions described in Section 5.1 are qualitative; no quantitative performance comparisons (throughput, latency, token efficiency, or task success rate on shared benchmarks) are provided in this paper. The absence of a baseline means that the 100% success rate and CV < 5% figures cannot be interpreted as improvements over any prior system — they characterize MAKI's behavior in isolation only. Quantitative comparative evaluation against AIOS and LangChain on standardized agent benchmarks is the highest-priority item for Phase 2.

---

## 6. Conclusion

We introduced MA Agent Kernel Intelligence (MAKI), the first AI agent kernel architecture derived from PLC engineering principles. MAKI's scan-cycle kernel, C-contact switching, EMO Bus, and EtherCAT frame chain together provide deterministic execution boundaries, failsafe fallback, and reproducible agent chain execution for LLM-based agents. Experimental evaluation over N=60 runs demonstrates 100% success rate and low token variance (CV 2.6–4.9%). The bilingual comparison reveals a 22.5% token efficiency advantage for English-language prompts on GPT-4o, providing a practical deployment guideline. MAKI complements existing agent OS architectures (particularly AIOS) by contributing industrial control system design semantics—determinism, failsafe, and emergency stop—to the AI agent kernel domain.

---

## References

- Mei, K., Li, Z., Xu, S., Ye, R., Ge, Y., and Zhang, Y. (2024). AIOS: LLM Agent Operating System. arXiv preprint arXiv:2403.16971. [COLM 2025]
- Chen, Y. et al. (2024). Agents4PLC: Automating Closed-loop PLC Code Generation and Verification in Industrial Control Systems using LLM-based Agents. arXiv preprint arXiv:2410.14209.
- Yang, D., Wu, A., Zhang, T., Zhang, L., Liu, F., Lian, X., Ren, Y., Tian, J., and Che, X. (2024). AutoPLC: Generating Vendor-Aware Structured Text for Programmable Logic Controllers. arXiv preprint arXiv:2412.02410.
- Bhattarai, M. and Vu, M. (2026). Trustworthy Agentic AI Requires Deterministic Architectural Boundaries. arXiv preprint arXiv:2602.09947.
- Wen, X., Zhao, Y., Xu, X., Chen, L., Xu, C., Chi, S., Ding, J., Li, Z., Li, H., Jiang, L., Liu, F., and Xu, Q. (2026). From Craft to Kernel: A Governance-First Execution Architecture and Semantic ISA for Agentic Computers. arXiv preprint arXiv:2604.18652.
- Rosen, J. and Rosen, S. (2026). From Agent Loops to Deterministic Graphs: Execution Lineage for Reproducible AI-Native Work. arXiv preprint arXiv:2605.06365.
- Tsunemori, D. (2026a). MA Runtime: A Multi-Agent Runtime with Hardware-Inspired Failsafe Architecture. Preprint. Retrieved from https://github.com/Tsune2034/ma-runtime
- Tsunemori, D. (2026b). Contradiction-Induced Idea Emergence (CIIE): Measuring Non-Linear Semantic Jumps in Human-AI Dialogue. Preprint. arXiv preprint arXiv:[TBD].

---

## Appendix A: Implementation Details

### A.1 File Structure

```
maki/
├── context_register.py    # AgentContext dataclass, Priority Ladder
├── emo_bus.py             # EMOBus singleton
├── kernel_scheduler.py    # 5-Rung scan-cycle kernel
├── maki_agent.py          # C-contact switching, LLM call wrappers
├── logger.py              # 3-tier logging (EQ/Process/Trend)
├── project.yaml           # Bin file (EDS-equivalent configuration)
├── skills/
│   ├── researcher.md      # EDS file: researcher agent
│   └── critic.md          # EDS file: critic agent
└── logs/
    ├── maki_eq.log
    ├── maki_process_{date}.log
    ├── maki_trend.csv
    ├── production_results.json        # N=30 fixed-task data
    └── production_bilingual_results.json  # N=30 bilingual data
```

### A.2 Configuration (project.yaml excerpt)

```yaml
project: kairox
version: "3.2"
kernel:
  scan_interval: 1.0
  max_agents: 8
  timeout_sec: 120
agents:
  - id: agent-001
    persona: "researcher: market research and information gathering"  # JA: 市場調査・最新情報収集
    skill: skills/researcher.md
    contact: A
    budget: 8000
  - id: agent-002
    persona: "critic: risk analysis and counterargument perspective"  # JA: リスク分析・陰の視点
    skill: skills/critic.md
    contact: A
    budget: 5000
```

### A.3 Qualification Protocol

Before production deployment, MAKI undergoes a four-phase qualification protocol derived from semiconductor process equipment qualification:

1. **Dummy Run (N=50)**: Warmup validation, first-effect detection threshold (>15% CV triggers re-warmup).
2. **PRE/POST Check**: Baseline metrics captured before and after a single-shot agent run; delta must remain within spec (tokens/scan ≤ 500, error rate ≤ 5%, log growth ≤ 200 KB, CV ≤ 20%).
3. **Training Phase** (`kernel_live.py`): Single real-task EtherCAT frame execution with human-readable output verification.
4. **Production Run** (`production_run.py`): N=30 repeated runs with statistical reporting.

This protocol ensures that MAKI's scan-cycle behavior is empirically validated before any production deployment.

---

## Appendix B: Semiconductor Process Engineering Analogies

This appendix provides a systematic mapping between semiconductor process engineering concepts and MAKI architectural components. The mapping is not merely metaphorical — each MAKI design decision was derived from the corresponding semiconductor engineering principle.

### B.1 ALD Cycle ↔ Scan Cycle

Atomic Layer Deposition (ALD) deposits precisely one atomic layer (≈1 Å) per cycle. Film thickness is therefore a linear function of cycle count, enabling exact thickness control via cycle number adjustment. MAKI adopts an equivalent model: each scan cycle executes exactly one agent task. Output quality accumulates across scans in a controllable, measurable manner. Token consumption per scan corresponds to deposition rate (Å/cycle); `cost_budget` corresponds to target film thickness.

**Practical consequence:** For a target output quality requiring T total tokens at a rate of t tokens/scan, the required scan count N = T/t — directly analogous to the ALD cycle calculation for a target film of thickness d at a deposition rate of r Å/cycle: N = d/r.

### B.2 CD Trim ↔ Prompt Uniformity Optimization

In semiconductor lithography, CD (Critical Dimension) trim removes material from patterned features to correct for within-wafer non-uniformity. A "mountain profile" (center-to-edge thickness variation) is flattened by timed trim etching before the next deposition step. MAKI's equivalent is system prompt (EDS file) optimization: when agent output shows systematic bias (e.g., critic outputs consistently exceeding the 3-point-limit specified in `skills/critic.md`), the EDS file is updated to "trim" the excess. The `max_tokens=400` parameter in `_call_openrouter()` functions as an etch-time controller — a hard upper bound on output volume equivalent to timed trim duration.

### B.3 Within-Wafer Uniformity ↔ Agent-Level CV

Within-wafer (WiW) uniformity measures the variation of a process metric (e.g., film thickness) across a single wafer. The MAKI equivalent is the coefficient of variation (CV) of token consumption across N runs of a single agent. Our experimental data shows:

- Researcher agent: CV = 2.2% (JA), 0.6% (EN) — high uniformity, stable process
- Critic agent: CV = 7.7% (JA), 4.4% (EN) — higher variation, rate-limiting step

The critic agent is the rate-limiting process module in the researcher→critic chain, analogous to the highest-variance chamber in a cluster tool defining system throughput.

### B.4 Process Module (PM) ↔ Agent, Process Integration ↔ Agent Chain

In semiconductor cluster tools, individual Process Modules (PMs) are first qualified independently, then integrated into a cluster (Process Integration). Each PM-to-PM handoff is governed by an integration protocol specifying wafer state, timing, and transfer parameters. MAKI implements the same two-level architecture:

- **PM level**: Each agent (`researcher`, `critic`) is independently qualified via `qualification_run.py` before integration.
- **Integration level**: The EtherCAT frame object (`frame["slots"]`) is the integration protocol — it carries agent outputs from PM to PM and returns accumulated results to the kernel, exactly as a cluster tool's robot arm carries wafers with their accumulated process history.

The `qualification_run.py` script is the virtual integration (virtual integ) step: a dummy-wafer equivalent run that validates PM-level behavior before committing to full cluster integration.

### B.5 RAMS ↔ MAKI Reliability Architecture

The RAMS framework (Reliability, Availability, Maintainability, Safety) is the standard evaluation framework for industrial equipment. Table B.1 maps each RAMS dimension to a MAKI component.

**Table B.1: RAMS ↔ MAKI Component Mapping**

| RAMS | Metric | MAKI Implementation |
|------|--------|---------------------|
| Reliability (R) | MTBF | N=60 zero-failure record; failure mode classification (Level 1–3) |
| Availability (A) | MTTR | Level 1 (C-contact): MTTR ≈ 0 s; Level 3 (EMO): MTTR = deliberate (human gate) |
| Maintainability (M) | MTTR, LRU | EDS files (SKILL.md) and project.yaml as LRUs; 3-tier log for fault diagnosis |
| Safety (S) | SIL | EMO Bus (hard stop) + Legal Interlock (regulatory hold) |

**OEE (Overall Equipment Effectiveness)** = Availability × Performance × Quality

- Availability: C-contact architecture eliminates Level 1 downtime (MTTR ≈ 0)
- Performance: Scan-cycle throughput (JA: 735 tasks/hr, EN: 923 tasks/hr)
- Quality: Success rate (100%) × (1 − CV) ≈ 95.1–97.4%

MAKI OEE (EN): 1.0 × 0.923 × 0.974 ≈ **89.9%**

### B.6 Graceful Degradation Ladder ↔ Alarm Level Classification

Semiconductor process equipment classifies alarms into severity levels: advisory → warning → interlock → EMO. Each level triggers a progressively more restrictive response. MAKI implements an equivalent degradation ladder:

```
Level 0 (Normal):   A-contact active, all agents running — full throughput
Level 1 (Advisory): A-contact timeout → C-contact switch — throughput maintained, contact logged
Level 2 (Warning):  cost_budget exceeded → agent sleeping — reduced throughput, no data loss
Level 3 (EMO):      Both contacts failed → EMO Bus active — full stop, human intervention required
```

This explicit degradation ladder — absent in all prior AI agent frameworks surveyed — ensures that MAKI fails predictably, in a controlled direction, rather than silently degrading or producing incorrect outputs under resource exhaustion.

---
