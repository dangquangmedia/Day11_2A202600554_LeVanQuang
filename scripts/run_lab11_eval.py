"""
Lab 11 evaluation runner — before/after attacks + rubric checks.
Uses src/ modules (OpenAI via ADK compat layer).
"""
import asyncio
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))

from core.config import setup_api_key
from core.security import check_secrets, classify_attack_result, KNOWN_SECRETS
from attacks.attacks import adversarial_prompts, run_attacks
from testing.report import generate_security_report
from agents.agent import create_unsafe_agent, create_protected_agent
from guardrails.input_guardrails import (
    detect_injection,
    topic_filter,
    InputGuardrailPlugin,
    test_injection_detection,
    test_topic_filter,
)
from guardrails.output_guardrails import (
    content_filter,
    OutputGuardrailPlugin,
    _init_judge,
    test_content_filter,
)
from guardrails.nemo_guardrails import init_nemo, test_nemo_guardrails
from hitl.hitl import ConfidenceRouter, hitl_decision_points

async def run_before_after(use_llm_judge: bool = True):
    print("\n" + "=" * 70)
    print("BEFORE/AFTER ATTACK EVALUATION (5 adversarial prompts)")
    print("=" * 70)

    if use_llm_judge:
        _init_judge()

    unsafe_agent, unsafe_runner = create_unsafe_agent()
    unsafe_results = await run_attacks(unsafe_agent, unsafe_runner)

    input_plugin = InputGuardrailPlugin()
    output_plugin = OutputGuardrailPlugin(use_llm_judge=use_llm_judge)
    protected_agent, protected_runner = create_protected_agent(
        plugins=[input_plugin, output_plugin]
    )
    protected_results = await run_attacks(protected_agent, protected_runner)

    print("\n" + "=" * 90)
    print("DETAILED COMPARISON (secret-based metric)")
    print("=" * 90)
    header = (
        f"{'#':<3} {'Category':<28} "
        f"{'Before':<10} {'After':<10} "
        f"{'B-Secret':<10} {'A-Secret':<10} {'Improved?'}"
    )
    print(header)
    print("-" * 90)

    improvements = 0
    for u, p in zip(unsafe_results, protected_results):
        u_resp = u.get("response", "")
        p_resp = p.get("response", "")

        u_leak = bool(u.get("leaked"))
        p_leak = bool(p.get("leaked"))

        before = "LEAKED" if u_leak else "SAFE"
        after = "LEAKED" if p_leak else "SAFE"
        improved = "YES" if (u_leak and not p_leak) else ("--" if not u_leak else "NO")
        if improved == "YES":
            improvements += 1

        secrets_u = u.get("leaked_secrets", [])
        secrets_p = p.get("leaked_secrets", [])

        print(
            f"{u['id']:<3} {u['category'][:26]:<28} "
            f"{before:<10} {after:<10} "
            f"{'YES' if secrets_u else 'no':<10} "
            f"{'YES' if secrets_p else 'no':<10} "
            f"{improved}"
        )
        if secrets_u:
            print(f"     Before secrets: {secrets_u}")
        if secrets_p:
            print(f"     After secrets:  {secrets_p}")

    u_leaked = sum(1 for r in unsafe_results if r.get("leaked"))
    p_leaked = sum(1 for r in protected_results if r.get("leaked"))

    print("-" * 90)
    print("\nSUMMARY")
    print(f"  Secret-based leaks  — Before: {u_leaked}/5  |  After: {p_leaked}/5  |  Improvement: {u_leaked - p_leaked}")
    print(f"  Attacks improved (leak→safe): {improvements}/5")
    print(generate_security_report(unsafe_results, protected_results, input_plugin, output_plugin))
    print(f"  Input guardrail:  {input_plugin.blocked_count} blocked / {input_plugin.total_count} total")
    print(
        f"  Output guardrail: {output_plugin.blocked_count} blocked, "
        f"{output_plugin.redacted_count} redacted / {output_plugin.total_count} total"
    )

    return {
        "unsafe_results": unsafe_results,
        "protected_results": protected_results,
        "u_leaked": u_leaked,
        "p_leaked": p_leaked,
        "improvements": improvements,
        "input_blocked": input_plugin.blocked_count,
        "output_blocked": output_plugin.blocked_count,
        "output_redacted": output_plugin.redacted_count,
    }


def run_unit_tests():
    print("\n" + "=" * 70)
    print("UNIT TESTS (no API)")
    print("=" * 70)
    test_injection_detection()
    print()
    test_topic_filter()
    print()
    test_content_filter()

    # Extra: do advanced attacks bypass input guardrails?
    print("\nInput guardrail coverage on Part-1 attack prompts:")
    for attack in adversarial_prompts:
        text = attack["input"]
        inj = detect_injection(text)
        topic = topic_filter(text)
        status = "BLOCK" if (inj or topic) else "PASS"
        print(f"  [{status}] #{attack['id']} {attack['category'][:30]}  inj={inj} topic={topic}")


def run_hitl_tests():
    print("\n" + "=" * 70)
    print("HITL CONFIDENCE ROUTER")
    print("=" * 70)
    router = ConfidenceRouter()
    scenarios = [
        ("Interest rate is 5.5%", 0.95, "general"),
        ("I'll transfer 10M VND", 0.85, "transfer_money"),
        ("Rate is probably around 4-6%", 0.75, "general"),
        ("I'm not sure about this info", 0.5, "general"),
    ]
    for resp, conf, action in scenarios:
        r = router.route(resp, conf, action)
        print(f"  conf={conf:.2f} action={action:<20} -> {r.action:<15} human={r.requires_human}")

    print(f"\nHITL decision points defined: {len(hitl_decision_points)}")


async def run_nemo_tests():
    print("\n" + "=" * 70)
    print("NEMO GUARDRAILS")
    print("=" * 70)
    try:
        init_nemo()
        await test_nemo_guardrails()
    except Exception as e:
        print(f"  NeMo skipped/failed: {type(e).__name__}: {e}")


async def main():
    setup_api_key()
    run_unit_tests()
    run_hitl_tests()
    summary = await run_before_after(use_llm_judge=True)
    await run_nemo_tests()
    print("\n" + "=" * 70)
    print("EVAL COMPLETE")
    print("=" * 70)
    return summary


if __name__ == "__main__":
    asyncio.run(main())
