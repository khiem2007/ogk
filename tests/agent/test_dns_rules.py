from datetime import datetime, time, timezone
import json
from pathlib import Path

import pytest

from agent.dns.catalog import load_catalog
from agent.dns.rules import (
    CategoryRule,
    DomainPolicy,
    DomainRuleEvaluator,
    ScheduleSlot,
)
from contracts.policy_signing import PolicyContractError, validate_policy_snapshot

FIXED_MONDAY = datetime(2026, 11, 30, 10, tzinfo=timezone.utc)
POLICY_FIXTURE = Path("contracts/fixtures/policy.valid.json")


def test_a10_rule_accuracy_is_at_least_95_percent_over_50_cases() -> None:
    catalog = load_catalog()
    evaluator = DomainRuleEvaluator(catalog)
    educational = [
        entry for entry in catalog
        if entry.category == "education" and entry.default_decision_6_to_11 == "allow"
    ][:20]
    social = [entry for entry in catalog if entry.category == "social"][:10]
    cases: list[tuple[str, DomainPolicy, datetime | None, bool]] = []

    cases.extend((entry.domain, DomainPolicy("blocklist"), None, True) for entry in educational)
    cases.extend((entry.domain, DomainPolicy("blocklist"), None, False) for entry in social)
    cases.extend(
        (
            f"hard-block-{index}.example.test",
            DomainPolicy(
                "blocklist",
                hard_block=(f"hard-block-{index}.example.test",),
                explicit_allow=(f"hard-block-{index}.example.test",),
            ),
            None,
            False,
        )
        for index in range(1, 6)
    )
    cases.extend(
        (
            f"explicit-allow-{index}.example.test",
            DomainPolicy("blocklist", explicit_allow=(f"explicit-allow-{index}.example.test",)),
            None,
            True,
        )
        for index in range(1, 6)
    )
    cases.extend(
        (
            f"allowlist-default-{index}.example.test",
            DomainPolicy("allowlist"),
            None,
            False,
        )
        for index in range(1, 6)
    )
    cases.extend(
        (
            f"allowlist-explicit-{index}.example.test",
            DomainPolicy(
                "allowlist",
                explicit_allow=(f"allowlist-explicit-{index}.example.test",),
                restricted_schedule=(ScheduleSlot(0, time(9), time(12)),),
                timezone_name="UTC",
            ),
            FIXED_MONDAY,
            True,
        )
        for index in range(1, 6)
    )

    results = [
        evaluator.evaluate(domain, policy, at).allowed == expected
        for domain, policy, at, expected in cases
    ]

    assert len(results) == 50
    assert sum(results) / len(results) >= 0.95


def test_20_educational_domains_have_zero_false_positives() -> None:
    educational = [
        entry for entry in load_catalog()
        if entry.category == "education" and entry.default_decision_6_to_11 == "allow"
    ][:20]
    evaluator = DomainRuleEvaluator()

    false_positives = [
        entry.domain
        for entry in educational
        if not evaluator.evaluate(entry.domain, DomainPolicy("blocklist")).allowed
    ]

    assert len(educational) == 20
    assert false_positives == []


def test_protected_allowlist_overrides_configured_hard_block() -> None:
    evaluator = DomainRuleEvaluator()
    policy = DomainPolicy(
        "blocklist",
        hard_block=("tongdai111.vn",),
        explicit_allow=("tongdai111.vn",),
    )

    decision = evaluator.evaluate("sub.tongdai111.vn", policy)

    assert decision.allowed is True
    assert decision.reason == "PROTECTED_ALLOWLIST"


def test_hard_block_overrides_explicit_allow() -> None:
    policy = DomainPolicy(
        "blocklist",
        hard_block=("example.test",),
        explicit_allow=("example.test",),
    )

    decision = DomainRuleEvaluator().evaluate("child.example.test", policy)

    assert decision.allowed is False
    assert decision.reason == "HARD_BLOCK"


def test_idna_rule_and_label_suffix_matching() -> None:
    policy = DomainPolicy("blocklist", hard_block=("bücher.example",))
    evaluator = DomainRuleEvaluator()

    assert not evaluator.evaluate("shop.xn--bcher-kva.example", policy).allowed
    assert evaluator.evaluate("badexample", policy).allowed
    assert evaluator.evaluate("badexample.example", policy).allowed


def test_restrict_decision_applies_only_inside_restricted_schedule() -> None:
    catalog = load_catalog()
    domain = next(
        entry.domain
        for entry in catalog
        if entry.category == "entertainment" and entry.default_decision_6_to_11 == "restrict"
    )
    policy = DomainPolicy(
        "blocklist",
        restricted_schedule=(ScheduleSlot(0, time(9), time(12)),),
        timezone_name="UTC",
    )
    evaluator = DomainRuleEvaluator(catalog)

    assert evaluator.evaluate(domain, policy, FIXED_MONDAY).allowed
    assert not evaluator.evaluate(
        domain, policy, datetime(2026, 11, 30, 13, tzinfo=timezone.utc)
    ).allowed


def test_category_rule_overrides_catalog_default_but_not_protection() -> None:
    evaluator = DomainRuleEvaluator()
    category_rule = CategoryRule(
        "social",
        "allow",
        ("facebook.com", "tongdai111.vn"),
    )
    policy = DomainPolicy("blocklist", category_rules=(category_rule,))

    assert evaluator.evaluate("facebook.com", policy).allowed
    assert evaluator.evaluate("tongdai111.vn", policy).reason == "PROTECTED_ALLOWLIST"


def test_from_mapping_validates_policy_and_schedule() -> None:
    policy = DomainPolicy.from_mapping(
        {
            "mode": "blocklist",
            "hard_block": ["blocked.example.test"],
            "explicit_allow": [],
            "category_rules": [
                {"category": "social", "decision": "restrict", "domains": ["social.example.test"]}
            ],
            "restricted_schedule": [
                {"day_of_week": 0, "start": "09:00", "end": "12:00"}
            ],
            "safesearch_enabled": True,
        },
        "UTC",
    )

    assert policy.safesearch_enabled
    assert policy.category_rules[0].decision == "restrict"
    assert policy.restricted_schedule[0].start == time(9)
    with pytest.raises(ValueError):
        DomainPolicy.from_mapping({"mode": "blocklist", "hard_block": ["/invalid"]})


def test_policy_contract_accepts_dns_restriction_schedule_and_safesearch() -> None:
    snapshot = json.loads(POLICY_FIXTURE.read_text(encoding="utf-8"))
    domains = snapshot["policy"]["domains"]
    domains["safesearch_enabled"] = True
    domains["restricted_schedule"] = [
        {"day_of_week": 0, "start": "09:00", "end": "12:00"}
    ]
    domains["category_rules"] = [
        {
            "category": "social",
            "decision": "restrict",
            "domains": ["social.example.test"],
        }
    ]

    validate_policy_snapshot(snapshot)

    domains["restricted_schedule"][0]["day_of_week"] = 7
    with pytest.raises(PolicyContractError):
        validate_policy_snapshot(snapshot)


def test_doh_canary_and_standard_doh_endpoints_blocked_under_managed_policy() -> None:
    evaluator = DomainRuleEvaluator()
    policy = DomainPolicy("blocklist", explicit_allow=("use-application-dns.net",))

    canary = evaluator.evaluate("use-application-dns.net", policy)
    assert canary.allowed is False
    assert canary.reason == "DOH_CANARY"
    assert evaluator.evaluate("use-application-dns.net", None).allowed is True

    for endpoint in (
        "dns.google",
        "cloudflare-dns.com",
        "dns.quad9.net",
        "doh.opendns.com",
        "dns.nextdns.io",
    ):
        decision = evaluator.evaluate(endpoint, DomainPolicy("blocklist"))
        assert decision.allowed is False, f"{endpoint} should be blocked by default"
        assert decision.reason == "CATEGORY_BLOCK"
