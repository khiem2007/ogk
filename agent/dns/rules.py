from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time
from typing import Literal, Mapping, Sequence, TypeGuard
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from agent.dns.catalog import DomainCatalogEntry, WEB_CATEGORIES, load_catalog
from agent.dns.domain import domain_matches, normalize_domain

RuleMode = Literal["blocklist", "allowlist"]
RuleDecisionKind = Literal["allow", "restrict", "block"]
DOH_CANARY_DOMAINS = frozenset({"use-application-dns.net"})


def _is_rule_mode(value: object) -> TypeGuard[RuleMode]:
    """Kiểm tra chế độ policy tên miền có phải blocklist hoặc allowlist hợp lệ."""
    return isinstance(value, str) and value in {"blocklist", "allowlist"}


def _is_rule_decision(value: object) -> TypeGuard[RuleDecisionKind]:
    """Kiểm tra quyết định của rule danh mục có thuộc allow, restrict hoặc block."""
    return isinstance(value, str) and value in {"allow", "restrict", "block"}


@dataclass(frozen=True)
class ScheduleSlot:
    day_of_week: int
    start: time
    end: time

    def __post_init__(self) -> None:
        """Đảm bảo thứ hợp lệ và khung giờ hạn chế có điểm bắt đầu trước điểm kết thúc."""
        if not 0 <= self.day_of_week <= 6:
            raise ValueError("day_of_week must be between 0 and 6")
        if self.start >= self.end:
            raise ValueError("restricted schedule must be a non-empty same-day interval")

    @classmethod
    def from_mapping(cls, value: object) -> ScheduleSlot:
        """Đọc thứ và hai mốc giờ từ mapping, rồi báo lỗi nếu dữ liệu lịch không hợp lệ."""
        if not isinstance(value, Mapping):
            raise ValueError("schedule slot must be an object")
        day = value.get("day_of_week")
        start = value.get("start")
        end = value.get("end")
        if not isinstance(day, int) or isinstance(day, bool):
            raise ValueError("schedule day_of_week must be an integer")
        if not isinstance(start, str) or not isinstance(end, str):
            raise ValueError("schedule start and end must be strings")
        try:
            return cls(day, time.fromisoformat(start), time.fromisoformat(end))
        except ValueError as error:
            raise ValueError("restricted schedule contains an invalid time") from error

    def includes(self, local_time: datetime) -> bool:
        """Kiểm tra thời điểm địa phương có nằm trong khung nửa mở [start, end) của đúng thứ."""
        return local_time.weekday() == self.day_of_week and self.start <= local_time.time() < self.end


@dataclass(frozen=True)
class CategoryRule:
    category: str
    decision: RuleDecisionKind
    domains: tuple[str, ...]

    def __post_init__(self) -> None:
        """Kiểm tra danh mục/quyết định và chuẩn hóa domain; rule phải có ít nhất một domain."""
        if self.category not in WEB_CATEGORIES:
            raise ValueError(f"unknown web category: {self.category}")
        if not _is_rule_decision(self.decision):
            raise ValueError(f"unknown category decision: {self.decision}")
        normalized = tuple(normalize_domain(domain) for domain in self.domains)
        if not normalized:
            raise ValueError("category rule must contain at least one domain")
        object.__setattr__(self, "domains", normalized)

    @classmethod
    def from_mapping(cls, value: object) -> CategoryRule:
        """Tạo rule danh mục từ mapping và từ chối domain hoặc kiểu dữ liệu không hợp lệ."""
        if not isinstance(value, Mapping):
            raise ValueError("category rule must be an object")
        category = value.get("category")
        decision = value.get("decision")
        domains = value.get("domains")
        if not isinstance(category, str) or not _is_rule_decision(decision):
            raise ValueError("category rule category and decision must be strings")
        if not isinstance(domains, Sequence) or isinstance(domains, (str, bytes)):
            raise ValueError("category rule domains must be an array")
        if any(not isinstance(domain, str) for domain in domains):
            raise ValueError("category rule domains must contain strings")
        return cls(category, decision, tuple(domain for domain in domains if isinstance(domain, str)))


@dataclass(frozen=True)
class DomainPolicy:
    mode: RuleMode
    hard_block: tuple[str, ...] = ()
    explicit_allow: tuple[str, ...] = ()
    category_rules: tuple[CategoryRule, ...] = ()
    restricted_schedule: tuple[ScheduleSlot, ...] = ()
    timezone_name: str = "Asia/Ho_Chi_Minh"
    safesearch_enabled: bool = False

    def __post_init__(self) -> None:
        """Kiểm tra chế độ lọc, chuẩn hóa danh sách domain và xác thực múi giờ IANA."""
        if not _is_rule_mode(self.mode):
            raise ValueError(f"unknown domain policy mode: {self.mode}")
        if not isinstance(self.safesearch_enabled, bool):
            raise ValueError("safesearch_enabled must be boolean")
        for field_name in ("hard_block", "explicit_allow"):
            values = tuple(normalize_domain(domain) for domain in getattr(self, field_name))
            object.__setattr__(self, field_name, values)
        if any(not isinstance(rule, CategoryRule) for rule in self.category_rules):
            raise ValueError("category_rules must contain CategoryRule values")
        if any(not isinstance(slot, ScheduleSlot) for slot in self.restricted_schedule):
            raise ValueError("restricted_schedule must contain ScheduleSlot values")
        object.__setattr__(self, "category_rules", tuple(self.category_rules))
        object.__setattr__(self, "restricted_schedule", tuple(self.restricted_schedule))
        try:
            ZoneInfo(self.timezone_name)
        except (ZoneInfoNotFoundError, TypeError) as error:
            raise ValueError(f"unknown policy timezone: {self.timezone_name}") from error

    @classmethod
    def from_mapping(
        cls, domains: Mapping[str, object], timezone_name: str = "Asia/Ho_Chi_Minh"
    ) -> DomainPolicy:
        """Chuyển phần domains của policy đã ký thành các rule và lịch có kiểu rõ ràng."""
        mode = domains.get("mode")
        if not _is_rule_mode(mode):
            raise ValueError("domain policy mode must be blocklist or allowlist")
        hard_block = domains.get("hard_block", ())
        explicit_allow = domains.get("explicit_allow", ())
        category_rules = domains.get("category_rules", ())
        restricted_schedule = domains.get("restricted_schedule", ())
        safesearch_enabled = domains.get("safesearch_enabled", False)
        for field_name, values in (
            ("hard_block", hard_block),
            ("explicit_allow", explicit_allow),
            ("category_rules", category_rules),
            ("restricted_schedule", restricted_schedule),
        ):
            if not isinstance(values, Sequence) or isinstance(values, (str, bytes)):
                raise ValueError(f"{field_name} must be an array")
        if any(not isinstance(domain, str) for domain in hard_block):
            raise ValueError("hard_block must contain strings")
        if any(not isinstance(domain, str) for domain in explicit_allow):
            raise ValueError("explicit_allow must contain strings")
        if not isinstance(safesearch_enabled, bool):
            raise ValueError("safesearch_enabled must be boolean")
        hard_block_domains = tuple(domain for domain in hard_block if isinstance(domain, str))
        explicit_allow_domains = tuple(domain for domain in explicit_allow if isinstance(domain, str))
        return cls(
            mode=mode,
            hard_block=hard_block_domains,
            explicit_allow=explicit_allow_domains,
            category_rules=tuple(CategoryRule.from_mapping(item) for item in category_rules),
            restricted_schedule=tuple(
                ScheduleSlot.from_mapping(item) for item in restricted_schedule
            ),
            timezone_name=timezone_name,
            safesearch_enabled=safesearch_enabled,
        )


@dataclass(frozen=True)
class DomainDecision:
    allowed: bool
    reason: str
    category: str | None = None


class DomainRuleEvaluator:
    def __init__(self, catalog: Sequence[DomainCatalogEntry] | None = None) -> None:
        """Tạo bảng tra domain từ catalog được truyền vào hoặc catalog chuẩn đi kèm Agent."""
        entries = load_catalog() if catalog is None else catalog
        self._catalog = {entry.domain: entry for entry in entries}

    @staticmethod
    def _matches(domain: str, rules: Sequence[str]) -> bool:
        """Kiểm tra truy vấn có khớp domain chính xác hoặc domain con theo ranh giới nhãn."""
        return any(domain_matches(domain, rule) for rule in rules)

    @staticmethod
    def _scheduled(policy: DomainPolicy, at: datetime) -> bool:
        """Đổi thời điểm có múi giờ sang múi giờ policy rồi kiểm tra các slot hạn chế."""
        if at.tzinfo is None or at.utcoffset() is None:
            raise ValueError("evaluation time must be timezone-aware")
        local_time = at.astimezone(ZoneInfo(policy.timezone_name))
        return any(slot.includes(local_time) for slot in policy.restricted_schedule)

    def evaluate(
        self,
        domain: str,
        policy: DomainPolicy | None,
        at: datetime | None = None,
    ) -> DomainDecision:
        """Áp dụng thứ tự ưu tiên protected, hard block, allow tường minh, rule danh mục và mode."""
        normalized = normalize_domain(domain)
        if policy is None:
            return DomainDecision(True, "UNMANAGED")

        entry = self._catalog.get(normalized)
        if entry is None:
            candidates = [
                candidate
                for candidate in self._catalog.values()
                if domain_matches(normalized, candidate.domain)
            ]
            entry = max(candidates, key=lambda candidate: len(candidate.domain), default=None)
        category = entry.category if entry else None
        if entry is not None and entry.protected:
            return DomainDecision(True, "PROTECTED_ALLOWLIST", category)
        if self._matches(normalized, DOH_CANARY_DOMAINS):
            return DomainDecision(False, "DOH_CANARY", "uncategorized")
        if self._matches(normalized, policy.hard_block):
            return DomainDecision(False, "HARD_BLOCK", category)

        scheduled = self._scheduled(policy, at or datetime.now().astimezone())
        if self._matches(normalized, policy.explicit_allow):
            if policy.mode == "blocklist":
                return DomainDecision(True, "EXPLICIT_ALLOW", category)
            return DomainDecision(scheduled, "EXPLICIT_ALLOW" if scheduled else "OUTSIDE_SCHEDULE", category)

        matching_rules = [
            rule
            for rule in policy.category_rules
            if any(domain_matches(normalized, rule_domain) for rule_domain in rule.domains)
        ]
        if matching_rules:
            matching_rules.sort(
                key=lambda rule: max(
                    len(rule_domain)
                    for rule_domain in rule.domains
                    if domain_matches(normalized, rule_domain)
                ),
                reverse=True,
            )
            rule = matching_rules[0]
            return self._decision_for(rule.decision, policy, scheduled, rule.category)

        if entry is not None:
            return self._decision_for(
                entry.default_decision_6_to_11, policy, scheduled, entry.category
            )

        return DomainDecision(policy.mode == "blocklist", "MODE_DEFAULT")

    @staticmethod
    def _decision_for(
        decision: str, policy: DomainPolicy, scheduled: bool, category: str
    ) -> DomainDecision:
        """Tạo quyết định cuối cùng từ loại rule, chế độ allowlist và trạng thái lịch."""
        if decision == "block":
            return DomainDecision(False, "CATEGORY_BLOCK", category)
        if decision == "restrict":
            return DomainDecision(scheduled, "RESTRICTED_SCHEDULE" if scheduled else "OUTSIDE_SCHEDULE", category)
        if policy.mode == "allowlist" and not scheduled:
            return DomainDecision(False, "OUTSIDE_SCHEDULE", category)
        return DomainDecision(True, "CATEGORY_ALLOW", category)
