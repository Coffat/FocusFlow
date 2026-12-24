import {
  ChangeDetectionStrategy,
  Component,
  computed,
  input,
  output,
  signal,
} from '@angular/core';
import {
  AlertTriangle,
  ChevronDown,
  ChevronUp,
  Layers,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  Pin,
  PinOff,
  RotateCcw,
  Trash2,
  X,
} from 'lucide-angular';
import { StickyNoteColor, StickyNoteItem } from '../../models/workspace.model';
import {
  NOTE_COLOR_OPTIONS,
  WorkspaceStickyNoteCardComponent,
} from '../workspace-sticky-note-card/workspace-sticky-note-card.component';

@Component({
  selector: 'ff-workspace-sticky-notes-panel',
  standalone: true,
  imports: [LucideAngularModule, WorkspaceStickyNoteCardComponent],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        AlertTriangle,
        ChevronDown,
        ChevronUp,
        Layers,
        Pin,
        PinOff,
        RotateCcw,
        Trash2,
        X,
      }),
    },
  ],
  templateUrl: './workspace-sticky-notes-panel.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class WorkspaceStickyNotesPanelComponent {
  protected readonly colorOptions = NOTE_COLOR_OPTIONS;

  readonly composerOpen = input.required<boolean>();
  readonly visiblePinnedNotes = input.required<StickyNoteItem[]>();
  readonly collectionNotes = input.required<StickyNoteItem[]>();
  readonly hasActiveSession = input<boolean>(false);
  readonly heartbeatStatus = input<'idle' | 'syncing' | 'synced' | 'offline' | 'error'>('idle');
  readonly serializedLength = input<number>(0);
  readonly isOverLimit = input<boolean>(false);
  readonly undoNotice = input<{ message: string } | null>(null);

  readonly closeComposer = output<void>();
  readonly pinNewNote = output<{ title: string; content: string; color: StickyNoteColor }>();
  readonly updateNote = output<{ id: string; title?: string; content?: string }>();
  readonly unpinNote = output<string>();
  readonly pinNote = output<string>();
  readonly changeColor = output<{ id: string; color: StickyNoteColor }>();
  readonly deleteNote = output<string>();
  readonly copyToTakeaway = output<StickyNoteItem>();
  readonly undoAction = output<void>();

  readonly composerTitle = signal<string>('');
  readonly composerContent = signal<string>('');
  readonly composerColor = signal<StickyNoteColor>('cream');
  readonly editingNoteId = signal<string | null>(null);
  readonly collectionDrawerOpen = signal<boolean>(false);

  protected readonly canSubmitComposer = computed(
    () => this.composerContent().trim().length > 0
  );

  protected readonly displayedPinnedNotes = computed(() =>
    this.visiblePinnedNotes().slice(0, 4)
  );

  protected readonly hasCollectionOverflow = computed(() => {
    const collection = this.collectionNotes();
    const pinnedCount = this.displayedPinnedNotes().length;
    return collection.length > pinnedCount || collection.some((n) => !n.pinned);
  });

  protected readonly formattedLength = computed(() =>
    this.serializedLength().toLocaleString('vi-VN')
  );

  protected readonly syncStatusLabel = computed(() => {
    switch (this.heartbeatStatus()) {
      case 'syncing':
        return 'Đang đồng bộ...';
      case 'synced':
        return 'Đã đồng bộ phiên học';
      case 'offline':
        return 'Lưu cục bộ (ngoại tuyến)';
      case 'error':
        return 'Lỗi đồng bộ, đã lưu cục bộ';
      case 'idle':
        return this.hasActiveSession() ? 'Sẵn sàng đồng bộ' : 'Lưu tự động cục bộ';
    }
  });

  protected onComposerTitleInput(event: Event): void {
    const target = event.target as HTMLInputElement | null;
    this.composerTitle.set(target?.value ?? '');
  }

  protected onComposerInput(event: Event): void {
    const target = event.target as HTMLTextAreaElement | null;
    this.composerContent.set(target?.value ?? '');
  }

  protected onComposerEnter(event: Event): void {
    const keyEvent = event as KeyboardEvent;
    if (keyEvent.isComposing || keyEvent.keyCode === 229 || keyEvent.shiftKey) {
      return;
    }
    keyEvent.preventDefault();
    this.submitComposer();
  }

  protected submitComposer(): void {
    const content = this.composerContent().trim();
    if (!content) {
      return;
    }
    const title = this.composerTitle().trim();
    this.pinNewNote.emit({ title, content, color: this.composerColor() });
    this.composerTitle.set('');
    this.composerContent.set('');
  }

  protected startEditing(noteId: string): void {
    this.editingNoteId.set(noteId);
  }

  protected stopEditing(): void {
    this.editingNoteId.set(null);
  }

  protected toggleCollectionDrawer(): void {
    this.collectionDrawerOpen.update((v) => !v);
  }

  protected onTitleInput(id: string, event: Event): void {
    const title = (event.target as HTMLInputElement).value;
    this.updateNote.emit({ id, title });
  }

  protected onContentInput(id: string, event: Event): void {
    const content = (event.target as HTMLTextAreaElement).value;
    this.updateNote.emit({ id, content });
  }
}
