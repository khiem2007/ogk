"""Loopback DNS filtering proxy."""

from agent.dns.catalog import DomainCatalogEntry, load_catalog
from agent.dns.proxy import DNSProxy, DNSProxyServer
from agent.dns.rules import DomainDecision, DomainPolicy, DomainRuleEvaluator

__all__ = [
    "DNSProxy",
    "DNSProxyServer",
    "DomainCatalogEntry",
    "DomainDecision",
    "DomainPolicy",
    "DomainRuleEvaluator",
    "load_catalog",
]
