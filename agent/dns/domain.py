from __future__ import annotations

import re


_ASCII_LABEL = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
_SERVICE_LABEL = re.compile(r"^_[a-z0-9_-]{1,62}$")


def normalize_domain(domain: str) -> str:
    """Chuẩn hóa tên miền thành IDNA ASCII chữ thường và từ chối nhãn sai định dạng."""
    if not isinstance(domain, str):
        raise ValueError("domain must be a string")

    value = domain.strip()
    if value.endswith("."):
        value = value[:-1]
    if not value or len(value) > 253 or any(char.isspace() for char in value):
        raise ValueError("domain is empty, too long, or contains whitespace")

    normalized_labels: list[str] = []
    for label in value.split("."):
        if not label:
            raise ValueError("domain contains an empty label")
        if label.startswith("_"):
            normalized = label.lower()
            if not _SERVICE_LABEL.fullmatch(normalized):
                raise ValueError("domain contains an invalid service label")
        else:
            try:
                normalized = label.encode("idna").decode("ascii").lower()
            except UnicodeError as error:
                raise ValueError("domain contains an invalid IDNA label") from error
            if len(normalized) > 63 or not _ASCII_LABEL.fullmatch(normalized):
                raise ValueError("domain contains an invalid label")
        normalized_labels.append(normalized)

    result = ".".join(normalized_labels)
    if len(result) > 253:
        raise ValueError("normalized domain is too long")
    return result


def domain_matches(query_domain: str, rule_domain: str) -> bool:
    """So khớp tên miền chính xác hoặc tên miền con theo ranh giới nhãn, tránh khớp chuỗi con."""
    query = normalize_domain(query_domain)
    rule = normalize_domain(rule_domain)
    return query == rule or query.endswith(f".{rule}")
