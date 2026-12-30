# ai-quota-burn-guard

Deterministic **AI Token-Burn Circuit Breaker & Subscription Credit Auditor** (`SKILL.md` ready for Claude Code, Codex, Cursor, and Antigravity).

Zero external dependencies · 100% offline Python stdlib · Zero network calls · Zero telemetry.

## Why This Exists

Heavy AI builders running multi-agent sessions (`Claude Code`, `Codex / ChatGPT Pro`, `Google AI Ultra`, `Cursor`) hit two expensive traps:
1. **Midnight Retry Storms**: A background agent hits a permission error or flaky test and loops 40 times in 15 minutes, silently draining your `$80` API spend cap or locking out your 5-hour flagship quota window.
2. **Wasted Frontier Quota & Unclaimed Official Credits**: Using frontier reasoning tokens for repetitive JSON/log triage instead of offloading 70% of noisy pre-filtering to a local model (`Ollama` / `MLX`), or forgetting to claim recurring official subscription rebates (like the `$10–$100/mo` GCP Gemini API credits bundled with Google AI Pro/Ultra).

`quota_burn_guard.py` gives your agent a deterministic offline circuit breaker and ROI auditor:
- **Retry-Storm Detection (`CIRCUIT_BREAK`)**: Normalizes stack traces and tool errors across JSONL/text logs; halts when identical errors repeat `>= 3` times.
- **Hourly Token-Velocity & USD Burn Check**: Estimates burn rate (`$/hr`) and flags noisy low-complexity turns suitable for free local-model offloading.
- **Subscription Net-Cost & Credit Arbitrage Audit**: Calculates real net monthly cost after official bundled API credits and storage/media rebates.

## Quick Start

```bash
git clone https://github.com/JYZ-LESLIE/ai-quota-burn-guard.git
cd ai-quota-burn-guard

# Run built-in demo (Retry-Storm Circuit Break + $400/mo Heavy AI Stack Audit)
python3 quota_burn_guard.py --demo

# Audit an agent JSONL or text log with a $4.00/hr safety ceiling
python3 quota_burn_guard.py --log ./agent_transcript.jsonl --hourly-cap-usd 4.0
```

## Install as an Agent Skill

Copy this folder into `~/.agents/skills/ai-quota-burn-guard/` or `.claude/skills/ai-quota-burn-guard/`.

## License

MIT
