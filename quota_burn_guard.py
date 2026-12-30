#!/usr/bin/env python3
"""ai-quota-burn-guard: Offline Token-Burn Circuit Breaker & Subscription Credit Auditor.

100% pure Python standard library. Zero network requests, zero shell execution, zero secret access.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any


# Blended reference rates (USD per 1M tokens: input / output) for velocity estimation
MODEL_RATES_PER_1M: dict[str, tuple[float, float]] = {
    "frontier_heavy": (15.0, 75.0),
    "frontier_standard": (3.0, 15.0),
    "frontier_fast": (0.50, 2.0),
    "local_ollama_mlx": (0.0, 0.0),
}

LOW_COMPLEXITY_PATTERNS = re.compile(
    r"(?i)\b(format as json|extract fields|grep|regex|summarize rss|classify title|deduplicate|lint|strip html)\b"
)
ERROR_SIGNATURE_RE = re.compile(
    r"(?i)(error|exception|traceback|operation not permitted|permission denied|rate limit|429|timeout|failed)"
)

OFFICIAL_CREDIT_CATALOG: dict[str, dict[str, Any]] = {
    "google_ai_ultra": {
        "display": "Google AI Ultra (20x)",
        "monthly_api_rebate_usd": 100.0,
        "bundled_perks_value_usd": 11.99,
        "tip": "Enable Google Developer Program + link GCP Billing to auto-receive $100/mo Gemini API credit ($1,200/yr).",
    },
    "google_ai_pro": {
        "display": "Google AI Pro",
        "monthly_api_rebate_usd": 10.0,
        "bundled_perks_value_usd": 0.0,
        "tip": "Link Google Developer Program profile to claim $10/mo official Gemini API credit.",
    },
    "chatgpt_pro": {
        "display": "ChatGPT Pro ($200)",
        "monthly_api_rebate_usd": 0.0,
        "bundled_perks_value_usd": 0.0,
        "tip": "Reserve Pro quota & bonus credit pools strictly for multi-file Codex refactors and Deep Research; offload log/JSON cleaning locally.",
    },
    "claude_max": {
        "display": "Claude Max / Code",
        "monthly_api_rebate_usd": 0.0,
        "bundled_perks_value_usd": 0.0,
        "tip": "Guard 5-hour rolling windows by halting after 3 identical tool/test failures and keeping context compact.",
    },
}


def normalize_error_fingerprint(text: str) -> str:
    cleaned = re.sub(r"\b0x[0-9a-fA-F]+\b", "HEX", text)
    cleaned = re.sub(r"\b\d+\b", "N", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip().lower()
    return cleaned[:140]


def audit_events(
    events: list[dict[str, Any]],
    *,
    hourly_cap_usd: float = 5.0,
    max_identical_errors: int = 3,
    tier: str = "frontier_standard",
) -> dict[str, Any]:
    in_rate, out_rate = MODEL_RATES_PER_1M.get(tier, MODEL_RATES_PER_1M["frontier_standard"])
    total_in = 0
    total_out = 0
    offload_in = 0
    offload_out = 0
    offload_turns = 0
    consecutive_err_fp = ""
    consecutive_err_count = 0
    max_streak = 0
    max_streak_sample = ""
    error_counter: Counter[str] = Counter()

    timestamps: list[float] = []
    for ev in events:
        prompt_txt = str(ev.get("prompt") or ev.get("input") or ev.get("text") or "")
        output_txt = str(ev.get("output") or ev.get("response") or ev.get("error") or "")
        in_tok = int(ev.get("input_tokens") or max(1, len(prompt_txt) // 4))
        out_tok = int(ev.get("output_tokens") or max(1, len(output_txt) // 4))
        total_in += in_tok
        total_out += out_tok

        if "ts" in ev:
            try:
                timestamps.append(float(ev["ts"]))
            except (TypeError, ValueError):
                pass

        if LOW_COMPLEXITY_PATTERNS.search(prompt_txt) and (in_tok + out_tok) <= 6000:
            offload_turns += 1
            offload_in += in_tok
            offload_out += out_tok

        is_err = bool(ev.get("is_error")) or bool(ERROR_SIGNATURE_RE.search(output_txt))
        if is_err:
            fp = normalize_error_fingerprint(output_txt or prompt_txt)
            error_counter[fp] += 1
            if fp == consecutive_err_fp:
                consecutive_err_count += 1
            else:
                consecutive_err_fp = fp
                consecutive_err_count = 1
            if consecutive_err_count > max_streak:
                max_streak = consecutive_err_count
                max_streak_sample = (output_txt or prompt_txt).strip()[:160]
        else:
            consecutive_err_fp = ""
            consecutive_err_count = 0

    est_cost_usd = (total_in / 1_000_000.0) * in_rate + (total_out / 1_000_000.0) * out_rate
    potential_offload_savings_usd = (offload_in / 1_000_000.0) * in_rate + (offload_out / 1_000_000.0) * out_rate

    span_hours = 1.0
    if len(timestamps) >= 2 and max(timestamps) > min(timestamps):
        span_hours = max(0.05, (max(timestamps) - min(timestamps)) / 3600.0)
    hourly_velocity_usd = est_cost_usd / span_hours

    reasons: list[str] = []
    if max_streak >= max_identical_errors:
        reasons.append(f"RETRY_STORM_DETECTED ({max_streak} consecutive identical errors >= {max_identical_errors})")
    if hourly_velocity_usd > hourly_cap_usd:
        reasons.append(f"HOURLY_BURN_CAP_EXCEEDED (${hourly_velocity_usd:.2f}/hr > ${hourly_cap_usd:.2f}/hr cap)")

    decision = "CIRCUIT_BREAK" if reasons else ("OPTIMIZE_LOCAL_OFFLOAD" if offload_turns > 0 else "HEALTHY")
    return {
        "decision": decision,
        "circuit_break": bool(reasons),
        "reasons": reasons,
        "turns_analyzed": len(events),
        "tokens": {"input": total_in, "output": total_out, "total": total_in + total_out},
        "burn_metrics": {
            "tier": tier,
            "estimated_session_usd": round(est_cost_usd, 4),
            "estimated_hourly_velocity_usd": round(hourly_velocity_usd, 2),
            "hourly_cap_usd": hourly_cap_usd,
        },
        "retry_storm": {
            "max_consecutive_identical_errors": max_streak,
            "sample": max_streak_sample,
        },
        "local_offload_opportunity": {
            "offloadable_turns": offload_turns,
            "offloadable_turn_share_pct": round((offload_turns / max(1, len(events))) * 100.0, 1),
            "estimated_savings_usd": round(potential_offload_savings_usd, 4),
        },
    }


def load_events_from_file(path: Path) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    for raw_line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("{") and line.endswith("}"):
            try:
                obj = json.loads(line)
                if isinstance(obj, dict):
                    events.append(obj)
                    continue
            except json.JSONDecodeError:
                pass
        events.append({"output": line, "is_error": bool(ERROR_SIGNATURE_RE.search(line))})
    return events


def audit_subscription_stack(plans: list[dict[str, Any]]) -> dict[str, Any]:
    gross_usd = 0.0
    unclaimed_rebates_usd = 0.0
    claimed_rebates_usd = 0.0
    bundled_perks_usd = 0.0
    recommendations: list[str] = []

    for item in plans:
        plan_id = str(item.get("plan_id") or "").strip().lower()
        paid = float(item.get("monthly_paid_usd") or 0.0)
        rebate_claimed = bool(item.get("api_rebate_claimed", False))
        gross_usd += paid
        cat = OFFICIAL_CREDIT_CATALOG.get(plan_id)
        if cat:
            rebate = float(cat["monthly_api_rebate_usd"])
            bundled_perks_usd += float(cat["bundled_perks_value_usd"])
            if rebate > 0:
                if rebate_claimed:
                    claimed_rebates_usd += rebate
                else:
                    unclaimed_rebates_usd += rebate
                    recommendations.append(f"[UNCLAIMED ${rebate:.0f}/mo] {cat['display']}: {cat['tip']}")
            else:
                recommendations.append(f"{cat['display']}: {cat['tip']}")

    effective_net_usd = max(0.0, gross_usd - claimed_rebates_usd - unclaimed_rebates_usd - bundled_perks_usd)
    return {
        "plans_audited": len(plans),
        "gross_monthly_paid_usd": round(gross_usd, 2),
        "claimed_monthly_api_rebates_usd": round(claimed_rebates_usd, 2),
        "unclaimed_monthly_api_rebates_usd": round(unclaimed_rebates_usd, 2),
        "annualized_unclaimed_credits_usd": round(unclaimed_rebates_usd * 12.0, 2),
        "optimized_effective_net_monthly_usd": round(effective_net_usd, 2),
        "action_items": recommendations,
    }


def run_demo() -> dict[str, Any]:
    runaway_events = [
        {"ts": 1000, "prompt": "Format as JSON and classify title from RSS batch", "input_tokens": 2200, "output_tokens": 400},
        {"ts": 1025, "prompt": "Extract fields and deduplicate feed items", "input_tokens": 2400, "output_tokens": 380},
        {"ts": 1060, "prompt": "Run deployment check", "output": "PermissionError: Operation not permitted on sync folder", "input_tokens": 14000, "output_tokens": 1200, "is_error": True},
        {"ts": 1090, "prompt": "Retry deployment check", "output": "PermissionError: Operation not permitted on sync folder", "input_tokens": 14500, "output_tokens": 1200, "is_error": True},
        {"ts": 1120, "prompt": "Retry deployment check", "output": "PermissionError: Operation not permitted on sync folder", "input_tokens": 15000, "output_tokens": 1250, "is_error": True},
    ]
    sample_stack = [
        {"plan_id": "google_ai_ultra", "monthly_paid_usd": 160.49, "api_rebate_claimed": False},
        {"plan_id": "chatgpt_pro", "monthly_paid_usd": 200.00, "api_rebate_claimed": True},
        {"plan_id": "claude_max", "monthly_paid_usd": 100.00, "api_rebate_claimed": True},
    ]
    return {
        "demo_runaway_session_audit": audit_events(runaway_events, hourly_cap_usd=5.0, tier="frontier_heavy"),
        "demo_subscription_arbitrage_audit": audit_subscription_stack(sample_stack),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Offline AI Token-Burn Circuit Breaker & Subscription Credit Auditor.")
    parser.add_argument("--log", help="Path to JSONL or plain-text agent transcript/log file")
    parser.add_argument("--stack", help="Path to JSON file listing active monthly AI subscriptions")
    parser.add_argument("--hourly-cap-usd", type=float, default=5.0, help="Hourly USD burn ceiling before circuit break")
    parser.add_argument("--max-identical-errors", type=int, default=3, help="Max consecutive identical errors allowed")
    parser.add_argument("--tier", choices=sorted(MODEL_RATES_PER_1M.keys()), default="frontier_standard")
    parser.add_argument("--demo", action="store_true", help="Run built-in circuit-breaker & subscription audit demo")
    args = parser.parse_args()

    if args.demo or (not args.log and not args.stack):
        print(json.dumps(run_demo(), indent=2, ensure_ascii=False))
        return

    result: dict[str, Any] = {}
    if args.log:
        events = load_events_from_file(Path(args.log))
        result["session_audit"] = audit_events(
            events,
            hourly_cap_usd=args.hourly_cap_usd,
            max_identical_errors=args.max_identical_errors,
            tier=args.tier,
        )
    if args.stack:
        raw_stack = json.loads(Path(args.stack).read_text(encoding="utf-8"))
        plans = raw_stack if isinstance(raw_stack, list) else (raw_stack.get("plans") or [])
        result["subscription_audit"] = audit_subscription_stack(plans)
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
