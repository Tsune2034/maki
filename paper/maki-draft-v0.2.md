# MAKI: A PLC-Inspired Agent Kernel for Autonomous AI Systems

**Author:** Daisuke Tsunemori  
**Affiliation:** Independent Researcher  
**Date:** 2026-05-28  
**Version:** v0.2  
**DOI:** 10.5281/zenodo.20416702  
**Repository:** https://github.com/Tsune2034/maki

---

## Abstract

We present MA Agent Kernel Intelligence (MAKI), a novel AI agent kernel architecture inspired by Programmable Logic Controller (PLC) design philosophy. Existing agent operating systems such as AIOS (arXiv:2403.16971) adopt traditional OS scheduling concepts (FIFO/RR queues) to manage LLM-based agents. In contrast, MAKI transfers the deterministic scan-cycle loop, changeover-contact (C-contact) failsafe switching, Emergency Off (EMO) bus, and EtherCAT-style frame chaining from industrial control systems directly into the AI agent kernel layer. Experimental results over N=60 runs (success rate 100% on a single controlled task, bilingual JA/EN comparison) demonstrate that MAKI achieves stable, reproducible agent execution with low token variance (CV = 2.6–4.9%). Furthermore, English-language tasks consume 22.5% fewer tokens than Japanese-language tasks (t(18.6)=16.44, p<0.001, Cohen's d=6.00), providing an empirical optimization guideline for multilingual deployments. To the best of our knowledge, MAKI is among the first architectures to explicitly transfer PLC scan-cycle, C-contact, and EMO-bus concepts into the AI agent kernel layer, offering deterministic control semantics absent in prior LLM-based agent systems.

---

## 1. Introduction

The rapid proliferation of large language model (LLM)-based agent frameworks has created a demand for kernel-level resource management and execution control. AIOS (Mei et al., 2024) established the concept of an LLM Agent Operating System by introducing an AIOS kernel with scheduling, context management, memory management, and access control components. However, AIOS scheduling is based on FIFO and round-robin (RR) disciplines inherited from conventional operating systems—disciplines designed for deterministic, non-probabilistic tasks, whereas LLM inference is inherently non-deterministic and latency-variable.

Industrial control systems, in particular Programmable Logic Controllers (PLCs), have addressed deterministic real-time control of non-deterministic physical processes for over five decades. The PLC scan cycle—a fixed-interval loop consisting of input scan, program execution, and output update—provides a deterministic execution boundary around non-deterministic physical sensor inputs. PLC design also codifies failsafe patterns: changeover contacts (C-contacts) that switch between a primary contact (A-contact) and a normally-closed backup contact (B-contact) upon fault detection, and Emergency Off (EMO) buses that propagate stop signals across all process chambers simultaneously.

We propose MA Agent Kernel Intelligence (MAKI), which transfers these PLC engineering principles to the AI agent kernel domain. MAKI wraps non-deterministic LLM inference inside a deterministic scan-cycle loop, implements C-contact switching between LLM backends (A-contact: OpenRouter/GPT-4o; B-contact: Gemini CLI) for failsafe fallback while preserving agent persona, and implements a singleton EMO Bus for system-wide agent halt propagation. Agent chain execution follows an EtherCAT-style frame model in which a data frame passes through each agent node and returns to the kernel with accumulated results.

The primary contributions of this paper are:

1. **PLC-to-AI kernel transfer**: To the best of our knowledge, among the first formalizations of PLC scan cycle, C-contact, EMO, and EtherCAT frame concepts as an AI agent kernel architecture.
2. **Empirical stability evaluation**: N=60 runs demonstrating 100% success rate (single controlled task) and low CV (2.6–4.9%) across Japanese and English task languages.
3. **Bilingual token efficiency finding**: English-language prompts reduce total token consumption by 22.5% relative to semantically equivalent Japanese prompts on GPT-4o (Cohen's d=6.00).

---

## 2. Related Work

### 2.1 AI Agent Operating Systems

AIOS (Mei et al., 2024, arXiv:2403.16971) is the most directly related prior work. AIOS introduces an LLM-specific kernel layer providing agent scheduling (FIFO/RR), context management, memory management, storage management, tool management, and access control. AIOS was accepted at COLM 2025. MAKI differs from AIOS in scheduling discipline (scan-cycle vs. FIFO/RR), failsafe architecture (C-contact vs. none), and emergency stop mechanism (EMO Bus vs. none).

### 2.2 PLC and AI Integration

Agents4PLC (arXiv:2410.14209) and related works (arXiv:2412.02410) use LLM-based agents to *generate* PLC code—the direction is AI→PLC. MAKI operates in the opposite direction: PLC design philosophy→AI kernel. These two research lines are complementary but address fundamentally different problems.

### 2.3 Deterministic Agent Architectures

Bhattarai and Vu [2026] argue that cascading hallucination amplification in multi-step agent systems necessitates deterministic boundaries. MAKI's scan-cycle kernel directly instantiates this requirement. Wen et al. [2026] propose a governance-first execution architecture with reactive risk monitoring; MAKI's approach is proactive—the scan cycle itself enforces governance at every iteration. Rosen and Rosen [2026] address reproducibility via execution lineage graphs; MAKI addresses reproducibility via fixed-interval scan cycles and run-level logging, achieving CV < 5% across N=60 repeated runs.

---

## 3. MAKI Architecture

**Table 1. PLC Concepts Mapped to MAKI.**

| PLC / Semiconductor Concept | MAKI Component | Function |
|---|---|---|
| Scan cycle | Scan-Cycle Kernel | Deterministic execution boundary |
| C-contact | A/B backend switch | Failsafe fallback |
| EMO bus | EMO_BUS singleton | Global halt propagation |
| Ladder logic | Priority Ladder (5 rungs) | Priority-based control |
| EQ / Process / Trend logs | 3-tier logging | Traceability and auditability |
| EtherCAT frame | Frame dict object | Sequential accumulative data passing |

MAKI is structured in four layers: (1) Scan-Cycle Kernel, (2) Priority Ladder, (3) C-Contact Switching Layer, and (4) EtherCAT Frame Chain.

### 3.1 Scan-Cycle Kernel

The kernel executes a fixed-interval scan loop (default SCAN_INTERVAL = 1.0 s) analogous to the PLC scan cycle. Each scan evaluates five rungs in priority order:

- **Rung 0 (EMO)**: If EMO Bus is active, halt all agents immediately.
- **Rung 1 (Legal Interlock)**: If a legal hold flag is set, suspend non-exempt agents.
- **Rung 2 (Timeout)**: Agents exceeding their allocated scan budget receive a budget warning.
- **Rung 3 (Cost)**: Agents exceeding `cost_budget` are downgraded to sleeping state.
- **Rung 4 (Priority Scheduler)**: Remaining agents evaluated by priority: `emo(0) > legal_hold(1) > running(2) > ready(3) > sleeping(4)`.

### 3.2 Priority Ladder

Agent states follow the Priority Ladder:

```
EMO (0) → Legal Interlock (1) → Running (2) → Ready (3) → Sleeping (4)
```

### 3.3 C-Contact Switching (Failsafe Fallback)

- **A-contact**: OpenRouter API (GPT-4o). Primary execution path.
- **B-contact**: Gemini CLI (local). Normally-closed backup, activated on A-contact failure.

Upon A-contact failure (API timeout, quota exhaustion, or output length below threshold), the kernel invokes `AgentContext.switch_contact("B", reason=...)`, preserving agent persona and memory state.

### 3.4 EMO Bus

The EMO Bus is a process-scoped singleton (`EMO_BUS = EMOBus()`) triggerable by both A+B contact failure or explicit operator invocation. Once triggered, it can only be released by an authorized operator (`Tsune2034`), preventing automatic restart.

### 3.5 EtherCAT Frame Chain

Agent chain execution follows an EtherCAT-style frame model. A `frame` dictionary passes sequentially through each agent node; each agent writes to a designated slot, and the kernel collects the completed frame at chain end.

**Note (analogy scope)**: The EtherCAT frame chain in MAKI is an *architectural analogy* only. MAKI does not implement the EtherCAT industrial fieldbus protocol (IEC 61158-12) and does not use EtherCAT hardware.

### 3.6 Failure Modes and Responses

**Table 2. Failure Modes and MAKI Responses.**

| Failure Mode | Detection Condition | MAKI Response | Expected Result |
|---|---|---|---|
| A-contact timeout | API timeout / quota exhaustion | Switch to B-contact | Continue execution |
| A+B failure | Both backends fail | Trigger EMO Bus | Stop safely, human gate required |
| Token overrun | cost_budget exceeded | Sleep agent | Cost containment |
| Legal hold | Legal flag active | Suspend agent | Compliance hold |
| Scan overrun | Task exceeds scan budget | Budget warning | Logged, execution continues |

### 3.7 Logging Architecture

- **EQ Log** (permanent): System-level events (EMO triggers, contact switches, kernel start/stop).
- **Process Log** (30-day rotation): Per-agent run records (tokens, elapsed time, score).
- **Trend Log** (CSV): Per-scan-cycle statistics (agent state counts, cost).

---

## 4. Architectural Comparison

**Table 3. MAKI vs. Prior Agent Frameworks.**

| Feature | MAKI | AIOS | LangChain / AutoGen |
|---|---|---|---|
| Scheduling | Scan-cycle (deterministic) | FIFO / RR | Event / tool-chain |
| Failsafe fallback | C-contact (A→B switch) | Not explicitly defined as a core kernel primitive | User-defined |
| Emergency stop | EMO Bus (singleton) | Not explicitly defined as a core kernel primitive | Not explicitly defined as a core kernel primitive |
| Deterministic boundary | Yes | Partial | Framework-dependent / limited |
| Logging model | EQ / Process / Trend | Kernel logs | Framework-dependent |
| PLC-derived semantics | Yes | No | No |

---

## 5. Experimental Evaluation

### 5.1 Setup

All experiments use the MAKI kernel with:
- A-contact: OpenRouter API, model `openai/gpt-4o`, max_tokens=400
- B-contact: Gemini CLI (local)
- Agents: researcher (budget=8,000 tokens) → critic (budget=5,000 tokens)
- Warmup: 3 dummy scans before data collection

### 5.2 Fixed-Task Stability (N=30, Japanese)

To evaluate reproducibility, we ran N=30 identical runs of the fixed task (Japanese):

> "PLCスキャンサイクルをAIエージェントカーネルのループに転用する設計は有効か？根拠を含めて100字以内で答えてください。"

**Table 4. Fixed-Task Stability, Japanese Prompt (N=30, sample SD).**

| Metric | N | Mean | SD | 95% CI | CV% | Min | Max |
|---|---|---|---|---|---|---|---|
| researcher tokens | 30 | 361.6 | 6.6 | [359.1, 364.0] | 1.8% | 348 | 373 |
| critic tokens | 30 | 504.9 | 33.9 | [492.3, 517.6] | 6.7% | 427 | 562 |
| total tokens | 30 | 866.5 | 36.4 | [852.9, 880.1] | 4.2% | 788 | 922 |
| researcher elapsed (s) | 30 | 2.4 | 1.1 | [1.9, 2.8] | 47.4% | 1.6 | 7.8 |
| critic elapsed (s) | 30 | 2.8 | 0.5 | [2.7, 3.0] | 16.8% | 2.0 | 4.6 |

Success rate: 30/30 | A-contact fallback: 0/30 | B-contact used: 0/30 | EMO triggered: 0/30

**Note**: All 30 production runs were treated as the observed sample (sample SD, ddof=1). The elapsed time CV (47.4% for researcher) reflects network latency variability inherent to API calls, not kernel instability; token CV (1.8%) is the relevant stability metric for output reproducibility.

**Note**: This 100% rate reflects kernel stability for a single, short, well-specified task — it is a proof-of-concept validation, not a claim of general reliability across arbitrary task domains.

Figure 1 shows the per-run token consumption for both agents across N=30 runs, illustrating the low variance of the researcher agent (CV = 1.8%) relative to the critic agent (CV = 6.7%).

![Figure 1: Per-Run Token Consumption (N=30, Fixed Task, Japanese)](figure1_fixed_task.png)

### 5.3 Bilingual Comparison (N=30: JA×15 + EN×15)

To evaluate language dependency, we ran N=15 runs each for semantically equivalent Japanese (JA) and English (EN) prompts.

**Table 5a. Bilingual Token Comparison — Counts and Statistics (N=15 per language).**

| Metric | JA Mean | JA SD | JA 95% CI | EN Mean | EN SD | EN 95% CI | Diff. | p |
|---|---|---|---|---|---|---|---|---|
| researcher tokens | 361.7 | 7.8 | [357.4, 366.0] | 297.6 | 1.8 | [296.6, 298.6] | −17.7% | <0.001 |
| critic tokens | 511.3 | 39.5 | [489.4, 533.2] | 379.1 | 16.4 | [369.9, 388.3] | −25.8% | <0.001 |
| **total tokens** | **872.9** | **42.8** | **[849.2, 896.6]** | **676.7** | **17.5** | **[667.0, 686.4]** | **−22.5%** | **<0.001** |

Welch t-test for total tokens: t(18.6)=16.44, p<0.001, Cohen's d=6.00. The unusually large effect size reflects the narrow within-language variance observed in this single controlled task; this figure should not be generalized without multi-task replication.

**Table 5b. Bilingual Stability and Latency Comparison (N=15 per language).**

| Metric | JA | EN | Interpretation |
|---|---|---|---|
| researcher CV% | 2.2% | 0.6% | EN more stable |
| critic CV% | 7.7% | 4.4% | EN more stable |
| total CV% | 4.9% | 2.6% | EN more stable |
| researcher elapsed (s) | 2.2 | 1.7 | −23% (network latency) |

Success rate: 100% (15/15) for both languages on this single controlled task. Figure 2 shows the token distribution comparison between JA and EN runs.

![Figure 2: Token Consumption — Japanese vs English (N=15 each)](figure2_bilingual.png)

The 22.5% token reduction for English inputs likely reflects a combination of tokenizer efficiency and response-length differences between Japanese and English outputs. Because this study uses a single task pair, we do not attribute the difference solely to training-data composition, and generalizability across diverse task types requires multi-task replication.

---

## 6. Discussion

### 6.1 MAKI vs. AIOS

The key architectural distinction between MAKI and AIOS lies in the scheduling and failsafe layers. AIOS adopts FIFO/RR scheduling from conventional OS design — a reasonable first approximation, but one that inherits the assumption of deterministic, uniform-latency tasks. LLM inference violates this assumption: response latency varied 1.6–7.8 s in our experiments for identical prompts. MAKI's scan-cycle kernel enforces a fixed-interval governance boundary that treats LLM inference as a black-box I/O device, analogous to how PLCs treat physical sensors.

AIOS does not explicitly define PLC-style C-contact fallback or an EMO-bus-equivalent mechanism as core kernel primitives. MAKI's C-contact and EMO Bus provide graceful degradation (A→B contact) and hard stop (EMO) without manual intervention at the kernel level.

### 6.2 Determinism and Reproducibility

Across N=60 runs of a single controlled task, MAKI achieved 100% success rate and CV < 5% for total token consumption. These results constitute a proof-of-concept validation of the PLC-to-AI transfer architecture; generalizability to diverse task domains is deferred to Phase 2 multi-task evaluation.

### 6.3 Control Architecture Evolution: From Cascade to Ratio-Mix

The current MAKI kernel operates in **cascade control** mode: the kernel (outer loop) monitors total token consumption while individual agents (inner loops) are governed by their own `cost_budget`. This two-level hierarchy is the direct equivalent of cascade temperature control in semiconductor process equipment.

**Design recommendation for MAKI Stage 6**: When the kernel scales to manage N parallel chains, ratio-mix control becomes necessary — simultaneously applying FF pre-conditioning, FB token-rate correction, cascade outer/inner budget allocation, and ratio weighting between chains based on Priority Ladder state.

### 6.4 Development Methodology and Future Roadmap

MAKI was developed using an **exploration-first methodology**: implement, qualify, measure, then refine. The next phase requires a **theory-first methodology**: define the control model formally, validate via simulation, then implement.

**Proposed Phase 2 roadmap:**
- *Step 1*: Formal control model (FF, FB, cascade, ratio-mix equations)
- *Step 2*: MAKI Simulator (replace LLM backends with deterministic mocks for 10,000+ simulated scans)
- *Step 3*: Prior art and literature review (before implementation)
- *Step 4*: Validated implementation against simulator-verified parameters

### 6.5 Limitations

1. **Single-task evaluation**: N=60 experiments use a single fixed task. The 100% success rate and CV metrics do not claim generality across arbitrary task domains.
2. **Single operator**: All runs conducted by a single operator (the author), introducing potential demand characteristics. Independent replication is required.
3. **No baseline comparison**: MAKI is not benchmarked against AIOS, LangChain, AutoGen, or any other framework. Architectural distinctions in Section 4 are qualitative; no quantitative performance comparisons are provided. The 100% success rate and CV < 5% characterize MAKI in isolation only.
4. **Open-loop scan**: The kernel operates in open-loop (feedforward + cascade only); scan-to-scan feedback correction (PID equivalent) is planned for Phase 2.
5. **Sequential frame chain only**: The EtherCAT frame chain is currently sequential (researcher → critic); parallel agent execution within a single scan is not yet implemented.

---

## 7. Conclusion

We introduced MA Agent Kernel Intelligence (MAKI), a novel AI agent kernel architecture derived from PLC engineering principles. MAKI's scan-cycle kernel, C-contact switching, EMO Bus, and EtherCAT frame chain provide deterministic execution boundaries, failsafe fallback, and reproducible agent chain execution. Experimental evaluation over N=60 runs demonstrates 100% success rate (single controlled task) and low token variance (CV 2.6–4.9%). The bilingual comparison reveals a 22.5% token efficiency advantage for English-language prompts (Cohen's d=6.00). MAKI complements existing agent OS architectures by contributing industrial control system design semantics — determinism, failsafe, and emergency stop — to the AI agent kernel domain. These results are preliminary and require multi-task, multi-operator validation.

---

## References

- Mei, K., Li, Z., Xu, S., Ye, R., Ge, Y., and Zhang, Y. (2024). AIOS: LLM Agent Operating System. arXiv:2403.16971. [COLM 2025]
- Chen, Y. et al. (2024). Agents4PLC: Automating Closed-loop PLC Code Generation and Verification in Industrial Control Systems using LLM-based Agents. arXiv:2410.14209.
- Yang, D., et al. (2024). AutoPLC: Generating Vendor-Aware Structured Text for Programmable Logic Controllers. arXiv:2412.02410.
- Bhattarai, M. and Vu, M. (2026). Trustworthy Agentic AI Requires Deterministic Architectural Boundaries. arXiv:2602.09947.
- Wen, X., et al. (2026). From Craft to Kernel: A Governance-First Execution Architecture and Semantic ISA for Agentic Computers. arXiv:2604.18652.
- Rosen, J. and Rosen, S. (2026). From Agent Loops to Deterministic Graphs: Execution Lineage for Reproducible AI-Native Work. arXiv:2605.06365.
- Tsunemori, D. (2026a). MA Runtime: A Multi-Agent Runtime with Hardware-Inspired Failsafe Architecture. DOI: 10.5281/zenodo.20415646.
- Tsunemori, D. (2026b). Contradiction-Induced Idea Emergence (CIIE). Preprint. DOI: 10.5281/zenodo.20415722.

---

## Appendix A: Implementation Details

### A.1 File Structure

```
maki/
├── README.md
├── LICENSE
├── CITATION.cff
├── requirements.txt
├── project.yaml
├── context_register.py
├── emo_bus.py
├── kernel_scheduler.py
├── maki_agent.py
├── logger.py
├── production_run.py
├── production_run_bilingual.py
├── qualification_run.py
├── skills/
│   ├── researcher.md
│   └── critic.md
├── logs/
│   ├── maki_eq.log
│   ├── maki_process_{date}.log
│   ├── maki_trend.csv
│   ├── production_results.json
│   └── production_bilingual_results.json
└── figures/
    ├── figure1_fixed_task.png
    └── figure2_bilingual.png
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
    persona: "researcher: market research and information gathering"
    skill: skills/researcher.md
    contact: A
    budget: 8000
  - id: agent-002
    persona: "critic: risk analysis and counterargument perspective"
    skill: skills/critic.md
    contact: A
    budget: 5000
```

### A.3 Qualification Protocol

1. **Dummy Run (N=50)**: Warmup validation; first-effect detection threshold >15% CV triggers re-warmup.
2. **PRE/POST Check**: Baseline metrics before/after a single-shot run; delta must remain within spec.
3. **Training Phase**: Single real-task EtherCAT frame execution with human-readable output verification.
4. **Production Run**: N=30 repeated runs with statistical reporting.

---

## Appendix B: Semiconductor Process Engineering Analogies

### B.1 RAMS ↔ MAKI Reliability Architecture

**Table B.1. RAMS ↔ MAKI Component Mapping.**

| RAMS | Metric | MAKI Implementation |
|---|---|---|
| Reliability (R) | Observed failure-free runs: 60/60; MTBF not estimated in this study | Level 1–3 failure mode classification |
| Availability (A) | MTTR | Level 1 (C-contact): MTTR ≈ 0 s; Level 3 (EMO): MTTR = deliberate (human gate) |
| Maintainability (M) | MTTR, LRU | EDS files (SKILL.md) and project.yaml as LRUs; 3-tier log for fault diagnosis |
| Safety (S) | SIL | EMO Bus (hard stop) + Legal Interlock (regulatory hold) |

**MAKI-OEE Proxy** (OEE-inspired score; not a standard manufacturing OEE measurement):

- Availability proxy: C-contact eliminates Level 1 downtime (MTTR ≈ 0)
- Performance proxy: Scan-cycle throughput rate (EN: ~923 task-equivalents/hr at 3.9 s/run)
- Quality proxy: Success rate (30/30) × (1 − mean_CV/100)

Performance proxy = 0.923 is defined as the ratio of observed throughput to theoretical maximum throughput at SCAN_INTERVAL=1.0 s with zero latency overhead. This is an internal operational metric, not a standardized OEE figure.

MAKI-OEE proxy (EN): 1.0 × 0.923 × 0.974 ≈ **89.9%**

### B.2 Additional Semiconductor Analogies

Selected analogies (ALD cycle ↔ scan cycle, CD trim ↔ prompt uniformity, WiW uniformity ↔ agent CV, PM ↔ agent) are documented in the v0.1 paper. The core mapping is summarized in Table 1 (main text).

---

## Data and Code Availability

All experimental data, session logs, and source code are publicly available at:
https://github.com/Tsune2034/maki

- Raw session data: `logs/production_results.json`, `logs/production_bilingual_results.json`
- Experiment scripts: `production_run.py`, `production_run_bilingual.py`, `qualification_run.py`
- Runtime source: `maki_agent.py`, `kernel_scheduler.py`, `emo_bus.py`, `context_register.py`

## AI Assistance Statement

This paper was written by Daisuke Tsunemori. AI language model tools (Claude, ChatGPT) were used during the research process for brainstorming, code assistance, and editing. All experimental design, data collection, analysis, and conclusions are the sole responsibility of the human author. AI tools are not listed as co-authors consistent with COPE guidelines.

## Conflicts of Interest

The author declares no financial conflicts of interest. All N=60 experimental runs were conducted by the sole author, who is also the designer of the MAKI architecture. This single-operator limitation is explicitly disclosed in Section 6.5.

## License

This paper is licensed under Creative Commons Attribution 4.0 International (CC BY 4.0).
The accompanying code is licensed under MIT License.

---

*v0.2 — 2026-05-28 — Daisuke Tsunemori / Independent Researcher*
