# Paper Claim Audit Report — MAKI v0.1

**Date**: 2026-05-27  
**Auditors**: ARARA (Claude Sonnet 4.6) + Gemini 2.5 Pro (B-contact) + Codex GPT-5.5 (A-contact, zero-context, executed Python against raw files)  
**Paper**: MAKI: A PLC-Inspired Agent Kernel Intelligence for Autonomous AI Systems  
**Raw data**: `maki/logs/production_results.json` (N=30) + `maki/logs/production_bilingual_results.json` (N=15+15)

## Overall Verdict: PASS (after citation correction)

## Corrections Applied During Audit

### FIXED: Agents4PLC citation first author
- **Was**: "Chen, Y. et al. (2024). Agents4PLC..."
- **Now**: "Liu, Z. et al. (2024). Agents4PLC..."
- **Evidence**: arXiv:2410.14209 — first author is Zihan Liu

## All Claims Verified (3-party independent verification)

### Table 1 (JA-30, N=30, Population SD)

| Metric | Paper | Raw (computed) | Status |
|--------|-------|----------------|--------|
| researcher mean | 361.6 | 361.567 | rounding_ok |
| researcher SD | 6.4 | 6.443 | rounding_ok |
| researcher CV | 1.8% | 1.782% | rounding_ok |
| researcher min | 348 | 348 | exact_match |
| researcher max | 373 | 373 | exact_match |
| critic mean | 504.9 | 504.933 | rounding_ok |
| critic SD | 33.3 | 33.350 | rounding_ok |
| critic CV | 6.6% | 6.605% | rounding_ok |
| critic min | 427 | 427 | exact_match |
| critic max | 562 | 562 | exact_match |
| total mean | 866.5 | 866.500 | exact_match |
| total SD | 35.8 | 35.809 | rounding_ok |
| total CV | 4.1% | 4.133% | rounding_ok |
| total min | 788 | 788 | exact_match |
| total max | 922 | 922 | exact_match |

### Table 2 (Bilingual N=15 each, Sample SD)

| Metric | Paper | Raw (computed) | Status |
|--------|-------|----------------|--------|
| JA researcher mean | 361.7 | 361.667 | rounding_ok |
| JA researcher CV | 2.2% | 2.169% | rounding_ok |
| JA critic mean | 511.3 | 511.267 | rounding_ok |
| JA critic CV | 7.7% | 7.720% | rounding_ok |
| JA total mean | 872.9 | 872.933 | rounding_ok |
| JA total CV | 4.9% | 4.899% | rounding_ok |
| EN researcher mean | 297.6 | 297.600 | exact_match |
| EN researcher CV | 0.6% | 0.579% | rounding_ok |
| EN critic mean | 379.1 | 379.133 | rounding_ok |
| EN critic CV | 4.4% | 4.413% | rounding_ok |
| EN total mean | 676.7 | 676.733 | rounding_ok |
| EN total CV | 2.6% | 2.592% | rounding_ok |
| researcher diff | -17.7% | -17.714% | rounding_ok |
| critic diff | -25.8% | -25.844% | rounding_ok |
| total diff | -22.5% | -22.476% | rounding_ok |

### Other Claims

| Claim | Evidence | Status |
|-------|---------|--------|
| N=60 total runs | 30+15+15=60 | exact_match |
| 100% success rate | all runs success=True | exact_match |
| CV 2.6–4.9% range | EN total CV=2.6%, JA total CV=4.9% | exact_match |
| 22.5% EN token reduction | -22.476% | rounding_ok |
| elapsed 1.6–7.8s | min=1.57→1.6, max=7.82→7.8 | rounding_ok |

## Known Limitations (not errors)

- OEE calculation in Appendix B.5 uses a non-standard normalization (assumed max=1000 tasks/hr). This is an acknowledged conceptual mapping, not a formal OEE claim.
- Bilingual "finding" (22.5% token reduction) reflects GPT-4o tokenizer efficiency, not a kernel-level property. The paper acknowledges this.
- No AIOS baseline comparison. This is an acknowledged limitation for future work.
