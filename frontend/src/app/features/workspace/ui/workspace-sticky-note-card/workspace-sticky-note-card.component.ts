import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  ElementRef,
  computed,
  inject,
  input,
  output,
  signal,
  viewChild,
} from '@angular/core';
import {
  ArrowRight,
  ExternalLink,
  Globe,
  GripHorizontal,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  Play,
  Trash2,
} from 'lucide-angular';
import {
  extractNoteMediaPreviews,
  NoteMediaPreview,
} from '../../data/note-media.util';
import { StickyNoteColor, StickyNoteItem } from '../../models/workspace.model';

export interface NoteColorOption {
  id: StickyNoteColor;
  label: string;
  dotClass: string;
  paper: string;
  paperDark: string;
  foldLight: string;
  fold: string;
  tilt: string;
  tapeTilt: string;
}

export const NOTE_COLOR_OPTIONS: readonly NoteColorOption[] = [
  {
    id: 'cream',
    label: 'Màu vàng',
    dotClass: 'bg-[#fff0a6] border-[#e6cf5c]',
    paper: '#fff0a6',
    paperDark: '#fbdd7a',
    foldLight: '#fff8cf',
    fold: '#efd069',
    tilt: '-1.5deg',
    tapeTilt: '-4deg',
  },
  {
    id: 'pink',
    label: 'Màu hồng',
    dotClass: 'bg-[#ffd3de] border-[#e59eb1]',
    paper: '#ffd3de',
    paperDark: '#f8b4c7',
    foldLight: '#ffe7ee',
    fold: '#eb9eb4',
    tilt: '2deg',
    tapeTilt: '3deg',
  },
  {
    id: 'sage',
    label: 'Màu bạc hà',
    dotClass: 'bg-[#cdf2de] border-[#8fd6a8]',
    paper: '#cdf2de',
    paperDark: '#a6e0c0',
    foldLight: '#e3f9ed',
    fold: '#91d1ae',
    tilt: '-1deg',
    tapeTilt: '5deg',
  },
  {
    id: 'blue',
    label: 'Màu xanh dương',
    dotClass: 'bg-[#cfe6ff] border-[#8ebae8]',
    paper: '#cfe6ff',
    paperDark: '#a9cff3',
    foldLight: '#e6f2ff',
    fold: '#95bfe8',
    tilt: '1.5deg',
    tapeTilt: '-3deg',
  },
  {
    id: 'amber',
    label: 'Màu đào',
    dotClass: 'bg-[#ffdfbf] border-[#e8ac74]',
    paper: '#ffdfbf',
    paperDark: '#f9c391',
    foldLight: '#ffeedc',
    fold: '#ebb079',
    tilt: '-2deg',
    tapeTilt: '2deg',
  },
  {
    id: 'lavender',
    label: 'Màu tím oải hương',
    dotClass: 'bg-[#e8dcff] border-[#bfa2f0]',
    paper: '#e8dcff',
    paperDark: '#cfbcf3',
    foldLight: '#f3ecff',
    fold: '#bea8e6',
    tilt: '1.8deg',
    tapeTilt: '-5deg',
  },
];

const NOTE_WIDTH_PX = 220;
const NOTE_MIN_HEIGHT_PX = 210;
const CONTAINER_MARGIN_PX = 12;
const KEYBOARD_NUDGE_PX = 16;
const DRAG_THRESHOLD_PX = 4;

@Component({
  selector: 'ff-workspace-sticky-note-card',
  standalone: true,
  imports: [LucideAngularModule],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        ArrowRight,
        ExternalLink,
        Globe,
        GripHorizontal,
        Play,
        Trash2,
      }),
    },
  ],
  styleUrl: './workspace-sticky-note-card.component.scss',
  templateUrl: './workspace-sticky-note-card.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class WorkspaceStickyNoteCardComponent {
  private readonly destroyRef = inject(DestroyRef);
  private readonly cardEl = viewChild<ElementRef<HTMLElement>>('cardEl');

  protected readonly colorOptions = NOTE_COLOR_OPTIONS;

  readonly note = input.required<StickyNoteItem>();
  readonly index = input<number>(0);
  readonly isEditing = input<boolean>(false);
  readonly hasActiveSession = input<boolean>(false);
  readonly draggableMode = input<boolean>(false);
  readonly containerWidth = input<number>(1280);
  readonly containerHeight = input<number>(760);

  readonly unpin = output<string>();
  readonly updateNote = output<{ id: string; title?: string; content?: string }>();
  readonly changeColor = output<{ id: string; color: StickyNoteColor }>();
  readonly deleteNote = output<string>();
  readonly copyToTakeaway = output<StickyNoteItem>();
  readonly startEdit = output<string>();
  readonly stopEdit = output<void>();
  readonly bringToFront = output<string>();
  readonly moveNote = output<{ id: string; posX: number; posY: number }>();

  protected readonly isDragging = signal<boolean>(false);
  private readonly liveDragPos = signal<{ x: number; y: number } | null>(null);
  private readonly failedMediaUrls = signal<ReadonlySet<string>>(new Set());

  private suppressNextClick = false;
  private activeCleanup: (() => void) | null = null;

  constructor() {
    this.destroyRef.onDestroy(() => {
      this.activeCleanup?.();
      this.activeCleanup = null;
    });
  }

  protected readonly palette = computed<NoteColorOption>(() => {
    const color = this.note().color;
    return NOTE_COLOR_OPTIONS.find((opt) => opt.id === color) ?? NOTE_COLOR_OPTIONS[0];
  });

  protected readonly previews = computed<NoteMediaPreview[]>(() =>
    extractNoteMediaPreviews(this.note().content)
  );

  protected readonly resolvedPosition = computed<{ x: number; y: number }>(() => {
    const live = this.liveDragPos();
    if (live) {
      return live;
    }

    const current = this.note();
    const { width, height } = this.getBoundsSize();
    if (
      typeof current.posX === 'number' &&
      Number.isFinite(current.posX) &&
      typeof current.posY === 'number' &&
      Number.isFinite(current.posY)
    ) {
      return this.clampPosition(current.posX, current.posY, width, height);
    }

    const idx = this.index();
    const defaultX = width - 246 - (idx % 2) * 22;
    const defaultY = 68 + idx * 140;
    return this.clampPosition(defaultX, defaultY, width, height);
  });

  protected isMediaFailed(url: string): boolean {
    return this.failedMediaUrls().has(url);
  }

  protected markMediaFailed(url: string): void {
    this.failedMediaUrls.update((prev) => {
      if (prev.has(url)) {
        return prev;
      }
      const next = new Set(prev);
      next.add(url);
      return next;
    });
  }

  protected onTitleInput(event: Event): void {
    const title = (event.target as HTMLInputElement).value;
    this.updateNote.emit({ id: this.note().id, title });
  }

  protected onContentInput(event: Event): void {
    const content = (event.target as HTMLTextAreaElement).value;
    this.updateNote.emit({ id: this.note().id, content });
  }

  protected onContentClick(): void {
    if (this.suppressNextClick) {
      this.suppressNextClick = false;
      return;
    }
    this.startEdit.emit(this.note().id);
  }

  protected onPointerDown(event: PointerEvent): void {
    if (!this.draggableMode()) {
      return;
    }
    if (event.pointerType === 'mouse' && event.button !== 0) {
      return;
    }

    const target = event.target as HTMLElement | null;
    if (target?.closest('input, textarea, button, a, video')) {
      return;
    }

    const noteId = this.note().id;
    this.bringToFront.emit(noteId);

    const startClientX = event.clientX;
    const startClientY = event.clientY;
    const startPos = this.resolvedPosition();
    let hasMoved = false;
    let latestPos = startPos;

    this.activeCleanup?.();

    const onPointerMove = (moveEvent: PointerEvent): void => {
      const dx = moveEvent.clientX - startClientX;
      const dy = moveEvent.clientY - startClientY;
      if (!hasMoved && Math.hypot(dx, dy) < DRAG_THRESHOLD_PX) {
        return;
      }
      if (!hasMoved) {
        hasMoved = true;
        this.isDragging.set(true);
      }

      const { width, height } = this.getBoundsSize();
      latestPos = this.clampPosition(
        startPos.x + dx,
        startPos.y + dy,
        width,
        height
      );
      this.liveDragPos.set(latestPos);
    };

    const onPointerUp = (): void => {
      cleanup();
      this.isDragging.set(false);
      this.liveDragPos.set(null);
      if (hasMoved) {
        this.suppressNextClick = true;
        queueMicrotask(() => {
          this.suppressNextClick = false;
        });
        this.moveNote.emit({
          id: noteId,
          posX: latestPos.x,
          posY: latestPos.y,
        });
      }
    };

    const cleanup = (): void => {
      if (typeof window !== 'undefined') {
        window.removeEventListener('pointermove', onPointerMove);
        window.removeEventListener('pointerup', onPointerUp);
        window.removeEventListener('pointercancel', onPointerUp);
      }
      this.activeCleanup = null;
    };

    if (typeof window !== 'undefined') {
      window.addEventListener('pointermove', onPointerMove);
      window.addEventListener('pointerup', onPointerUp);
      window.addEventListener('pointercancel', onPointerUp);
      this.activeCleanup = cleanup;
    }
  }

  protected onDragHandleKeyDown(event: KeyboardEvent): void {
    if (!this.draggableMode()) {
      return;
    }

    let dx = 0;
    let dy = 0;
    switch (event.key) {
      case 'ArrowLeft':
        dx = -KEYBOARD_NUDGE_PX;
        break;
      case 'ArrowRight':
        dx = KEYBOARD_NUDGE_PX;
        break;
      case 'ArrowUp':
        dy = -KEYBOARD_NUDGE_PX;
        break;
      case 'ArrowDown':
        dy = KEYBOARD_NUDGE_PX;
        break;
      default:
        return;
    }

    event.preventDefault();
    const noteId = this.note().id;
    this.bringToFront.emit(noteId);
    const current = this.resolvedPosition();
    const { width, height } = this.getBoundsSize();
    const next = this.clampPosition(
      current.x + dx,
      current.y + dy,
      width,
      height
    );
    this.moveNote.emit({
      id: noteId,
      posX: next.x,
      posY: next.y,
    });
  }

  private getBoundsSize(): { width: number; height: number } {
    const parent = this.cardEl()?.nativeElement.offsetParent as HTMLElement | null;
    const measuredW = parent?.clientWidth ?? 0;
    const measuredH = parent?.clientHeight ?? 0;
    return {
      width: measuredW > 0 ? measuredW : this.containerWidth(),
      height: measuredH > 0 ? measuredH : this.containerHeight(),
    };
  }

  private clampPosition(
    x: number,
    y: number,
    containerWidth: number,
    containerHeight: number
  ): { x: number; y: number } {
    const maxX = Math.max(CONTAINER_MARGIN_PX, containerWidth - (NOTE_WIDTH_PX + CONTAINER_MARGIN_PX));
    const maxY = Math.max(CONTAINER_MARGIN_PX, containerHeight - (NOTE_MIN_HEIGHT_PX + 14));
    return {
      x: Math.round(Math.max(CONTAINER_MARGIN_PX, Math.min(x, maxX))),
      y: Math.round(Math.max(CONTAINER_MARGIN_PX, Math.min(y, maxY))),
    };
  }
}
