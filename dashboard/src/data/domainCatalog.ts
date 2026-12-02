import catalogData from '../../../contracts/data/domain_catalog.json';
import type { WebCategory } from '../types/ogk';

export interface DomainCatalogEntry {
  domain: string;
  category: WebCategory;
  defaultDecision6To11: 'allow' | 'restrict' | 'block';
  sourceNote: string;
  protected?: boolean;
}

export const WEB_CATEGORY_META: Record<
  WebCategory,
  { label: string; description: string; default6To11: 'allow' | 'restrict' | 'block' }
> = {
  education: {
    label: 'Giáo dục & học liệu',
    description: 'Cổng trường học, từ điển, thư viện số và nền tảng học trực tuyến.',
    default6To11: 'allow',
  },
  entertainment: {
    label: 'Giải trí phù hợp lứa tuổi',
    description: 'Video thiếu nhi, truyện tranh giáo dục, nội dung giải trí lành mạnh.',
    default6To11: 'restrict',
  },
  social: {
    label: 'Mạng xã hội',
    description: 'Mạng xã hội và cộng đồng trò chuyện; mặc định hạn chế/chặn với nhóm 6–11 tuổi.',
    default6To11: 'block',
  },
  games: {
    label: 'Trò chơi trực tuyến',
    description: 'Cổng game trình duyệt và nền tảng chơi game trực tuyến.',
    default6To11: 'restrict',
  },
  inappropriate: {
    label: 'Không phù hợp lứa tuổi (mô phỏng)',
    description:
      'Chỉ chứa tên miền .example.test / .test trung tính để kiểm thử; tuyệt đối không dùng miền người lớn thật.',
    default6To11: 'block',
  },
  uncategorized: {
    label: 'Chưa phân loại',
    description: 'Tên miền mới hoặc chưa xác định danh mục; áp dụng quy tắc mặc định theo mode.',
    default6To11: 'restrict',
  },
};

const WEB_CATEGORIES: ReadonlySet<string> = new Set(Object.keys(WEB_CATEGORY_META));

if (catalogData.schema_version !== 1) {
  throw new Error('Unsupported shared domain catalog schema');
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null;
}

function isCatalogEntry(value: unknown): value is DomainCatalogEntry {
  return (
    isRecord(value) &&
    typeof value.domain === 'string' &&
    typeof value.category === 'string' &&
    WEB_CATEGORIES.has(value.category) &&
    (value.defaultDecision6To11 === 'allow' ||
      value.defaultDecision6To11 === 'restrict' ||
      value.defaultDecision6To11 === 'block') &&
    typeof value.sourceNote === 'string' &&
    value.sourceNote.trim().length > 0 &&
    (value.protected === undefined || typeof value.protected === 'boolean')
  );
}

const rawEntries: unknown = catalogData.entries;
if (!Array.isArray(rawEntries) || !rawEntries.every(isCatalogEntry)) {
  throw new Error('Shared domain catalog contains an invalid entry');
}

export const DOMAIN_CATALOG: readonly DomainCatalogEntry[] = Object.freeze(
  rawEntries.map((entry) => Object.freeze({ ...entry })),
);

export const PROTECTED_ALLOWLIST_ENTRIES: readonly DomainCatalogEntry[] = Object.freeze(
  DOMAIN_CATALOG.filter((entry) => entry.protected === true),
);
