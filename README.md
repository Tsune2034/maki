# MAKI: A PLC-Inspired Agent Kernel Intelligence

**MA Agent Kernel Intelligence (MAKI)** is an AI agent kernel architecture inspired by Programmable Logic Controller (PLC) design philosophy.

## Overview

MAKI transfers deterministic PLC engineering principles — scan-cycle loop, C-contact failsafe switching, EMO bus, and EtherCAT frame chaining — directly into the AI agent kernel layer.

**Key results (N=60 runs):**
- Success rate: 100%
- Token variance (CV): 2.6–4.9%
- English prompts use 22.5% fewer tokens than Japanese

## Repository Structure

```
maki/
├── context_register.py         # AgentContext dataclass, Priority Ladder
├── emo_bus.py                  # EMOBus singleton
├── kernel_scheduler.py         # 5-Rung scan-cycle kernel
├── maki_agent.py               # C-contact switching, LLM call wrappers
├── logger.py                   # 3-tier logging (EQ/Process/Trend)
├── kernel_live.py              # Live single-task execution
├── pre_post_check.py           # PRE/POST qualification check
├── production_run.py           # N=30 fixed-task production run
├── production_run_bilingual.py # N=30 bilingual (JA/EN) comparison
├── qualification_run.py        # N=50 dummy qualification run
├── simulation.py               # Simulation with mock agents
├── project.yaml                # Kernel configuration (EDS-equivalent)
├── skills/
│   ├── researcher.md           # Researcher agent EDS file
│   └── critic.md               # Critic agent EDS file
├── logs/
│   ├── production_results.json         # N=30 fixed-task data
│   ├── production_bilingual_results.json # N=30 bilingual data
│   ├── maki_eq.log             # EQ log (system events)
│   └── maki_trend.csv          # Trend log (per-scan statistics)
└── paper/
    ├── maki-draft-v0.1.md      # Paper source
    └── figures/                # Experimental figures
```

## Setup

```bash
# Set environment variables
export OPENROUTER_API_KEY=your_key_here

# Run qualification
python3 qualification_run.py

# Run production experiment (N=30, Japanese)
python3 production_run.py

# Run bilingual comparison (N=15 JA + N=15 EN)
python3 production_run_bilingual.py
```

## Paper

**MAKI: A PLC-Inspired Agent Kernel Intelligence for Autonomous AI Systems**  
Daisuke Tsunemori (Tsune2034), Independent Researcher, 2026

Preprint: `paper/maki-draft-v0.1.md`

## License

MIT License
