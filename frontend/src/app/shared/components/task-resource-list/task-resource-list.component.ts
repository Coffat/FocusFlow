import {
  ChangeDetectionStrategy,
  Component,
  computed,
  input,
  output,
  signal,
} from '@angular/core';
import {
  BookOpen,
  ChevronDown,
  ChevronUp,
  ExternalLink,
  FileText,
  GraduationCap,
  LUCIDE_ICONS,
  Link2,
  LucideAngularModule,
  LucideIconProvider,
  Paperclip,
  Plus,
  Video,
  X,
} from 'lucide-angular';
import {
  EDITABLE_RESOURCE_TYPE_OPTIONS,
  EditableTaskResourceType,
  LearningResourcePayload,
  NormalizedTaskResource,
  TaskResourceType,
  canonicalizeHttpUrl,
  getResourceTypeLabel,
  isSafeHttpUrl,
  normalizeTaskResources,
  toLearningResourcePayload,
} from './task-resource.utils';

export type TaskResourceListMode = 'chips' | 'list' | 'editable';

interface ResourceTypeVisual {
  readonly icon: string;
  readonly label: string;
  readonly fg: string;
  readonly bg: string;
  readonly border: string;
}

@Component({
  selector: 'ff-task-resource-list',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [LucideAngularModule],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        BookOpen,
        ChevronDown,
        ChevronUp,
        ExternalLink,
        FileText,
        GraduationCap,
        Link2,
        Paperclip,
        Plus,
        Video,
        X,
      }),
    },
  ],
  styles: [':host { display: block; min-width: 0; }'],
  template: `
    @if (shouldRenderSection()) {
      <section
        class="min-w-0 space-y-2"
        [attr.aria-label]="heading() || 'Tài liệu học tập'"
        data-testid="ff-task-resource-list"
      >
        @if (heading() || mode() === 'editable') {
          <div class="flex flex-wrap items-center justify-between gap-2">
            @if (heading()) {
              <h4
                class="m-0 inline-flex items-center gap-1.5 font-sans text-xs font-semibold tracking-wide text-[var(--p-text-muted-color,var(--on-surface-variant))]"
                data-testid="resource-list-heading"
              >
                <lucide-icon name="book-open" [size]="13" [strokeWidth]="1.75" aria-hidden="true" />
                <span>{{ heading() }}</span>
                @if (hasResources()) {
                  <span class="tabular-nums opacity-80">({{ normalizedResources().length }})</span>
                }
              </h4>
            }

            @if (mode() === 'editable') {
              <button
                type="button"
                [disabled]="readonly()"
                [attr.aria-expanded]="showAddForm()"
                aria-label="Thêm tài liệu học tập"
                data-testid="toggle-add-resource-btn"
                (click)="toggleAddForm()"
                class="inline-flex min-h-8 cursor-pointer items-center gap-1 rounded-full border border-[var(--p-content-border-color,var(--outline-variant))] bg-[var(--p-content-background,var(--surface-container-lowest))] px-3 py-1 text-xs font-medium text-[var(--p-text-color,var(--on-surface))] transition-colors duration-150 hover:border-[var(--p-primary-color,var(--primary))] hover:text-[var(--p-primary-color,var(--primary))] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--p-primary-color,var(--ring))] disabled:cursor-not-allowed disabled:opacity-50"
              >
                <lucide-icon [name]="showAddForm() ? 'x' : 'plus'" [size]="13" [strokeWidth]="1.75" aria-hidden="true" />
                <span>{{ showAddForm() ? 'Đóng' : 'Thêm tài liệu' }}</span>
              </button>
            }
          </div>
        }

        @if (mode() === 'editable' && showAddForm() && !readonly()) {
          <form
            class="rounded-xl border border-[var(--p-content-border-color,var(--outline-variant))] bg-[var(--p-surface-ground,var(--surface-container-low))] p-3 space-y-2.5"
            aria-label="Biểu mẫu thêm tài liệu học tập"
            data-testid="add-resource-form"
            (submit)="onSubmitAdd($event)"
            novalidate
          >
            <div class="grid grid-cols-1 gap-2 sm:grid-cols-12">
              <div class="min-w-0 sm:col-span-5">
                <label
                  [for]="instanceId + '-title'"
                  class="mb-1 block text-[11px] font-medium text-[var(--p-text-muted-color,var(--on-surface-variant))]"
                >
                  Tên tài liệu
                </label>
                <input
                  [id]="instanceId + '-title'"
                  type="text"
                  [value]="draftTitle()"
                  (input)="onTitleInput($event)"
                  placeholder="VD: Tài liệu chính thức Python"
                  data-testid="resource-title-input"
                  class="w-full min-h-9 rounded-lg border border-[var(--p-content-border-color,var(--outline-variant))] bg-[var(--p-content-background,var(--surface-container-lowest))] px-2.5 py-1.5 text-xs text-[var(--p-text-color,var(--on-surface))] placeholder:text-[var(--p-text-muted-color,var(--on-surface-variant))]/70 focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-[var(--p-primary-color,var(--ring))]"
                />
              </div>

              <div class="min-w-0 sm:col-span-4">
                <label
                  [for]="instanceId + '-url'"
                  class="mb-1 block text-[11px] font-medium text-[var(--p-text-muted-color,var(--on-surface-variant))]"
                >
                  Đường dẫn (URL)
                </label>
                <input
                  [id]="instanceId + '-url'"
                  type="url"
                  [value]="draftUrl()"
                  (input)="onUrlInput($event)"
                  placeholder="https://docs.python.org"
                  data-testid="resource-url-input"
                  class="w-full min-h-9 rounded-lg border border-[var(--p-content-border-color,var(--outline-variant))] bg-[var(--p-content-background,var(--surface-container-lowest))] px-2.5 py-1.5 text-xs text-[var(--p-text-color,var(--on-surface))] placeholder:text-[var(--p-text-muted-color,var(--on-surface-variant))]/70 focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-[var(--p-primary-color,var(--ring))]"
                />
              </div>

              <div class="min-w-0 sm:col-span-3">
                <label
                  [for]="instanceId + '-type'"
                  class="mb-1 block text-[11px] font-medium text-[var(--p-text-muted-color,var(--on-surface-variant))]"
                >
                  Loại tài liệu
                </label>
                <select
                  [id]="instanceId + '-type'"
                  [value]="draftType()"
                  (change)="onTypeChange($event)"
                  data-testid="resource-type-select"
                  class="w-full min-h-9 rounded-lg border border-[var(--p-content-border-color,var(--outline-variant))] bg-[var(--p-content-background,var(--surface-container-lowest))] px-2 py-1.5 text-xs text-[var(--p-text-color,var(--on-surface))] focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-[var(--p-primary-color,var(--ring))]"
                >
                  @for (opt of typeOptions; track opt.value) {
                    <option [value]="opt.value">{{ opt.label }}</option>
                  }
                </select>
              </div>
            </div>

            @if (formError(); as err) {
              <p
                role="alert"
                data-testid="resource-form-error"
                class="m-0 text-xs font-medium text-[var(--p-red-500,var(--error))]"
              >
                {{ err }}
              </p>
            }

            <div class="flex flex-wrap items-center justify-end gap-2">
              <button
                type="button"
                data-testid="cancel-add-resource-btn"
                (click)="cancelAddForm()"
                class="inline-flex min-h-8 cursor-pointer items-center justify-center rounded-full border border-[var(--p-content-border-color,var(--outline-variant))] bg-[var(--p-content-background,var(--surface-container-lowest))] px-3 py-1 text-xs font-medium text-[var(--p-text-color,var(--on-surface))] transition-colors duration-150 hover:border-[var(--p-primary-color,var(--primary))] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--p-primary-color,var(--ring))]"
              >
                Hủy
              </button>
              <button
                type="submit"
                data-testid="submit-add-resource-btn"
                class="inline-flex min-h-8 cursor-pointer items-center justify-center gap-1 rounded-full bg-[var(--p-primary-color,var(--primary))] px-3.5 py-1 text-xs font-medium text-[var(--p-primary-contrast-color,var(--on-primary))] transition-opacity duration-150 hover:opacity-90 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--p-primary-color,var(--ring))]"
              >
                <lucide-icon name="plus" [size]="13" [strokeWidth]="2" aria-hidden="true" />
                <span>Lưu tài liệu</span>
              </button>
            </div>
          </form>
        }

        @if (!hasResources()) {
          @if (emptyText().trim().length > 0) {
            <p
              class="m-0 rounded-lg border border-dashed border-[var(--p-content-border-color,var(--outline-variant))] bg-[var(--p-surface-ground,var(--surface-container-low))] px-3 py-2 text-xs text-[var(--p-text-muted-color,var(--on-surface-variant))]"
              data-testid="resource-empty-state"
            >
              {{ emptyText() }}
            </p>
          }
        } @else {
          @switch (mode()) {
            @case ('chips') {
              <div
                class="flex flex-wrap items-center gap-1.5"
                role="list"
                data-testid="resource-chips-container"
              >
                @for (res of visibleResources(); track res.url) {
                  @let visual = getTypeVisual(res.type);
                  @if (res.isInternalKnowledgeSource) {
                    <span
                      role="listitem"
                      [attr.aria-label]="'Tài liệu đã tải lên: ' + res.title"
                      [title]="res.title + ' — Tài liệu đã tải lên'"
                      data-testid="resource-chip-internal"
                      class="inline-flex min-h-7 max-w-full items-center gap-1.5 rounded-full border border-[var(--p-content-border-color,var(--outline-variant))] bg-[var(--p-content-background,var(--surface-container-lowest))] px-2.5 py-1 text-xs text-[var(--p-text-color,var(--on-surface))]"
                    >
                      <span
                        class="inline-flex shrink-0 items-center gap-1 rounded-full px-1.5 py-0.5 text-[10px] font-semibold leading-none"
                        [style.color]="visual.fg"
                        [style.background-color]="visual.bg"
                      >
                        <lucide-icon name="file-text" [size]="11" [strokeWidth]="1.75" aria-hidden="true" />
                        <span>Tài liệu đã tải lên</span>
                      </span>
                      <span class="max-w-[11rem] truncate font-medium sm:max-w-[15rem]">{{ res.title }}</span>
                    </span>
                  } @else {
                    <a
                      role="listitem"
                      [href]="res.url"
                      target="_blank"
                      rel="noopener noreferrer"
                      [attr.aria-label]="'Mở tài liệu ' + res.title + ' (' + visual.label + ') trong tab mới'"
                      [title]="res.title + ' — ' + visual.label + ' (' + res.hostname + ')'"
                      data-testid="resource-chip-link"
                      class="inline-flex min-h-7 max-w-full items-center gap-1.5 rounded-full border border-[var(--p-content-border-color,var(--outline-variant))] bg-[var(--p-content-background,var(--surface-container-lowest))] px-2.5 py-1 text-xs text-[var(--p-text-color,var(--on-surface))] no-underline transition-colors duration-150 hover:border-[var(--p-primary-color,var(--primary))] hover:text-[var(--p-primary-color,var(--primary))] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--p-primary-color,var(--ring))]"
                    >
                      <span
                        class="inline-flex shrink-0 items-center gap-1 rounded-full px-1.5 py-0.5 text-[10px] font-semibold leading-none"
                        [style.color]="visual.fg"
                        [style.background-color]="visual.bg"
                      >
                        <lucide-icon [name]="visual.icon" [size]="11" [strokeWidth]="1.75" aria-hidden="true" />
                        <span>{{ visual.label }}</span>
                      </span>
                      <span class="max-w-[11rem] truncate font-medium sm:max-w-[15rem]">{{ res.title }}</span>
                      <lucide-icon
                        name="external-link"
                        [size]="11"
                        [strokeWidth]="1.75"
                        class="shrink-0 opacity-70"
                        aria-hidden="true"
                      />
                    </a>
                  }
                }

                @if (hiddenCount() > 0) {
                  <button
                    type="button"
                    data-testid="resource-expand-btn"
                    [attr.aria-expanded]="false"
                    [attr.aria-label]="'Hiển thị thêm ' + hiddenCount() + ' tài liệu khác'"
                    (click)="expanded.set(true)"
                    class="inline-flex min-h-7 cursor-pointer items-center gap-1 rounded-full border border-[var(--p-content-border-color,var(--outline-variant))] bg-[var(--p-surface-ground,var(--surface-container-low))] px-2.5 py-1 text-xs font-medium text-[var(--p-primary-color,var(--primary))] transition-colors duration-150 hover:border-[var(--p-primary-color,var(--primary))] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--p-primary-color,var(--ring))]"
                  >
                    <span>+{{ hiddenCount() }} khác</span>
                    <lucide-icon name="chevron-down" [size]="12" [strokeWidth]="1.75" aria-hidden="true" />
                  </button>
                }

                @if (canCollapse()) {
                  <button
                    type="button"
                    data-testid="resource-collapse-btn"
                    [attr.aria-expanded]="true"
                    aria-label="Thu gọn danh sách tài liệu"
                    (click)="expanded.set(false)"
                    class="inline-flex min-h-7 cursor-pointer items-center gap-1 rounded-full border border-[var(--p-content-border-color,var(--outline-variant))] bg-[var(--p-surface-ground,var(--surface-container-low))] px-2.5 py-1 text-xs font-medium text-[var(--p-text-muted-color,var(--on-surface-variant))] transition-colors duration-150 hover:border-[var(--p-primary-color,var(--primary))] hover:text-[var(--p-text-color,var(--on-surface))] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--p-primary-color,var(--ring))]"
                  >
                    <span>Thu gọn</span>
                    <lucide-icon name="chevron-up" [size]="12" [strokeWidth]="1.75" aria-hidden="true" />
                  </button>
                }
              </div>
            }

            @default {
              <ul
                class="m-0 list-none space-y-1.5 p-0"
                data-testid="resource-list-container"
              >
                @for (res of normalizedResources(); track res.url; let idx = $index) {
                  @let visual = getTypeVisual(res.type);
                  <li
                    class="flex min-w-0 items-start justify-between gap-2 rounded-xl border border-[var(--p-content-border-color,var(--outline-variant))] bg-[var(--p-content-background,var(--surface-container-lowest))] px-3 py-2 transition-colors duration-150 hover:border-[var(--p-primary-color,var(--primary))]"
                    [attr.data-testid]="'resource-list-item-' + idx"
                  >
                    @if (res.isInternalKnowledgeSource) {
                      <div
                        data-testid="resource-item-internal"
                        [attr.aria-label]="'Tài liệu đã tải lên: ' + res.title"
                        class="flex min-w-0 flex-1 flex-col gap-1"
                      >
                        <div class="flex flex-wrap items-center gap-1.5">
                          <span
                            class="inline-flex shrink-0 items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-semibold leading-none"
                            [style.color]="visual.fg"
                            [style.background-color]="visual.bg"
                            [style.border-color]="visual.border"
                            data-testid="resource-type-badge"
                          >
                            <lucide-icon name="file-text" [size]="11" [strokeWidth]="1.75" aria-hidden="true" />
                            <span>Tài liệu đã tải lên</span>
                          </span>
                        </div>

                        <div class="flex min-w-0 items-center gap-1.5 text-xs font-medium text-[var(--p-text-color,var(--on-surface))] sm:text-[13px]">
                          <lucide-icon
                            name="file-text"
                            [size]="12"
                            [strokeWidth]="1.75"
                            class="shrink-0 opacity-75"
                            aria-hidden="true"
                          />
                          <span class="min-w-0 break-words">{{ res.title }}</span>
                        </div>

                        @if (res.description) {
                          <p class="m-0 text-xs leading-relaxed text-[var(--p-text-muted-color,var(--on-surface-variant))] break-words">
                            {{ res.description }}
                          </p>
                        }
                      </div>
                    } @else {
                      <a
                        [href]="res.url"
                        target="_blank"
                        rel="noopener noreferrer"
                        [attr.aria-label]="'Mở tài liệu ' + res.title + ' (' + visual.label + ') trong tab mới'"
                        data-testid="resource-item-link"
                        class="group flex min-w-0 flex-1 flex-col gap-1 no-underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--p-primary-color,var(--ring))]"
                      >
                        <div class="flex flex-wrap items-center gap-1.5">
                          <span
                            class="inline-flex shrink-0 items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-semibold leading-none"
                            [style.color]="visual.fg"
                            [style.background-color]="visual.bg"
                            [style.border-color]="visual.border"
                            data-testid="resource-type-badge"
                          >
                            <lucide-icon [name]="visual.icon" [size]="11" [strokeWidth]="1.75" aria-hidden="true" />
                            <span>{{ visual.label }}</span>
                          </span>

                          @if (res.hostname) {
                            <span class="truncate text-[11px] text-[var(--p-text-muted-color,var(--on-surface-variant))]">
                              {{ res.hostname }}
                            </span>
                          }
                        </div>

                        <div class="flex min-w-0 items-center gap-1.5 text-xs font-medium text-[var(--p-text-color,var(--on-surface))] group-hover:text-[var(--p-primary-color,var(--primary))] sm:text-[13px]">
                          <span class="min-w-0 break-words">{{ res.title }}</span>
                          <lucide-icon
                            name="external-link"
                            [size]="12"
                            [strokeWidth]="1.75"
                            class="shrink-0 opacity-70"
                            aria-hidden="true"
                          />
                        </div>

                        @if (res.description) {
                          <p class="m-0 text-xs leading-relaxed text-[var(--p-text-muted-color,var(--on-surface-variant))] break-words">
                            {{ res.description }}
                          </p>
                        }
                      </a>
                    }

                    @if (mode() === 'editable') {
                      <button
                        type="button"
                        [disabled]="readonly()"
                        [attr.aria-label]="'Xóa tài liệu ' + res.title"
                        [attr.data-testid]="'remove-resource-btn-' + idx"
                        (click)="onRemoveResource(idx)"
                        class="inline-flex h-8 w-8 shrink-0 cursor-pointer items-center justify-center rounded-full text-[var(--p-text-muted-color,var(--on-surface-variant))] transition-colors duration-150 hover:bg-[var(--error-soft)] hover:text-[var(--p-red-500,var(--error))] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--p-primary-color,var(--ring))] disabled:cursor-not-allowed disabled:opacity-50"
                      >
                        <lucide-icon name="x" [size]="14" [strokeWidth]="1.75" aria-hidden="true" />
                      </button>
                    }
                  </li>
                }
              </ul>
            }
          }
        }
      </section>
    }
  `,
})
export class TaskResourceListComponent {
  private static nextInstanceId = 0;

  protected readonly instanceId = `ff-task-res-${++TaskResourceListComponent.nextInstanceId}`;
  protected readonly typeOptions = EDITABLE_RESOURCE_TYPE_OPTIONS;

  readonly resources = input<unknown>([]);
  readonly mode = input<TaskResourceListMode>('list');
  readonly maxVisible = input<number | null>(null);
  readonly emptyText = input<string>('');
  readonly heading = input<string>('');
  readonly readonly = input<boolean>(false);

  readonly resourcesChange = output<LearningResourcePayload[]>();
  readonly addResource = output<LearningResourcePayload>();
  readonly removeResource = output<number>();

  readonly expanded = signal<boolean>(false);
  readonly showAddForm = signal<boolean>(false);
  readonly draftTitle = signal<string>('');
  readonly draftUrl = signal<string>('');
  readonly draftType = signal<EditableTaskResourceType>('DOCS');
  readonly formError = signal<string | null>(null);

  readonly normalizedResources = computed<NormalizedTaskResource[]>(() =>
    normalizeTaskResources(this.resources()),
  );

  readonly hasResources = computed<boolean>(() => this.normalizedResources().length > 0);

  readonly shouldRenderSection = computed<boolean>(
    () =>
      this.hasResources() ||
      this.mode() === 'editable' ||
      this.emptyText().trim().length > 0,
  );

  readonly visibleResources = computed<NormalizedTaskResource[]>(() => {
    const all = this.normalizedResources();
    const limit = this.maxVisible();
    if (this.mode() === 'chips' && !this.expanded() && limit !== null && limit > 0) {
      return all.slice(0, limit);
    }
    return all;
  });

  readonly hiddenCount = computed<number>(() =>
    Math.max(0, this.normalizedResources().length - this.visibleResources().length),
  );

  readonly canCollapse = computed<boolean>(() => {
    const limit = this.maxVisible();
    return (
      this.mode() === 'chips' &&
      this.expanded() &&
      limit !== null &&
      limit > 0 &&
      this.normalizedResources().length > limit
    );
  });

  toggleAddForm(): void {
    if (this.readonly()) {
      return;
    }
    const next = !this.showAddForm();
    this.showAddForm.set(next);
    this.formError.set(null);
    if (!next) {
      this.resetDraft();
    }
  }

  cancelAddForm(): void {
    this.showAddForm.set(false);
    this.formError.set(null);
    this.resetDraft();
  }

  onTitleInput(event: Event): void {
    const target = event.target as HTMLInputElement | null;
    this.draftTitle.set(target?.value ?? '');
    if (this.formError()) {
      this.formError.set(null);
    }
  }

  onUrlInput(event: Event): void {
    const target = event.target as HTMLInputElement | null;
    this.draftUrl.set(target?.value ?? '');
    if (this.formError()) {
      this.formError.set(null);
    }
  }

  onTypeChange(event: Event): void {
    const target = event.target as HTMLSelectElement | null;
    const value = target?.value;
    if (value === 'DOCS' || value === 'ARTICLE' || value === 'VIDEO' || value === 'COURSE') {
      this.draftType.set(value);
    }
  }

  onSubmitAdd(event: Event): void {
    event.preventDefault();
    if (this.readonly()) {
      return;
    }

    const title = this.draftTitle().trim();
    const url = this.draftUrl().trim();

    if (!title) {
      this.formError.set('Vui lòng nhập tên tài liệu.');
      return;
    }

    if (!isSafeHttpUrl(url)) {
      this.formError.set('Vui lòng nhập URL http:// hoặc https:// hợp lệ.');
      return;
    }

    const candidateKey = canonicalizeHttpUrl(url);
    const alreadyExists = this.normalizedResources().some(
      (item) => !item.isInternalKnowledgeSource && canonicalizeHttpUrl(item.url) === candidateKey,
    );
    if (alreadyExists) {
      this.formError.set('Tài liệu với đường dẫn này đã tồn tại.');
      return;
    }

    const newItem: LearningResourcePayload = {
      title,
      url,
      type: this.draftType(),
      description: null,
    };

    const updatedList: LearningResourcePayload[] = [
      ...this.normalizedResources().map(toLearningResourcePayload),
      newItem,
    ];

    this.addResource.emit(newItem);
    this.resourcesChange.emit(updatedList);
    this.showAddForm.set(false);
    this.formError.set(null);
    this.resetDraft();
  }

  onRemoveResource(index: number): void {
    if (this.readonly()) {
      return;
    }
    const current = this.normalizedResources();
    if (index < 0 || index >= current.length) {
      return;
    }
    const updatedList: LearningResourcePayload[] = current
      .filter((_, idx) => idx !== index)
      .map(toLearningResourcePayload);

    this.removeResource.emit(index);
    this.resourcesChange.emit(updatedList);
  }

  getTypeVisual(type: TaskResourceType): ResourceTypeVisual {
    const label = getResourceTypeLabel(type);
    switch (type) {
      case 'DOCS':
        return {
          icon: 'book-open',
          label,
          fg: 'var(--p-primary-color, var(--primary))',
          bg: 'color-mix(in srgb, var(--p-primary-color, var(--primary)) 12%, transparent)',
          border: 'color-mix(in srgb, var(--p-primary-color, var(--primary)) 28%, transparent)',
        };
      case 'VIDEO':
        return {
          icon: 'video',
          label,
          fg: 'var(--p-purple-500, var(--intelligence))',
          bg: 'color-mix(in srgb, var(--p-purple-500, var(--intelligence)) 12%, transparent)',
          border: 'color-mix(in srgb, var(--p-purple-500, var(--intelligence)) 28%, transparent)',
        };
      case 'ARTICLE':
        return {
          icon: 'file-text',
          label,
          fg: 'var(--p-sky-600, var(--primary-container))',
          bg: 'color-mix(in srgb, var(--p-sky-600, var(--primary-container)) 12%, transparent)',
          border: 'color-mix(in srgb, var(--p-sky-600, var(--primary-container)) 28%, transparent)',
        };
      case 'COURSE':
        return {
          icon: 'graduation-cap',
          label,
          fg: 'var(--p-amber-600, var(--warning))',
          bg: 'color-mix(in srgb, var(--p-amber-600, var(--warning)) 12%, transparent)',
          border: 'color-mix(in srgb, var(--p-amber-600, var(--warning)) 28%, transparent)',
        };
      case 'USER_UPLOAD':
        return {
          icon: 'paperclip',
          label,
          fg: 'var(--p-text-color, var(--on-surface))',
          bg: 'var(--p-surface-ground, var(--surface-container-low))',
          border: 'var(--p-content-border-color, var(--outline-variant))',
        };
      case 'OTHER':
      default:
        return {
          icon: 'link-2',
          label,
          fg: 'var(--p-text-muted-color, var(--on-surface-variant))',
          bg: 'var(--p-surface-ground, var(--surface-container-low))',
          border: 'var(--p-content-border-color, var(--outline-variant))',
        };
    }
  }

  private resetDraft(): void {
    this.draftTitle.set('');
    this.draftUrl.set('');
    this.draftType.set('DOCS');
  }
}
