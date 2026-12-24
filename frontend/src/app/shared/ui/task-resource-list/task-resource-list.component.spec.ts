import { Component, signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import {
  TaskResourceListComponent,
  TaskResourceListMode,
} from './task-resource-list.component';
import {
  LearningResourcePayload,
  getResourceTypeLabel,
  isInternalKnowledgeSourceUrl,
  isSafeHttpUrl,
  normalizeTaskResources,
} from './task-resource.utils';

@Component({
  standalone: true,
  imports: [TaskResourceListComponent],
  template: `
    <ff-task-resource-list
      [resources]="resources()"
      [mode]="mode()"
      [maxVisible]="maxVisible()"
      [emptyText]="emptyText()"
      [heading]="heading()"
      [readonly]="readonly()"
      (resourcesChange)="onResourcesChange($event)"
      (addResource)="onAddResource($event)"
      (removeResource)="onRemoveResource($event)"
    />
  `,
})
class TestHostComponent {
  readonly resources = signal<unknown>([]);
  readonly mode = signal<TaskResourceListMode>('list');
  readonly maxVisible = signal<number | null>(null);
  readonly emptyText = signal<string>('');
  readonly heading = signal<string>('');
  readonly readonly = signal<boolean>(false);

  lastChangedList: LearningResourcePayload[] | null = null;
  lastAdded: LearningResourcePayload | null = null;
  lastRemovedIndex: number | null = null;

  onResourcesChange(list: LearningResourcePayload[]): void {
    this.lastChangedList = list;
  }

  onAddResource(item: LearningResourcePayload): void {
    this.lastAdded = item;
  }

  onRemoveResource(index: number): void {
    this.lastRemovedIndex = index;
  }
}

describe('task-resource.utils', () => {
  it('accepts only http and https URLs and rejects unsafe schemes', () => {
    expect(isSafeHttpUrl('https://docs.python.org/3/')).toBe(true);
    expect(isSafeHttpUrl('http://example.com/guide')).toBe(true);
    expect(isSafeHttpUrl('javascript:alert(1)')).toBe(false);
    expect(isSafeHttpUrl('JAVASCRIPT:alert(1)')).toBe(false);
    expect(isSafeHttpUrl('data:text/html,<script>alert(1)</script>')).toBe(false);
    expect(isSafeHttpUrl('vbscript:msgbox(1)')).toBe(false);
    expect(isSafeHttpUrl('file:///etc/passwd')).toBe(false);
    expect(isSafeHttpUrl('/relative/path')).toBe(false);
    expect(isSafeHttpUrl('#other')).toBe(false);
    expect(isSafeHttpUrl('#knowledge-source-123e4567-e89b-12d3-a456-426614174000')).toBe(false);
    expect(isSafeHttpUrl('')).toBe(false);
  });

  it('recognizes only canonical #knowledge-source-<uuid> internal references and rejects arbitrary anchors or unsafe schemes', () => {
    expect(
      isInternalKnowledgeSourceUrl('#knowledge-source-123e4567-e89b-12d3-a456-426614174000'),
    ).toBe(true);
    expect(isInternalKnowledgeSourceUrl('#knowledge-source-ABCDEF01')).toBe(true);
    expect(isInternalKnowledgeSourceUrl('#knowledge-source-')).toBe(false);
    expect(isInternalKnowledgeSourceUrl('#other')).toBe(false);
    expect(isInternalKnowledgeSourceUrl('#knowledge-source-abc?x=1')).toBe(false);
    expect(isInternalKnowledgeSourceUrl('javascript:alert(1)')).toBe(false);
    expect(isInternalKnowledgeSourceUrl('data:text/html,hi')).toBe(false);
    expect(isInternalKnowledgeSourceUrl('https://docs.python.org/3/')).toBe(false);
  });

  it('normalizes both type and resource_type fields, dedupes by URL, and filters unsafe URLs', () => {
    const raw: unknown[] = [
      {
        title: 'Python Official Docs',
        url: 'https://docs.python.org/3/',
        type: 'DOCS',
        description: 'Tài liệu ngôn ngữ Python 3',
      },
      {
        title: 'Duplicate Python Docs with trailing slash variance',
        url: 'https://DOCS.PYTHON.ORG/3',
        resource_type: 'ARTICLE',
      },
      {
        title: 'Asyncio Crash Course',
        url: 'https://youtube.com/watch?v=abc123',
        resource_type: 'video',
      },
      {
        title: 'Uploaded PDF Notes',
        url: 'https://storage.focusflow.local/notes.pdf',
        resource_type: 'USER_UPLOAD',
      },
      {
        title: 'Syllabus.pdf',
        url: '#knowledge-source-123e4567-e89b-12d3-a456-426614174000',
        type: 'USER_UPLOAD',
        description: 'Tài liệu nội bộ người học tải lên',
      },
      {
        title: 'Duplicate Syllabus uppercase UUID',
        url: '#knowledge-source-123E4567-E89B-12D3-A456-426614174000',
        type: 'USER_UPLOAD',
      },
      {
        title: 'Arbitrary Anchor',
        url: '#other-section',
        type: 'DOCS',
      },
      {
        title: 'XSS Link',
        url: 'javascript:alert(1)',
        type: 'ARTICLE',
      },
      {
        title: 'Data URI Link',
        url: 'data:text/html,<h1>Hi</h1>',
        type: 'DOCS',
      },
      {
        title: 'Missing URL',
        type: 'COURSE',
      },
      'https://realpython.com/python-typing/',
      'javascript:void(0)',
    ];

    const result = normalizeTaskResources(raw);
    expect(result).toHaveLength(5);
    expect(result[0]).toEqual({
      title: 'Python Official Docs',
      url: 'https://docs.python.org/3/',
      type: 'DOCS',
      description: 'Tài liệu ngôn ngữ Python 3',
      hostname: 'docs.python.org',
      isInternalKnowledgeSource: false,
    });
    expect(result[1]).toMatchObject({
      title: 'Asyncio Crash Course',
      url: 'https://youtube.com/watch?v=abc123',
      type: 'VIDEO',
      hostname: 'youtube.com',
      isInternalKnowledgeSource: false,
    });
    expect(result[2]).toMatchObject({
      title: 'Uploaded PDF Notes',
      type: 'USER_UPLOAD',
      isInternalKnowledgeSource: false,
    });
    expect(result[3]).toEqual({
      title: 'Syllabus.pdf',
      url: '#knowledge-source-123e4567-e89b-12d3-a456-426614174000',
      type: 'USER_UPLOAD',
      description: 'Tài liệu nội bộ người học tải lên',
      hostname: '',
      isInternalKnowledgeSource: true,
    });
    expect(result[4]).toMatchObject({
      title: 'realpython.com',
      url: 'https://realpython.com/python-typing/',
      type: 'DOCS',
      isInternalKnowledgeSource: false,
    });
  });

  it('returns Vietnamese labels for resource types', () => {
    expect(getResourceTypeLabel('DOCS')).toBe('Tài liệu chính thức');
    expect(getResourceTypeLabel('VIDEO')).toBe('Video');
    expect(getResourceTypeLabel('ARTICLE')).toBe('Bài viết');
    expect(getResourceTypeLabel('COURSE')).toBe('Khóa học');
    expect(getResourceTypeLabel('USER_UPLOAD')).toBe('Tài liệu đã tải lên');
    expect(getResourceTypeLabel('UNKNOWN')).toBe('Tài liệu');
  });
});

describe('TaskResourceListComponent', () => {
  let fixture: ComponentFixture<TestHostComponent>;
  let host: TestHostComponent;

  const sampleResources: LearningResourcePayload[] = [
    {
      title: 'Python Docs',
      url: 'https://docs.python.org/3/',
      type: 'DOCS',
      description: 'Hướng dẫn cú pháp và thư viện chuẩn',
    },
    {
      title: 'FastAPI Video Tutorial',
      url: 'https://youtube.com/watch?v=fastapi',
      type: 'VIDEO',
      description: null,
    },
    {
      title: 'Real Python Asyncio Guide',
      url: 'https://realpython.com/async-io-python/',
      type: 'ARTICLE',
      description: null,
    },
  ];

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [TestHostComponent],
    }).compileComponents();

    fixture = TestBed.createComponent(TestHostComponent);
    host = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('hides completely when resources are empty, emptyText is empty, and mode is not editable', () => {
    host.resources.set([]);
    host.mode.set('list');
    host.emptyText.set('');
    fixture.detectChanges();

    const section = fixture.nativeElement.querySelector('[data-testid="ff-task-resource-list"]');
    expect(section).toBeNull();
  });

  it('shows subtle empty state when emptyText is provided and resources are empty', () => {
    host.resources.set([]);
    host.mode.set('list');
    host.emptyText.set('Chưa có tài liệu học tập nào.');
    fixture.detectChanges();

    const empty = fixture.nativeElement.querySelector('[data-testid="resource-empty-state"]') as HTMLElement | null;
    expect(empty).not.toBeNull();
    expect(empty?.textContent).toContain('Chưa có tài liệu học tập nào.');
  });

  it('renders list mode links with target="_blank", rel="noopener noreferrer", type badges, and aria-labels', () => {
    host.resources.set([
      ...sampleResources,
      { title: 'Unsafe', url: 'javascript:alert(1)', type: 'DOCS' },
    ]);
    host.mode.set('list');
    host.heading.set('Tài liệu học tập');
    fixture.detectChanges();

    const heading = fixture.nativeElement.querySelector('[data-testid="resource-list-heading"]') as HTMLElement | null;
    expect(heading?.textContent).toContain('Tài liệu học tập');
    expect(heading?.textContent).toContain('(3)');

    const links = Array.from(
      fixture.nativeElement.querySelectorAll('[data-testid="resource-item-link"]'),
    ) as HTMLAnchorElement[];
    expect(links).toHaveLength(3);

    expect(links[0].getAttribute('href')).toBe('https://docs.python.org/3/');
    expect(links[0].getAttribute('target')).toBe('_blank');
    expect(links[0].getAttribute('rel')).toBe('noopener noreferrer');
    expect(links[0].getAttribute('aria-label')).toContain('Python Docs');
    expect(links[0].getAttribute('aria-label')).toContain('Tài liệu chính thức');

    const badges = Array.from(
      fixture.nativeElement.querySelectorAll('[data-testid="resource-type-badge"]'),
    ) as HTMLElement[];
    expect(badges.map((b) => b.textContent?.trim())).toEqual([
      'Tài liệu chính thức',
      'Video',
      'Bài viết',
    ]);
  });

  it('renders chips mode with maxVisible overflow toggle (+N khác) and collapse button', () => {
    host.resources.set(sampleResources);
    host.mode.set('chips');
    host.maxVisible.set(1);
    fixture.detectChanges();

    let chipLinks = fixture.nativeElement.querySelectorAll('[data-testid="resource-chip-link"]');
    expect(chipLinks.length).toBe(1);
    expect((chipLinks[0] as HTMLAnchorElement).getAttribute('rel')).toBe('noopener noreferrer');

    const expandBtn = fixture.nativeElement.querySelector('[data-testid="resource-expand-btn"]') as HTMLButtonElement | null;
    expect(expandBtn).not.toBeNull();
    expect(expandBtn?.textContent).toContain('+2 khác');
    expect(expandBtn?.getAttribute('aria-label')).toContain('2');

    expandBtn?.click();
    fixture.detectChanges();

    chipLinks = fixture.nativeElement.querySelectorAll('[data-testid="resource-chip-link"]');
    expect(chipLinks.length).toBe(3);

    const collapseBtn = fixture.nativeElement.querySelector('[data-testid="resource-collapse-btn"]') as HTMLButtonElement | null;
    expect(collapseBtn).not.toBeNull();
    collapseBtn?.click();
    fixture.detectChanges();

    chipLinks = fixture.nativeElement.querySelectorAll('[data-testid="resource-chip-link"]');
    expect(chipLinks.length).toBe(1);
  });

  it('allows adding a valid URL resource in editable mode and emits addResource + resourcesChange', () => {
    host.resources.set([sampleResources[0]]);
    host.mode.set('editable');
    host.heading.set('Tài liệu học tập');
    fixture.detectChanges();

    const toggleBtn = fixture.nativeElement.querySelector('[data-testid="toggle-add-resource-btn"]') as HTMLButtonElement;
    toggleBtn.click();
    fixture.detectChanges();

    const titleInput = fixture.nativeElement.querySelector('[data-testid="resource-title-input"]') as HTMLInputElement;
    const urlInput = fixture.nativeElement.querySelector('[data-testid="resource-url-input"]') as HTMLInputElement;
    const typeSelect = fixture.nativeElement.querySelector('[data-testid="resource-type-select"]') as HTMLSelectElement;
    const form = fixture.nativeElement.querySelector('[data-testid="add-resource-form"]') as HTMLFormElement;

    titleInput.value = 'Pytest Official Course';
    titleInput.dispatchEvent(new Event('input'));

    urlInput.value = 'https://docs.pytest.org/en/stable/';
    urlInput.dispatchEvent(new Event('input'));

    typeSelect.value = 'COURSE';
    typeSelect.dispatchEvent(new Event('change'));
    fixture.detectChanges();

    form.dispatchEvent(new Event('submit'));
    fixture.detectChanges();

    expect(host.lastAdded).toEqual({
      title: 'Pytest Official Course',
      url: 'https://docs.pytest.org/en/stable/',
      type: 'COURSE',
      description: null,
    });
    expect(host.lastChangedList).toHaveLength(2);
    expect(host.lastChangedList?.[1]).toEqual(host.lastAdded);
    expect(fixture.nativeElement.querySelector('[data-testid="add-resource-form"]')).toBeNull();
  });

  it('rejects invalid or unsafe URLs in editable mode without emitting', () => {
    host.resources.set([]);
    host.mode.set('editable');
    fixture.detectChanges();

    const toggleBtn = fixture.nativeElement.querySelector('[data-testid="toggle-add-resource-btn"]') as HTMLButtonElement;
    toggleBtn.click();
    fixture.detectChanges();

    const titleInput = fixture.nativeElement.querySelector('[data-testid="resource-title-input"]') as HTMLInputElement;
    const urlInput = fixture.nativeElement.querySelector('[data-testid="resource-url-input"]') as HTMLInputElement;
    const form = fixture.nativeElement.querySelector('[data-testid="add-resource-form"]') as HTMLFormElement;

    titleInput.value = 'Bad Resource';
    titleInput.dispatchEvent(new Event('input'));
    urlInput.value = 'javascript:alert(1)';
    urlInput.dispatchEvent(new Event('input'));
    form.dispatchEvent(new Event('submit'));
    fixture.detectChanges();

    const errorEl = fixture.nativeElement.querySelector('[data-testid="resource-form-error"]') as HTMLElement | null;
    expect(errorEl).not.toBeNull();
    expect(errorEl?.getAttribute('role')).toBe('alert');
    expect(host.lastAdded).toBeNull();
    expect(host.lastChangedList).toBeNull();
  });

  it('removes a resource item in editable mode with accessible aria-label and emits removeResource + resourcesChange', () => {
    host.resources.set(sampleResources);
    host.mode.set('editable');
    fixture.detectChanges();

    const removeBtn = fixture.nativeElement.querySelector('[data-testid="remove-resource-btn-1"]') as HTMLButtonElement | null;
    expect(removeBtn).not.toBeNull();
    expect(removeBtn?.getAttribute('aria-label')).toBe('Xóa tài liệu FastAPI Video Tutorial');

    removeBtn?.click();
    fixture.detectChanges();

    expect(host.lastRemovedIndex).toBe(1);
    expect(host.lastChangedList).toHaveLength(2);
    expect(host.lastChangedList?.map((r) => r.title)).toEqual([
      'Python Docs',
      'Real Python Asyncio Guide',
    ]);
  });

  it('renders #knowledge-source-<uuid> as a non-hyperlink document badge in list and chips modes while rejecting javascript: and #other', () => {
    const ragResources: LearningResourcePayload[] = [
      {
        title: 'Lecture-01.pdf',
        url: '#knowledge-source-123e4567-e89b-12d3-a456-426614174000',
        type: 'USER_UPLOAD',
        description: 'Ghi chú bài giảng tuần 1',
      },
      {
        title: 'External Python Docs',
        url: 'https://docs.python.org/3/',
        type: 'DOCS',
        description: null,
      },
      {
        title: 'Bad Anchor',
        url: '#other',
        type: 'DOCS',
        description: null,
      },
      {
        title: 'XSS Attack',
        url: 'javascript:alert(1)',
        type: 'ARTICLE',
        description: null,
      },
    ];

    host.resources.set(ragResources);
    host.mode.set('list');
    fixture.detectChanges();

    const internalItems = fixture.nativeElement.querySelectorAll('[data-testid="resource-item-internal"]');
    const externalLinks = fixture.nativeElement.querySelectorAll('[data-testid="resource-item-link"]');
    expect(internalItems.length).toBe(1);
    expect(externalLinks.length).toBe(1);

    const internalEl = internalItems[0] as HTMLElement;
    expect(internalEl.tagName).toBe('DIV');
    expect(internalEl.querySelector('a')).toBeNull();
    expect(internalEl.textContent).toContain('Lecture-01.pdf');
    expect(internalEl.textContent).toContain('Tài liệu đã tải lên');
    expect(internalEl.textContent).toContain('Ghi chú bài giảng tuần 1');

    const externalEl = externalLinks[0] as HTMLAnchorElement;
    expect(externalEl.getAttribute('href')).toBe('https://docs.python.org/3/');
    expect(externalEl.getAttribute('target')).toBe('_blank');

    // Switch to chips mode -> still non-hyperlink for internal knowledge source
    host.mode.set('chips');
    fixture.detectChanges();

    const internalChips = fixture.nativeElement.querySelectorAll('[data-testid="resource-chip-internal"]');
    const externalChips = fixture.nativeElement.querySelectorAll('[data-testid="resource-chip-link"]');
    expect(internalChips.length).toBe(1);
    expect(externalChips.length).toBe(1);
    expect((internalChips[0] as HTMLElement).tagName).toBe('SPAN');
    expect((internalChips[0] as HTMLElement).querySelector('a')).toBeNull();
    expect((internalChips[0] as HTMLElement).textContent).toContain('Lecture-01.pdf');
    expect((internalChips[0] as HTMLElement).textContent).toContain('Tài liệu đã tải lên');
  });

  it('emits the exact remaining normalized list via resourcesChange when removing an item after earlier invalid/duplicate items were filtered', () => {
    host.resources.set([
      { title: 'Invalid JS', url: 'javascript:alert(1)', type: 'DOCS' },
      { title: 'Invalid Anchor', url: '#other', type: 'DOCS' },
      { title: 'Python Docs', url: 'https://docs.python.org/3/', type: 'DOCS', description: null },
      { title: 'Python Docs Dup', url: 'https://DOCS.PYTHON.ORG/3', type: 'DOCS', description: null },
      {
        title: 'Notes.md',
        url: '#knowledge-source-abcdef12-3456-7890-abcd-ef1234567890',
        type: 'USER_UPLOAD',
        description: null,
      },
      { title: 'FastAPI Docs', url: 'https://fastapi.tiangolo.com/', type: 'DOCS', description: null },
    ]);
    host.mode.set('editable');
    fixture.detectChanges();

    // Normalized order: 0 = Python Docs, 1 = Notes.md, 2 = FastAPI Docs
    const removeBtn = fixture.nativeElement.querySelector('[data-testid="remove-resource-btn-2"]') as HTMLButtonElement | null;
    expect(removeBtn?.getAttribute('aria-label')).toBe('Xóa tài liệu FastAPI Docs');
    removeBtn?.click();
    fixture.detectChanges();

    expect(host.lastChangedList).toEqual([
      { title: 'Python Docs', url: 'https://docs.python.org/3/', type: 'DOCS', description: null },
      {
        title: 'Notes.md',
        url: '#knowledge-source-abcdef12-3456-7890-abcd-ef1234567890',
        type: 'USER_UPLOAD',
        description: null,
      },
    ]);
  });
});
