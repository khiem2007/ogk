"""Client IP extraction helpers for rate limiting and audit logging (F4.3)."""

from __future__ import annotations

from fastapi import Request


def get_client_ip(request: Request | None) -> str | None:
    """Lấy địa chỉ IP client từ X-Forwarded-For (Nginx ghi đè) hoặc peer trực tiếp."""
    if request is None:
        return None
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        first = forwarded.split(",", 1)[0].strip()
        if first:
            return first[:64]
    if request.client and request.client.host:
        return request.client.host[:64]
    return "unknown"
