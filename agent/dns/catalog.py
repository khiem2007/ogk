from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Literal, TypeGuard

from agent.dns.domain import normalize_domain

WebCategory = Literal[
    "education",
    "entertainment",
    "social",
    "games",
    "inappropriate",
    "uncategorized",
]
CatalogDecision = Literal["allow", "restrict", "block"]

CATALOG_PATH = Path(__file__).resolve().parents[2] / "contracts" / "data" / "domain_catalog.json"
WEB_CATEGORIES = frozenset(
    {"education", "entertainment", "social", "games", "inappropriate", "uncategorized"}
)
CATALOG_DECISIONS = frozenset({"allow", "restrict", "block"})


@dataclass(frozen=True)
class DomainCatalogEntry:
    domain: str
    category: WebCategory
    default_decision_6_to_11: CatalogDecision
    source_note: str
    protected: bool = False


def _is_web_category(value: object) -> TypeGuard[WebCategory]:
    """Kiểm tra giá trị có thuộc một trong sáu danh mục web của catalog hay không."""
    return isinstance(value, str) and value in WEB_CATEGORIES


def _is_catalog_decision(value: object) -> TypeGuard[CatalogDecision]:
    """Kiểm tra quyết định mặc định có phải allow, restrict hoặc block hay không."""
    return isinstance(value, str) and value in CATALOG_DECISIONS


def _entry_from_mapping(value: object) -> DomainCatalogEntry:
    """Kiểm tra các trường bắt buộc rồi chuyển một mục JSON thành đối tượng catalog có kiểu."""
    if not isinstance(value, dict):
        raise ValueError("catalog entry must be an object")

    domain = value.get("domain")
    category = value.get("category")
    decision = value.get("defaultDecision6To11")
    source_note = value.get("sourceNote")
    protected = value.get("protected", False)

    if not isinstance(domain, str) or normalize_domain(domain) != domain:
        raise ValueError("catalog domain must be normalized")
    if not _is_web_category(category):
        raise ValueError(f"unknown catalog category for {domain}")
    if not _is_catalog_decision(decision):
        raise ValueError(f"unknown catalog default decision for {domain}")
    if not isinstance(source_note, str) or not source_note.strip():
        raise ValueError(f"catalog provenance is required for {domain}")
    if not isinstance(protected, bool):
        raise ValueError(f"protected flag must be boolean for {domain}")
    if protected and decision != "allow":
        raise ValueError(f"protected domain must default to allow: {domain}")

    return DomainCatalogEntry(
        domain=domain,
        category=category,
        default_decision_6_to_11=decision,
        source_note=source_note.strip(),
        protected=protected,
    )


@lru_cache(maxsize=1)
def load_catalog() -> tuple[DomainCatalogEntry, ...]:
    """Đọc catalog dùng chung, kiểm tra schema, domain duy nhất, provenance và đủ sáu danh mục."""
    try:
        data = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise RuntimeError(f"cannot load DNS domain catalog: {error}") from error

    if not isinstance(data, dict) or data.get("schema_version") != 1:
        raise ValueError("unsupported DNS domain catalog schema")
    raw_entries = data.get("entries")
    if not isinstance(raw_entries, list):
        raise ValueError("DNS domain catalog entries must be an array")

    entries = tuple(_entry_from_mapping(value) for value in raw_entries)
    domains = [entry.domain for entry in entries]
    if len(entries) < 200 or len(set(domains)) != len(domains):
        raise ValueError("DNS domain catalog must contain at least 200 unique entries")
    if {entry.category for entry in entries} != WEB_CATEGORIES:
        raise ValueError("DNS domain catalog must contain all six categories")
    return entries
