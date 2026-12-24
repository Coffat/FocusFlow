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
  styleUrl: './task-resource-list.component.scss',
  templateUrl: './task-resource-list.component.html',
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
