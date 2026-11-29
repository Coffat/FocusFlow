import { components } from '../../../core/api/schema';

export type LearningResourcePayload = components['schemas']['LearningResourceSchema'];

export type TaskResourceType = 'DOCS' | 'VIDEO' | 'ARTICLE' | 'COURSE' | 'USER_UPLOAD' | 'OTHER';

export type EditableTaskResourceType = Exclude<TaskResourceType, 'USER_UPLOAD' | 'OTHER'>;

export interface NormalizedTaskResource {
  readonly title: string;
  readonly url: string;
  readonly type: TaskResourceType;
  readonly description: string | null;
  readonly hostname: string;
  readonly isInternalKnowledgeSource: boolean;
}

const INTERNAL_KNOWLEDGE_SOURCE_REGEX = /^#knowledge-source-[0-9a-fA-F-]+$/;

export interface EditableResourceTypeOption {
  readonly value: EditableTaskResourceType;
  readonly label: string;
}

export const EDITABLE_RESOURCE_TYPE_OPTIONS: readonly EditableResourceTypeOption[] = [
  { value: 'DOCS', label: 'Tài liệu chính thức' },
  { value: 'ARTICLE', label: 'Bài viết' },
  { value: 'VIDEO', label: 'Video' },
  { value: 'COURSE', label: 'Khóa học' },
];

function hasControlCharacters(value: string): boolean {
  for (let i = 0; i < value.length; i += 1) {
    const code = value.charCodeAt(i);
    if (code <= 0x1f || code === 0x7f) {
      return true;
    }
  }
  return false;
}

function parseSafeHttpUrl(raw: unknown): { readonly trimmed: string; readonly parsed: URL } | null {
  if (typeof raw !== 'string') {
    return null;
  }
  const trimmed = raw.trim();
  if (!trimmed || hasControlCharacters(trimmed)) {
    return null;
  }
  try {
    const parsed = new URL(trimmed);
    if ((parsed.protocol === 'http:' || parsed.protocol === 'https:') && parsed.hostname.length > 0) {
      return { trimmed, parsed };
    }
    return null;
  } catch {
    return null;
  }
}

function parseInternalKnowledgeSourceRef(raw: unknown): string | null {
  if (typeof raw !== 'string') {
    return null;
  }
  const trimmed = raw.trim();
  if (!trimmed || hasControlCharacters(trimmed)) {
    return null;
  }
  if (!INTERNAL_KNOWLEDGE_SOURCE_REGEX.test(trimmed)) {
    return null;
  }
  return trimmed;
}

export function isSafeHttpUrl(url: string): boolean {
  return parseSafeHttpUrl(url) !== null;
}

export function isInternalKnowledgeSourceUrl(url: string): boolean {
  return parseInternalKnowledgeSourceRef(url) !== null;
}

export function canonicalizeHttpUrl(url: string): string | null {
  const result = parseSafeHttpUrl(url);
  if (!result) {
    return null;
  }
  const { parsed } = result;
  const pathname = parsed.pathname.length > 1 && parsed.pathname.endsWith('/')
    ? parsed.pathname.slice(0, -1)
    : parsed.pathname;
  return `${parsed.protocol}//${parsed.host.toLowerCase()}${pathname}${parsed.search}${parsed.hash}`;
}

export function canonicalizeResourceUrl(url: string): string | null {
  const httpCanonical = canonicalizeHttpUrl(url);
  if (httpCanonical) {
    return httpCanonical;
  }
  const internalRef = parseInternalKnowledgeSourceRef(url);
  if (internalRef) {
    return internalRef.toLowerCase();
  }
  return null;
}

export function normalizeResourceType(rawType: unknown): TaskResourceType {
  if (typeof rawType !== 'string' || !rawType.trim()) {
    return 'DOCS';
  }
  const normalized = rawType.trim().toUpperCase().replace(/[\s-]+/g, '_');
  switch (normalized) {
    case 'DOCS':
    case 'DOC':
    case 'DOCUMENTATION':
    case 'OFFICIAL_DOCS':
    case 'REFERENCE':
      return 'DOCS';
    case 'VIDEO':
    case 'YOUTUBE':
    case 'LECTURE':
      return 'VIDEO';
    case 'ARTICLE':
    case 'BLOG':
    case 'TUTORIAL':
    case 'GUIDE':
      return 'ARTICLE';
    case 'COURSE':
    case 'MOOC':
      return 'COURSE';
    case 'USER_UPLOAD':
    case 'UPLOAD':
    case 'PDF':
    case 'FILE':
    case 'RAG':
    case 'KNOWLEDGE_BASE':
      return 'USER_UPLOAD';
    default:
      return 'OTHER';
  }
}

export function getResourceTypeLabel(type: string): string {
  switch (normalizeResourceType(type)) {
    case 'DOCS':
      return 'Tài liệu chính thức';
    case 'VIDEO':
      return 'Video';
    case 'ARTICLE':
      return 'Bài viết';
    case 'COURSE':
      return 'Khóa học';
    case 'USER_UPLOAD':
      return 'Tài liệu đã tải lên';
    case 'OTHER':
    default:
      return 'Tài liệu';
  }
}

function firstNonEmptyString(...candidates: readonly unknown[]): string | null {
  for (const candidate of candidates) {
    if (typeof candidate === 'string') {
      const trimmed = candidate.trim();
      if (trimmed.length > 0) {
        return trimmed;
      }
    }
  }
  return null;
}

function formatHostname(parsed: URL): string {
  return parsed.hostname.replace(/^www\./i, '');
}

export function normalizeTaskResources(raw: unknown): NormalizedTaskResource[] {
  if (!Array.isArray(raw)) {
    return [];
  }

  const seenUrls = new Set<string>();
  const normalized: NormalizedTaskResource[] = [];

  for (const item of raw) {
    if (typeof item === 'string') {
      const parsedResult = parseSafeHttpUrl(item);
      if (parsedResult) {
        const dedupeKey = canonicalizeHttpUrl(parsedResult.trimmed);
        if (!dedupeKey || seenUrls.has(dedupeKey)) {
          continue;
        }
        seenUrls.add(dedupeKey);
        const hostname = formatHostname(parsedResult.parsed);
        normalized.push({
          title: hostname || parsedResult.trimmed,
          url: parsedResult.trimmed,
          type: 'DOCS',
          description: null,
          hostname,
          isInternalKnowledgeSource: false,
        });
        continue;
      }

      const internalRef = parseInternalKnowledgeSourceRef(item);
      if (!internalRef) {
        continue;
      }
      const dedupeKey = internalRef.toLowerCase();
      if (seenUrls.has(dedupeKey)) {
        continue;
      }
      seenUrls.add(dedupeKey);
      normalized.push({
        title: 'Tài liệu đã tải lên',
        url: internalRef,
        type: 'USER_UPLOAD',
        description: null,
        hostname: '',
        isInternalKnowledgeSource: true,
      });
      continue;
    }

    if (!item || typeof item !== 'object') {
      continue;
    }

    const record = item as Record<string, unknown>;
    const rawUrl = firstNonEmptyString(record['url'], record['href'], record['link']);
    const parsedResult = parseSafeHttpUrl(rawUrl);
    if (parsedResult) {
      const dedupeKey = canonicalizeHttpUrl(parsedResult.trimmed);
      if (!dedupeKey || seenUrls.has(dedupeKey)) {
        continue;
      }
      seenUrls.add(dedupeKey);

      const hostname = formatHostname(parsedResult.parsed);
      const title =
        firstNonEmptyString(record['title'], record['name'], record['label']) ??
        (hostname || parsedResult.trimmed);
      const rawType = firstNonEmptyString(record['type'], record['resource_type']);
      const description = firstNonEmptyString(record['description']);

      normalized.push({
        title,
        url: parsedResult.trimmed,
        type: normalizeResourceType(rawType),
        description,
        hostname,
        isInternalKnowledgeSource: false,
      });
      continue;
    }

    const internalRef = parseInternalKnowledgeSourceRef(rawUrl);
    if (!internalRef) {
      continue;
    }

    const dedupeKey = internalRef.toLowerCase();
    if (seenUrls.has(dedupeKey)) {
      continue;
    }
    seenUrls.add(dedupeKey);

    const title =
      firstNonEmptyString(record['title'], record['name'], record['label']) ??
      'Tài liệu đã tải lên';
    const rawType = firstNonEmptyString(record['type'], record['resource_type']);
    const description = firstNonEmptyString(record['description']);

    normalized.push({
      title,
      url: internalRef,
      type: rawType ? normalizeResourceType(rawType) : 'USER_UPLOAD',
      description,
      hostname: '',
      isInternalKnowledgeSource: true,
    });
  }

  return normalized;
}

export function toLearningResourcePayload(resource: NormalizedTaskResource): LearningResourcePayload {
  return {
    title: resource.title,
    url: resource.url,
    type: resource.type,
    description: resource.description,
  };
}
