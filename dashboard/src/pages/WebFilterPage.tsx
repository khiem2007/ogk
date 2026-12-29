import { useEffect, useMemo, useState } from 'react';
import {
  DOMAIN_CATALOG,
  PROTECTED_ALLOWLIST_ENTRIES,
  WEB_CATEGORY_META,
} from '../data/domainCatalog';
import type {
  DeviceInfo,
  PolicyDocument,
  PolicySnapshotResponse,
  RuleDecision,
  ScheduleSlot,
  WebCategory,
} from '../types/ogk';
import { DAY_LABELS, normalizeDomainInput, validateScheduleSlots } from '../utils/validation';
import {
  getEffectiveDomainAccess,
  isProtectedDomain,
  setDomainAccessPermission,
} from '../utils/webFilter';

interface WebFilterPageProps {
  device: DeviceInfo | null;
  snapshot: PolicySnapshotResponse | null;
  isReadOnly: boolean;
  onSavePolicy: (expectedVersion: number, policy: PolicyDocument) => Promise<void>;
}

export function WebFilterPage({
  device,
  snapshot,
  isReadOnly,
  onSavePolicy,
}: WebFilterPageProps) {
  const [draft, setDraft] = useState<PolicyDocument | null>(null);
  const [baseVersion, setBaseVersion] = useState(1);
  const [searchQuery, setSearchQuery] = useState('');
  const [categoryFilter, setCategoryFilter] = useState<'all' | WebCategory>('all');
  const [newDomain, setNewDomain] = useState('');
  const [domainTargetList, setDomainTargetList] = useState<'hard_block' | 'explicit_allow'>(
    'hard_block',
  );
  const [webSchedDay, setWebSchedDay] = useState(0);
  const [webSchedStart, setWebSchedStart] = useState('17:00');
  const [webSchedEnd, setWebSchedEnd] = useState('20:00');
  const [message, setMessage] = useState<{ kind: 'info' | 'danger' | 'warn'; text: string } | null>(
    null,
  );

  useEffect(() => {
    if (snapshot) {
      setDraft(structuredClone(snapshot.policy));
      setBaseVersion(snapshot.policy_version);
      setMessage(null);
    } else {
      setDraft(null);
    }
  }, [snapshot]);

  const filteredCatalog = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return DOMAIN_CATALOG.filter((item) => {
      if (categoryFilter !== 'all' && item.category !== categoryFilter) {
        return false;
      }
      if (q && !item.domain.includes(q) && !item.sourceNote.toLowerCase().includes(q)) {
        return false;
      }
      return true;
    });
  }, [searchQuery, categoryFilter]);

  if (!device || !snapshot || !draft) {
    return (
      <section className="card">
        <p className="metric-sub">Hãy chọn thiết bị để cấu hình lọc web.</p>
      </section>
    );
  }

  function setCategoryDecision(category: WebCategory, decision: RuleDecision) {
    if (!draft) return;
    const updatedRules = [
      ...draft.domains.category_rules.filter((rule) => rule.category !== category),
      { category, decision, domains: DOMAIN_CATALOG.filter((entry) => entry.category === category).map((entry) => entry.domain) },
    ];
    setDraft({
      ...draft,
      domains: {
        ...draft.domains,
        category_rules: updatedRules,
      },
    });
  }

  function handleAddCustomDomain() {
    if (!draft) return;
    const normalized = normalizeDomainInput(newDomain);
    if (!normalized) {
      setMessage({
        kind: 'danger',
        text: 'Tên miền không hợp lệ (chỉ nhập tên miền cấp hai/con như example.test, không nhập URL).',
      });
      return;
    }
    if (domainTargetList === 'hard_block' && isProtectedDomain(normalized)) {
      setMessage({
        kind: 'danger',
        text: `Miền "${normalized}" nằm trong Protected Allowlist (NT6 — trường học/111/cứu hộ), tuyệt đối không thể đưa vào danh sách chặn.`,
      });
      return;
    }
    const oppositeList: 'hard_block' | 'explicit_allow' =
      domainTargetList === 'hard_block' ? 'explicit_allow' : 'hard_block';
    const current = draft.domains[domainTargetList];
    const removedFromOpposite = draft.domains[oppositeList].includes(normalized);
    if (current.includes(normalized) && !removedFromOpposite) {
      setMessage({ kind: 'warn', text: `Miền "${normalized}" đã có trong danh sách.` });
      return;
    }
    setDraft({
      ...draft,
      domains: {
        ...draft.domains,
        [domainTargetList]: current.includes(normalized) ? current : [...current, normalized],
        [oppositeList]: draft.domains[oppositeList].filter((item) => item !== normalized),
      },
    });
    setNewDomain('');
    setMessage({
      kind: 'info',
      text: removedFromOpposite
        ? `Đã chuyển "${normalized}" sang ${domainTargetList} và gỡ khỏi ${oppositeList} (nhớ bấm Lưu để áp dụng).`
        : `Đã thêm "${normalized}" vào ${domainTargetList} (nhớ bấm Lưu để áp dụng).`,
    });
  }

  function handleToggleDomainAccess(domain: string, access: 'allow' | 'block') {
    if (!draft) return;
    if (access === 'block' && isProtectedDomain(domain)) {
      setMessage({
        kind: 'danger',
        text: `Miền "${domain}" nằm trong Protected Allowlist (NT6 — trường học/111/cứu hộ), tuyệt đối không thể chặn.`,
      });
      return;
    }
    setDraft({
      ...draft,
      domains: setDomainAccessPermission(draft.domains, domain, access),
    });
    setMessage({
      kind: 'info',
      text:
        access === 'block'
          ? `Đã đặt trạng thái Tắt quyền (chặn) cho "${domain}" — bấm Lưu cấu hình lọc web để áp dụng.`
          : `Đã đặt trạng thái Bật quyền (mở) cho "${domain}" — bấm Lưu cấu hình lọc web để áp dụng.`,
    });
  }

  function handleRemoveCustomDomain(listKey: 'hard_block' | 'explicit_allow', domain: string) {
    if (!draft) return;
    setDraft({
      ...draft,
      domains: {
        ...draft.domains,
        [listKey]: draft.domains[listKey].filter((item) => item !== domain),
      },
    });
    setMessage({ kind: 'info', text: `Đã gỡ "${domain}" khỏi ${listKey} (nhớ bấm Lưu để áp dụng).` });
  }

  function handleAddRestrictedSlot() {
    if (!draft) return;
    const candidate: ScheduleSlot = { day_of_week: webSchedDay, start: webSchedStart, end: webSchedEnd };
    const nextSlots = [...(draft.domains.restricted_schedule ?? []), candidate];
    const check = validateScheduleSlots(nextSlots);
    if (!check.valid) {
      setMessage({ kind: 'danger', text: check.errors.join(' ') });
      return;
    }
    setDraft({
      ...draft,
      domains: {
        ...draft.domains,
        restricted_schedule: nextSlots,
      },
    });
    setMessage({
      kind: 'info',
      text: `Đã thêm khung giờ mở web hạn chế ${DAY_LABELS[webSchedDay]} ${webSchedStart}–${webSchedEnd}.`,
    });
  }

  function handleRemoveRestrictedSlot(index: number) {
    if (!draft) return;
    setDraft({
      ...draft,
      domains: {
        ...draft.domains,
        restricted_schedule: (draft.domains.restricted_schedule ?? []).filter((_, idx) => idx !== index),
      },
    });
  }

  async function handleSave() {
    if (!draft) return;
    const check = validateScheduleSlots(draft.domains.restricted_schedule ?? []);
    if (!check.valid) {
      setMessage({ kind: 'danger', text: check.errors.join(' ') });
      return;
    }
    try {
      await onSavePolicy(baseVersion, draft);
      setMessage({ kind: 'info', text: 'Đã lưu cấu hình lọc web lên Server.' });
    } catch (err) {
      setMessage({
        kind: 'danger',
        text: err instanceof Error ? err.message : 'Lỗi khi lưu cấu hình lọc web.',
      });
    }
  }

  return (
    <div>
      <section className="card">
        <h2 className="card-title">Lọc web theo 6 nhóm & SafeSearch (DNS Proxy 127.0.0.1:53)</h2>
        <p className="metric-sub" style={{ margin: 0 }}>
          Chế độ lọc không giải mã HTTPS và không lưu lịch sử từng URL (NT2). Chế độ{' '}
          <strong>"Hạn chế"</strong> nghĩa là chỉ mở trong khung giờ cấu hình, DNS không đo được
          thời gian đọc từng trang web.
        </p>
      </section>

      {message && (
        <div
          className={`alert ${
            message.kind === 'danger'
              ? 'alert-danger'
              : message.kind === 'warn'
                ? 'alert-warn'
                : 'alert-info'
          }`}
          role="alert"
        >
          {message.text}
        </div>
      )}

      <div className="ogk-grid-2">
        <section className="card">
          <h3 className="card-title">1. Cấu hình 6 danh mục nội dung (PDF F2.3)</h3>
          <div style={{ marginBottom: 12 }}>
            <label className="ogk-field-inline">
              <span>Chế độ mặc định với miền chưa khai báo:</span>
              <select
                className="ogk-select"
                disabled={isReadOnly}
                value={draft.domains.mode}
                onChange={(e) =>
                  setDraft({
                    ...draft,
                    domains: {
                      ...draft.domains,
                      mode: e.target.value as 'blocklist' | 'allowlist',
                    },
                  })
                }
              >
                <option value="blocklist">Blocklist (cho phép trừ miền/nhóm chặn)</option>
                <option value="allowlist">Allowlist (chỉ mở danh sách cho phép)</option>
              </select>
            </label>
            <div className="metric-sub" style={{ marginTop: 6 }}>
              Lưu ý: Nhóm chưa đặt quy tắc riêng sẽ vẫn áp dụng mặc định bảo vệ 6–11 tuổi theo bảng
              phân loại trên DNS Proxy (chọn &ldquo;Cho phép&rdquo; và lưu nếu muốn mở).
            </div>
          </div>

          <div className="ogk-table-wrap">
            <table className="ogk-table">
              <thead>
                <tr>
                  <th>Nhóm nội dung</th>
                  <th>Quy tắc hiện tại</th>
                </tr>
              </thead>
              <tbody>
                {(Object.keys(WEB_CATEGORY_META) as WebCategory[]).map((cat) => {
                  const rule = draft.domains.category_rules.find((r) => r.category === cat);
                  const decision = rule?.decision;
                  const saved = snapshot.policy.domains.category_rules.find((r) => r.category === cat);
                  return (
                    <tr key={cat}>
                      <td>
                        <strong>{WEB_CATEGORY_META[cat].label}</strong>
                        <div className="metric-sub">{WEB_CATEGORY_META[cat].description}</div>
                      </td>
                      <td>
                        {!rule && (
                          <div className="metric-sub">
                            Chưa đặt quy tắc riêng; DNS Proxy dùng mặc định 6–11 tuổi cho miền trong
                            bảng và chế độ {draft.domains.mode} cho miền ngoài bảng.
                          </div>
                        )}
                        {rule && saved?.decision !== decision && <div className="metric-sub">Thay đổi chưa lưu</div>}
                        <div style={{ display: 'flex', gap: 4 }}>
                          {(['block', 'restrict', 'allow'] as RuleDecision[]).map((choice) => (
                            <button
                              key={choice}
                              type="button"
                              disabled={isReadOnly}
                              className={`btn btn-sm ${
                                decision === choice
                                  ? choice === 'block'
                                    ? 'btn-danger'
                                    : choice === 'restrict'
                                      ? 'btn-warn'
                                      : 'btn-primary'
                                  : ''
                              }`}
                              onClick={() => setCategoryDecision(cat, choice)}
                            >
                              {choice === 'block'
                                ? 'Chặn'
                                : choice === 'restrict'
                                  ? 'Hạn chế'
                                  : 'Cho phép'}
                            </button>
                          ))}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>

        <section className="card">
          <h3 className="card-title">2. SafeSearch DNS & Protected Allowlist (NT6)</h3>

          <div
            style={{
              padding: 12,
              border: '1px solid var(--border-soft)',
              borderRadius: 10,
              marginBottom: 14,
            }}
          >
            <label style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 10 }}>
              <span>
                <strong>Cưỡng chế SafeSearch qua DNS</strong>
                <div className="metric-sub">
                  Ánh xạ bản ghi DNS (vd: forcesafesearch.google.com). YouTube Restricted Mode là mở
                  rộng riêng.
                </div>
              </span>
              <input
                type="checkbox"
                disabled={isReadOnly}
                checked={draft.domains.safesearch_enabled}
                onChange={(e) =>
                  setDraft({
                    ...draft,
                    domains: {
                      ...draft.domains,
                      safesearch_enabled: e.target.checked,
                    },
                  })
                }
              />
            </label>
            <div style={{ marginTop: 8 }}>
              {draft.domains.safesearch_verified_by_dns ? (
                <span className="pill pill-online">
                  Đã xác nhận hoạt động qua nslookup & trình duyệt
                </span>
              ) : (
                <div className="alert alert-warn" style={{ marginBottom: 0 }}>
                  <strong>Chưa xác nhận thực tế:</strong> Công tắc mới lưu ý định cấu hình (C08).
                  Chỉ được báo "Đã bật" sau khi A10/B09 vượt qua kiểm tra <code>nslookup</code> và
                  trình duyệt trên Windows VM.
                </div>
              )}
            </div>
          </div>

          <h4 className="card-title" style={{ fontSize: '0.95rem' }}>
            Danh sách miễn chặn vĩnh viễn — Protected Allowlist (NT6)
          </h4>
          <p className="metric-sub" style={{ marginTop: 0 }}>
            Khóa cứng ở mức chính sách và UI: phụ huynh không thể xóa hoặc ghi đè cổng trường học,
            Tổng đài 111 và cứu hộ.
          </p>
          <ul style={{ listStyle: 'none', padding: 0, margin: '8px 0 14px' }}>
            {PROTECTED_ALLOWLIST_ENTRIES.map((entry) => (
              <li
                key={entry.domain}
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  padding: '6px 10px',
                  background: 'var(--bg-soft)',
                  border: '1px solid var(--border-soft)',
                  borderRadius: 6,
                  marginBottom: 6,
                }}
              >
                <div>
                  <code>{entry.domain}</code>
                  <div className="metric-sub">{entry.sourceNote}</div>
                </div>
                <span className="pill pill-online">Khóa bảo vệ</span>
              </li>
            ))}
          </ul>

          {!isReadOnly && (
            <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginBottom: 10 }}>
              <select
                className="ogk-select"
                value={domainTargetList}
                onChange={(e) =>
                  setDomainTargetList(e.target.value as 'hard_block' | 'explicit_allow')
                }
                aria-label="Danh sách đích"
              >
                <option value="hard_block">Chặn cứng (hard_block)</option>
                <option value="explicit_allow">Ngoại lệ cho phép (explicit_allow)</option>
              </select>
              <input
                className="ogk-input"
                style={{ flex: 1 }}
                placeholder="domain.example.test"
                value={newDomain}
                onChange={(e) => setNewDomain(e.target.value)}
                aria-label="Tên miền tùy chỉnh"
              />
              <button type="button" className="btn btn-sm" onClick={handleAddCustomDomain}>
                Thêm miền
              </button>
            </div>
          )}

          <div className="metric-sub" style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
            <div>
              <strong>Chặn cứng:</strong>{' '}
              {draft.domains.hard_block.length === 0 ? (
                'Trống'
              ) : (
                <span style={{ display: 'inline-flex', flexWrap: 'wrap', gap: 4 }}>
                  {draft.domains.hard_block.map((domain) => (
                    <span key={domain} className="pill pill-offline" style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                      {domain}
                      {!isReadOnly && (
                        <>
                          <button
                            type="button"
                            style={{ border: 'none', background: 'transparent', cursor: 'pointer', fontSize: '0.75rem', textDecoration: 'underline', padding: 0 }}
                            aria-label={`Bật quyền ${domain}`}
                            onClick={() => handleToggleDomainAccess(domain, 'allow')}
                          >
                            Bật quyền
                          </button>
                          <button
                            type="button"
                            style={{ border: 'none', background: 'transparent', cursor: 'pointer', fontWeight: 700, marginLeft: 2 }}
                            aria-label={`Gỡ chặn cứng ${domain}`}
                            onClick={() => handleRemoveCustomDomain('hard_block', domain)}
                          >
                            ×
                          </button>
                        </>
                      )}
                    </span>
                  ))}
                </span>
              )}
            </div>
            <div>
              <strong>Cho phép riêng:</strong>{' '}
              {draft.domains.explicit_allow.length === 0 ? (
                'Trống'
              ) : (
                <span style={{ display: 'inline-flex', flexWrap: 'wrap', gap: 4 }}>
                  {draft.domains.explicit_allow.map((domain) => (
                    <span key={domain} className="pill pill-online" style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                      {domain}
                      {!isReadOnly && (
                        <>
                          <button
                            type="button"
                            style={{ border: 'none', background: 'transparent', cursor: 'pointer', fontSize: '0.75rem', textDecoration: 'underline', padding: 0 }}
                            aria-label={`Tắt quyền ${domain}`}
                            onClick={() => handleToggleDomainAccess(domain, 'block')}
                          >
                            Tắt quyền
                          </button>
                          <button
                            type="button"
                            style={{ border: 'none', background: 'transparent', cursor: 'pointer', fontWeight: 700, marginLeft: 2 }}
                            aria-label={`Gỡ cho phép riêng ${domain}`}
                            onClick={() => handleRemoveCustomDomain('explicit_allow', domain)}
                          >
                            ×
                          </button>
                        </>
                      )}
                    </span>
                  ))}
                </span>
              )}
            </div>
          </div>

          <div style={{ marginTop: 14, paddingTop: 12, borderTop: '1px dashed var(--border-soft)' }}>
            <h4 className="card-title" style={{ fontSize: '0.95rem' }}>
              Khung giờ cho phép nhóm “Hạn chế” / Allowlist
            </h4>
            <p className="metric-sub" style={{ marginTop: 0 }}>
              Nếu đặt nhóm ở chế độ <strong>Hạn chế</strong> mà chưa thêm khung giờ nào, DNS sẽ chặn nhóm đó cả ngày.
            </p>
            {!isReadOnly && (
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, alignItems: 'center', marginBottom: 8 }}>
                <select
                  className="ogk-select"
                  value={webSchedDay}
                  onChange={(e) => setWebSchedDay(Number(e.target.value))}
                  aria-label="Thứ mở web hạn chế"
                >
                  {DAY_LABELS.map((d, i) => (
                    <option key={d} value={i}>
                      {d}
                    </option>
                  ))}
                </select>
                <input
                  className="ogk-input"
                  style={{ width: 82 }}
                  value={webSchedStart}
                  onChange={(e) => setWebSchedStart(e.target.value)}
                  aria-label="Giờ bắt đầu mở web hạn chế"
                />
                <span>–</span>
                <input
                  className="ogk-input"
                  style={{ width: 82 }}
                  value={webSchedEnd}
                  onChange={(e) => setWebSchedEnd(e.target.value)}
                  aria-label="Giờ kết thúc mở web hạn chế"
                />
                <button type="button" className="btn btn-sm" onClick={handleAddRestrictedSlot}>
                  Thêm khung web
                </button>
              </div>
            )}
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
              {(draft.domains.restricted_schedule ?? []).length === 0 ? (
                <span className="metric-sub">Chưa cấu hình khung giờ mở web hạn chế.</span>
              ) : (
                (draft.domains.restricted_schedule ?? []).map((slot, idx) => (
                  <span key={`${slot.day_of_week}-${slot.start}-${idx}`} className="pill pill-degraded">
                    {DAY_LABELS[slot.day_of_week]} {slot.start}–{slot.end}
                    {!isReadOnly && (
                      <button
                        type="button"
                        style={{ border: 'none', background: 'transparent', cursor: 'pointer', fontWeight: 700, marginLeft: 4 }}
                        aria-label={`Xóa khung web ${DAY_LABELS[slot.day_of_week]} ${slot.start}-${slot.end}`}
                        onClick={() => handleRemoveRestrictedSlot(idx)}
                      >
                        ×
                      </button>
                    )}
                  </span>
                ))
              )}
            </div>
          </div>
        </section>
      </div>

      <section className="card">
        <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', gap: 10 }}>
          <div>
            <h3 className="card-title">
              3. Bảng phân loại tên miền ({DOMAIN_CATALOG.length} mục / 6 nhóm)
            </h3>
            <p className="metric-sub" style={{ marginTop: 0 }}>
              Đạt chuẩn ≥ 200 mục theo PDF; nhóm không phù hợp lứa tuổi chỉ dùng miền{' '}
              <code>.example.test</code> trung tính, không dùng miền người lớn thật.
            </p>
          </div>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            <input
              className="ogk-input"
              placeholder="Tìm tên miền hoặc nguồn..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              aria-label="Tìm kiếm trong bảng phân loại"
            />
            <select
              className="ogk-select"
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value as 'all' | WebCategory)}
              aria-label="Lọc theo nhóm"
            >
              <option value="all">Tất cả 6 nhóm ({DOMAIN_CATALOG.length})</option>
              {(Object.keys(WEB_CATEGORY_META) as WebCategory[]).map((cat) => (
                <option key={cat} value={cat}>
                  {WEB_CATEGORY_META[cat].label}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="ogk-table-wrap" style={{ maxHeight: 280, overflowY: 'auto', marginTop: 10 }}>
          <table className="ogk-table">
            <thead>
              <tr>
                <th>Tên miền</th>
                <th>Nhóm</th>
                <th>Mặc định 6–11 tuổi</th>
                <th>Quyền truy cập</th>
                <th>Nguồn / Ghi chú (Provenance)</th>
              </tr>
            </thead>
            <tbody>
              {filteredCatalog.slice(0, 60).map((entry) => {
                const effective = getEffectiveDomainAccess(entry.domain, draft.domains, entry);
                const statusLabel =
                  effective.status === 'protected'
                    ? 'Khóa bảo vệ'
                    : effective.status === 'blocked'
                      ? 'Đang chặn'
                      : effective.status === 'restricted'
                        ? 'Hạn chế giờ'
                        : 'Đang mở';
                const pillClass =
                  effective.status === 'blocked'
                    ? 'pill-offline'
                    : effective.status === 'restricted'
                      ? 'pill-degraded'
                      : 'pill-online';
                return (
                  <tr key={entry.domain}>
                    <td>
                      <code>{entry.domain}</code>
                    </td>
                    <td>{WEB_CATEGORY_META[entry.category].label}</td>
                    <td>{entry.defaultDecision6To11}</td>
                    <td>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
                        <span className={`pill ${pillClass}`} title={effective.source}>
                          {statusLabel}
                        </span>
                        {!isReadOnly && effective.status !== 'protected' && (
                          <button
                            type="button"
                            className={`btn btn-sm ${effective.status === 'blocked' ? 'btn-primary' : 'btn-danger'}`}
                            aria-label={`${effective.status === 'blocked' ? 'Bật quyền' : 'Tắt quyền'} ${entry.domain}`}
                            onClick={() =>
                              handleToggleDomainAccess(
                                entry.domain,
                                effective.status === 'blocked' ? 'allow' : 'block',
                              )
                            }
                          >
                            {effective.status === 'blocked' ? 'Bật quyền' : 'Tắt quyền'}
                          </button>
                        )}
                      </div>
                    </td>
                    <td>{entry.sourceNote}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <div className="metric-sub" style={{ marginTop: 8 }}>
          Đang hiển thị {Math.min(60, filteredCatalog.length)} / {filteredCatalog.length} kết quả
          khớp (tổng bộ dữ liệu: {DOMAIN_CATALOG.length} tên miền).
        </div>

        <div className="alert alert-info" style={{ marginTop: 12 }}>
          <strong>Giới hạn DNS / DoH / VPN (F2.5, M2–M3):</strong> DNS proxy chỉ lọc tên miền ở
          tầng phân giải <code>127.0.0.1:53</code>; nếu trình duyệt bật DoH (DNS-over-HTTPS), dùng
          VPN hoặc đổi DNS thủ công bằng quyền Administrator, bộ lọc có thể bị vượt qua. Nhóm kiểm
          chứng và ghi rõ giới hạn trong phụ lục M3.
        </div>

        {!isReadOnly && (
          <button type="button" className="btn btn-primary" onClick={() => void handleSave()}>
            Lưu cấu hình lọc web (v{baseVersion})
          </button>
        )}
      </section>
    </div>
  );
}
