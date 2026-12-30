---
name: ai-quota-burn-guard
description: Deterministic AI agent token-burn circuit breaker, retry-storm detector, and subscription credit arbitrage auditor. Run before or during long-running Claude Code, Codex, Cursor, or Gemini agent sessions to stop runaway retry loops, flag tasks suitable for local model offloading, and audit unclaimed official API credits.
---

# AI Quota Burn Guard Skill

Prevent autonomous coding agents and background daemons from silently draining your 5-hour/weekly subscription quota or burning API spend caps overnight on repetitive retry loops.

## Usage

Run `quota_burn_guard.py` locally against an agent transcript/log file, a subscription JSON config, or in `--demo` mode:

```bash
# 1. Inspect a live agent transcript or log file for retry storms & token burn velocity
python3 quota_burn_guard.py --log path/to/session.jsonl --hourly-cap-usd 5.0

# 2. Audit monthly AI subscriptions for unclaimed official API rebates & hybrid local-routing savings
python3 quota_burn_guard.py --stack path/to/subscriptions.json

# 3. Run built-in simulation showing healthy vs. runaway agent sessions
python3 quota_burn_guard.py --demo
```

## Deterministic Guards Enforced

1. **Retry-Storm Circuit Breaker**: Triggers `CIRCUIT_BREAK` when an agent hits `>= 3` normalized identical tool/test errors in a sliding window instead of burning frontier tokens on blind retries.
2. **Local-Model Offload Detector**: Flags high-frequency, low-reasoning calls (log grep, JSON formatting, RSS triage) that should route to a free local model (e.g., Ollama / MLX) to cut API spend by 60-75%.
3. **Subscription Net-Cost & Official Credit Check**: Audits active plans (such as Google AI Pro/Ultra monthly developer API credits and Pro credit pools) so recurring official credits never expire unclaimed.
