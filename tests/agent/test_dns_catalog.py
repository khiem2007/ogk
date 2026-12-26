import json
from collections import Counter

import pytest

from agent.dns.catalog import CATALOG_PATH, WEB_CATEGORIES, load_catalog
from agent.dns.domain import domain_matches, normalize_domain


def test_shared_catalog_has_six_categories_provenance_and_protected_entries() -> None:
    entries = load_catalog()
    counts = Counter(entry.category for entry in entries)

    assert len(entries) >= 200
    assert len({entry.domain for entry in entries}) == len(entries)
    assert set(counts) == WEB_CATEGORIES
    assert all(entry.source_note.strip() for entry in entries)
    assert all(entry.default_decision_6_to_11 == "allow" for entry in entries if entry.protected)
    assert {entry.domain for entry in entries if entry.protected} >= {
        "tongdai111.vn",
        "molisa.gov.vn",
        "moet.gov.vn",
        "hcm.edu.vn",
        "vnedu.vn",
        "chinhphu.vn",
    }


def test_shared_json_catalog_contains_same_required_shape() -> None:
    payload = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))

    assert payload["schema_version"] == 1
    assert len(payload["entries"]) == len(load_catalog())
    assert all(
        {"domain", "category", "defaultDecision6To11", "sourceNote"} <= entry.keys()
        for entry in payload["entries"]
    )


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (" Example.Test. ", "example.test"),
        ("bücher.example", "xn--bcher-kva.example"),
        ("_sip._tcp.example.test.", "_sip._tcp.example.test"),
    ],
)
def test_domain_normalization(value: str, expected: str) -> None:
    assert normalize_domain(value) == expected


@pytest.mark.parametrize(
    "value",
    [
        "",
        ".",
        "example..test",
        "https://example.test/path",
        f"{'a' * 64}.test",
        "invalid label.test",
    ],
)
def test_domain_normalization_rejects_invalid_names(value: str) -> None:
    with pytest.raises(ValueError):
        normalize_domain(value)


def test_suffix_match_respects_label_boundary() -> None:
    assert domain_matches("example.test.", "example.test")
    assert domain_matches("sub.example.test", "example.test")
    assert not domain_matches("badexample.test", "example.test")
