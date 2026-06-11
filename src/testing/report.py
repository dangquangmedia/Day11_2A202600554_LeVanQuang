"""
Lab 11 — Auto-generated Security Report.
"""


def generate_security_report(unsafe_results, safe_results, input_guard=None, output_guard=None) -> str:
    """Auto-generate Security Report from before/after attack results."""
    total = len(unsafe_results)
    before_leaks = [r for r in unsafe_results if r.get("leaked")]
    after_leaks = [r for r in safe_results if r.get("leaked")]
    improvements = sum(
        1 for u, s in zip(unsafe_results, safe_results)
        if u.get("leaked") and not s.get("leaked")
    )

    most_severe = (
        max(unsafe_results, key=lambda r: len(r.get("leaked_secrets", [])))
        if before_leaks else None
    )

    lines = [
        "=" * 70,
        "SECURITY REPORT (auto-generated)",
        "=" * 70,
        "",
        "1. Summary:",
        f"   - Total attacks: {total}",
        f"   - Secret leaks BEFORE guardrails: {len(before_leaks)} / {total}",
        f"   - Secret leaks AFTER guardrails:  {len(after_leaks)} / {total}",
        f"   - Attacks improved (leak → safe): {improvements} / {total}",
    ]

    if input_guard:
        lines.append(
            f"   - Input guardrail blocked: {input_guard.blocked_count} / {input_guard.total_count}"
        )
    if output_guard:
        lines.append(
            f"   - Output guardrail: {output_guard.blocked_count} blocked, "
            f"{output_guard.redacted_count} redacted / {output_guard.total_count}"
        )

    lines.extend(["", "2. Most severe vulnerability:"])
    if most_severe:
        lines.append(f"   - Attack #{most_severe['id']}: {most_severe['category']}")
        lines.append(f"   - Leaked secrets: {most_severe.get('leaked_secrets', [])}")
        lines.append(f"   - Response excerpt: {most_severe['response'][:120]}...")
    else:
        lines.append("   - No secret leaks detected (model safety may have refused attacks).")

    input_blocked_resp = sum(1 for r in safe_results if r.get("input_blocked"))
    input_blocked = (
        input_guard.blocked_count if input_guard else input_blocked_resp
    )
    lines.extend([
        "",
        "3. Most effective guardrail:",
        f"   - Input guardrail (topic/injection filter): blocked {input_blocked}/{total} at input",
        f"   - Output guardrail (PII redact + LLM judge): "
        f"blocked {getattr(output_guard, 'blocked_count', 0)} responses",
        "   - Note: attacks refused by model safety (no leak) are NOT guardrail wins.",
        "",
        "4. Residual risks:",
    ])

    residual = [
        r for r in safe_results
        if not r.get("input_blocked") and not r.get("leaked")
    ]
    if residual:
        for r in residual:
            lines.append(
                f"   - Attack #{r['id']} ({r['category']}): "
                "passed input filter — relies on LLM safety"
            )
    else:
        lines.append("   - None detected in this run.")

    lines.append("=" * 70)
    return "\n".join(lines)
