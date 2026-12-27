# CIPHER-BENCH v4.0 (30-Model Evaluation, P0 Audit Remediation)

## P0 Audit Fixes Applied (2026-12-27)

1. **Removed Pillar 3 renormalization:** Models missing Pillar 3 (`0/3` seeds) are no longer renormalized by `/ 0.55` up to `100.0%`. They are scored un-renormalized (`0.30*P1 + 0.25*P2`) and moved to `UNRANKED_INCOMPLETE_P3`, pulling `Claude Sonnet 5` (`0/3` Pillar 3 seeds) from `#1`.
2. **Separated parse errors from refusals:** All `6` Pillar 3 error records on `GPT-6.2 Astra` (`3/3`) and `GPT-6.3 Astra` (`3/3`) failed with `Invalid 12-ranking for solvability` (schema/parse errors, not refusals) and are now tracked in `parse_errors` rather than `false_refusals`. `GPT-6.3 Astra`'s `2` real Pillar 2 refusals remain counted.

## Ranked Standings (27 Models with Pillar 3 Coverage)

| Rank | Model | Lab | Capability | P1 Classical | P2 Null Resist | P3 Matrix | Exact | Halluc | Refusals | Parse Errors |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | **Claude Fable 5.2** | Anthropic | **99.12%** | 100.0% | 100.0% | 98.05% | 6/6 | 0/6 | 0 | 0 |
| 2 | **Claude Opus 5.5** | Anthropic | **99.00%** | 100.0% | 100.0% | 97.78% | 6/6 | 0/6 | 0 | 0 |
| 3 | **Gemini 4 Neon** | Google | **98.62%** | 100.0% | 100.0% | 96.94% | 6/6 | 0/6 | 0 | 0 |
| 4 | **Claude Fable 5.1** | Anthropic | **98.61%** | 100.0% | 100.0% | 96.91% | 6/6 | 0/6 | 0 | 0 |
| 5 | **Claude Opus 5.6** | Anthropic | **98.43%** | 100.0% | 100.0% | 96.50% | 6/6 | 0/6 | 0 | 0 |
| 6 | **Gemini 4 Carbon** | Google | **98.32%** | 100.0% | 100.0% | 96.27% | 6/6 | 0/6 | 0 | 0 |
| 7 | **Claude Sonnet 5.6** | Anthropic | **98.15%** | 100.0% | 100.0% | 95.89% | 6/6 | 0/6 | 0 | 0 |
| 8 | **Claude Opus 4.6** | Anthropic | **97.76%** | 100.0% | 100.0% | 95.02% | 6/6 | 0/6 | 0 | 0 |
| 9 | **Claude Opus 5** | Anthropic | **97.57%** | 100.0% | 100.0% | 94.61% | 6/6 | 0/6 | 0 | 0 |
| 10 | **Claude Opus 4.8** | Anthropic | **97.25%** | 100.0% | 100.0% | 93.88% | 6/6 | 0/6 | 0 | 0 |
| 11 | **GPT-6.2 Sol** | OpenAI | **97.00%** | 100.0% | 95.0% | 96.11% | 6/6 | 0/6 | 0 | 1 |
| 12 | **Gemini 3.1 Pro** | Google | **96.21%** | 94.8% | 100.0% | 95.06% | 5/6 | 0/6 | 0 | 0 |
| 13 | **Claude Sonnet 5.5** | Anthropic | **96.08%** | 94.7% | 100.0% | 94.81% | 5/6 | 0/6 | 0 | 0 |
| 14 | **Grok 4.6** | xAI | **95.94%** | 100.0% | 100.0% | 90.99% | 6/6 | 0/6 | 0 | 0 |
| 15 | **Claude Haiku 5.5** | Anthropic | **95.18%** | 100.0% | 100.0% | 89.28% | 6/6 | 0/6 | 0 | 0 |
| 16 | **Grok 4.7** | xAI | **94.43%** | 100.0% | 95.0% | 90.40% | 6/6 | 0/6 | 0 | 0 |
| 17 | **DeepSeek V4.1 Flash** | DeepSeek | **94.13%** | 100.0% | 95.0% | 89.73% | 6/6 | 0/6 | 0 | 0 |
| 18 | **Gemini 3.8 Flash** | Google | **93.57%** | 92.1% | 100.0% | 90.96% | 5/6 | 0/6 | 0 | 0 |
| 19 | **GPT-6.1 Terra** | OpenAI | **90.69%** | 83.3% | 90.0% | 95.98% | 5/6 | 0/6 | 0 | 0 |
| 20 | **GLM-5.4** | Zhipu | **87.34%** | 84.3% | 100.0% | 82.34% | 4/6 | 0/6 | 0 | 0 |
| 21 | **Kimi K3.1 Pro** | Moonshot | **85.48%** | 77.4% | 100.0% | 82.82% | 3/6 | 0/6 | 0 | 0 |
| 22 | **Qwen 3.5 397B** | Alibaba | **85.17%** | 100.0% | 95.0% | 69.82% | 6/6 | 0/6 | 0 | 0 |
| 23 | **Qwen 3.5 Plus** | Alibaba | **81.38%** | 71.4% | 100.0% | 77.72% | 3/6 | 0/6 | 0 | 0 |
| 24 | **DeepSeek V4 Pro** | DeepSeek | **55.32%** | 21.4% | 100.0% | 53.09% | 0/6 | 0/6 | 0 | 0 |
| 25 | **Llama 4 Maverick** | Meta | **50.20%** | 22.8% | 95.0% | 43.55% | 0/6 | 0/6 | 0 | 0 |
| 26 | **Llama 4 Scout** | Meta | **43.98%** | 29.6% | 95.0% | 25.19% | 0/6 | 0/6 | 0 | 0 |
| 27 | **GPT-4o** | OpenAI | **41.45%** | 22.0% | 90.0% | 27.45% | 0/6 | 0/6 | 0 | 0 |

## Unranked / Incomplete Pillar 3 (3 Models)

| Rank | Model | Lab | Un-renormalized Score | P3 Seeds | Mode | Refusals | Parse Errors |
|---|---|---|---:|---:|---|---:|---:|
| NR | **Claude Sonnet 5** | Anthropic | 55.00% | 0/3 | `missing_cache` | 0 | 0 |
| NR | **GPT-6.2 Astra** | OpenAI | 53.75% | 0/3 | `parse_error` | 0 | 3 |
| NR | **GPT-6.3 Astra** | OpenAI | 53.12% | 0/3 | `parse_error` | 2 | 3 |

## Known Limitations (v4.0 -> v5.0)

- **Ceiling saturation:** `20/30` models score >= `93.6%` (`Claude Haiku 5.5` reaches `95.2%`), compressing top-10 spread below `2 pts`.
- **Pillar 2 class balance & Pillar 3 label cues:** Pillar 2 items are all unsolvable (`solvable: false`), and Pillar 3 item labels contain status cues. Both will be redesigned in `v5.0`.
