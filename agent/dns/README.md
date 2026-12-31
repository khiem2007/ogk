# DNS proxy — A10 core

The package provides a pure-Python domain policy evaluator and a loopback-only UDP/TCP DNS forwarder. It does not configure Windows adapters; backup/apply/rollback/restore remain B09 work in `agent/windows/`.

## Shared catalog

`contracts/data/domain_catalog.json` is the canonical six-category dataset. Each entry has a normalized domain, category, age 6–11 default decision, provenance note, and optional `protected: true`. `load_catalog()` validates the schema version, all six categories, at least 200 unique entries, normalized domains, provenance, and protected entries. The dashboard's `dashboard/src/data/domainCatalog.ts` exports typed views of the same JSON.

Protected catalog entries are always allowed before evaluating configurable rules. A configured hard block still wins over explicit allow for all non-protected domains. Domain matching uses IDNA ASCII normalization and label boundaries.

## Policy and proxy

Create a policy from the signed snapshot's `policy.domains` and device timezone:

```python
from agent.dns import DNSProxy, DNSProxyServer, DomainPolicy

domain_policy = DomainPolicy.from_mapping(snapshot["policy"]["domains"], snapshot["policy"]["timezone"])
proxy = DNSProxy(upstream_host="1.1.1.1", policy=lambda: domain_policy)
server = DNSProxyServer(proxy, host="127.0.0.1", port=53)
server.start()
```

The upstream must be a numeric, non-loopback unicast IP. The listener rejects non-loopback bind addresses. UDP truncation is retried over TCP; upstream errors return `SERVFAIL`. The bounded cache uses answer TTLs, caps cache TTL, and keeps UDP/TCP entries separate. Normal requests are not logged, and failure logs omit query names.

With `safesearch_enabled`, `www.google.com` is answered as a CNAME to `forcesafesearch.google.com`, following [Google's network-level SafeSearch guidance](https://support.google.com/websearch/answer/186669?hl=en). This DNS mapping alone is not proof SafeSearch works end to end; verify it with `nslookup` and a browser in a controlled lab. YouTube Restricted Mode and regional Google domains are not implemented here.

No policy means pass-through. The proxy does not start a service, change system DNS, intercept HTTPS, or claim to prevent DoH/VPN/cached-connection bypass.

## Tests

```powershell
python -m pytest agent/tests/test_dns_catalog.py agent/tests/test_dns_rules.py agent/tests/test_dns_proxy.py -q
python -m pytest agent/tests -q
```

Socket tests bind ephemeral loopback ports and use an injected fake upstream; they do not send DNS queries to external services or alter host DNS configuration.
