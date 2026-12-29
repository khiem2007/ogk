import {
  DOMAIN_CATALOG,
  PROTECTED_ALLOWLIST_ENTRIES,
  type DomainCatalogEntry,
} from '../data/domainCatalog';
import type { PolicyDocument } from '../types/ogk';

const PROTECTED_DOMAINS = PROTECTED_ALLOWLIST_ENTRIES.map((entry) => entry.domain);

export type EffectiveDomainStatus = 'protected' | 'blocked' | 'allowed' | 'restricted';

export interface EffectiveDomainAccess {
  status: EffectiveDomainStatus;
  source: string;
}

export function domainMatchesRule(queryDomain: string, ruleDomain: string): boolean {
  const query = queryDomain.trim().toLowerCase().replace(/\.+$/, '');
  const rule = ruleDomain.trim().toLowerCase().replace(/\.+$/, '');
  if (!query || !rule) return false;
  return query === rule || query.endsWith(`.${rule}`);
}

export function isProtectedDomain(domain: string): boolean {
  return PROTECTED_DOMAINS.some((protectedDomain) => domainMatchesRule(domain, protectedDomain));
}

export function findCatalogEntry(domain: string): DomainCatalogEntry | undefined {
  const normalized = domain.trim().toLowerCase().replace(/\.+$/, '');
  const exact = DOMAIN_CATALOG.find((entry) => entry.domain === normalized);
  if (exact) return exact;
  let best: DomainCatalogEntry | undefined;
  for (const entry of DOMAIN_CATALOG) {
    if (domainMatchesRule(normalized, entry.domain)) {
      if (!best || entry.domain.length > best.domain.length) {
        best = entry;
      }
    }
  }
  return best;
}

/**
 * Mirrors agent/dns/rules.py DomainRuleEvaluator precedence:
 * protected -> hard_block -> explicit_allow -> category_rules -> catalog default -> mode.
 */
export function getEffectiveDomainAccess(
  domain: string,
  domains: PolicyDocument['domains'],
  catalogEntry: DomainCatalogEntry | undefined = findCatalogEntry(domain),
): EffectiveDomainAccess {
  const normalized = domain.trim().toLowerCase().replace(/\.+$/, '');
  if (catalogEntry?.protected || isProtectedDomain(normalized)) {
    return { status: 'protected', source: 'Protected Allowlist (NT6)' };
  }
  if (domains.hard_block.some((rule) => domainMatchesRule(normalized, rule))) {
    return { status: 'blocked', source: 'Chặn cứng' };
  }
  if (domains.explicit_allow.some((rule) => domainMatchesRule(normalized, rule))) {
    return domains.mode === 'allowlist'
      ? { status: 'restricted', source: 'Ngoại lệ theo khung giờ' }
      : { status: 'allowed', source: 'Cho phép riêng' };
  }

  const matchingRules = domains.category_rules
    .filter((rule) => rule.domains.some((item) => domainMatchesRule(normalized, item)))
    .sort((a, b) => {
      const maxA = Math.max(
        0,
        ...a.domains.filter((item) => domainMatchesRule(normalized, item)).map((item) => item.length),
      );
      const maxB = Math.max(
        0,
        ...b.domains.filter((item) => domainMatchesRule(normalized, item)).map((item) => item.length),
      );
      return maxB - maxA;
    });

  if (matchingRules.length > 0) {
    const decision = matchingRules[0].decision;
    if (decision === 'block') return { status: 'blocked', source: 'Quy tắc nhóm' };
    if (decision === 'restrict') return { status: 'restricted', source: 'Hạn chế theo giờ' };
    return domains.mode === 'allowlist'
      ? { status: 'restricted', source: 'Allowlist theo giờ' }
      : { status: 'allowed', source: 'Quy tắc nhóm' };
  }

  if (catalogEntry) {
    const decision = catalogEntry.defaultDecision6To11;
    if (decision === 'block') return { status: 'blocked', source: 'Mặc định 6–11 tuổi' };
    if (decision === 'restrict') return { status: 'restricted', source: 'Hạn chế mặc định' };
    return domains.mode === 'allowlist'
      ? { status: 'restricted', source: 'Allowlist theo giờ' }
      : { status: 'allowed', source: 'Mặc định 6–11 tuổi' };
  }

  return domains.mode === 'blocklist'
    ? { status: 'allowed', source: 'Chế độ Blocklist' }
    : { status: 'blocked', source: 'Chế độ Allowlist' };
}

/**
 * Turn a domain's access permission ON ('allow') or OFF ('block') while keeping
 * hard_block and explicit_allow mutually exclusive so toggling always takes effect.
 */
export function setDomainAccessPermission(
  domains: PolicyDocument['domains'],
  domain: string,
  access: 'allow' | 'block',
  catalogEntry: DomainCatalogEntry | undefined = findCatalogEntry(domain),
): PolicyDocument['domains'] {
  const normalized = domain.trim().toLowerCase().replace(/\.+$/, '');
  const withoutHardBlock = domains.hard_block.filter((item) => item !== normalized);
  const withoutExplicitAllow = domains.explicit_allow.filter((item) => item !== normalized);

  if (access === 'block') {
    if (catalogEntry?.protected || isProtectedDomain(normalized)) {
      return domains;
    }
    return {
      ...domains,
      hard_block: [...withoutHardBlock, normalized],
      explicit_allow: withoutExplicitAllow,
    };
  }

  const baseCandidate: PolicyDocument['domains'] = {
    ...domains,
    hard_block: withoutHardBlock,
    explicit_allow: withoutExplicitAllow,
  };
  const baseAccess = getEffectiveDomainAccess(normalized, baseCandidate, catalogEntry);
  if (baseAccess.status === 'allowed' || baseAccess.status === 'protected') {
    return baseCandidate;
  }
  return {
    ...baseCandidate,
    explicit_allow: [...withoutExplicitAllow, normalized],
  };
}
