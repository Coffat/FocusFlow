import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  input,
  output,
  signal,
} from '@angular/core';
import { SafeResourceUrl } from '@angular/platform-browser';
import {
  ArrowLeft,
  Check,
  Clock,
  CloudRain,
  Coffee,
  Flame,
  Lock,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  Maximize2,
  Minimize2,
  Music,
  Palette,
  Plus,
  Radio,
  Shield,
  Sparkles,
  Trash2,
  Volume2,
  VolumeX,
  Waves,
  X,
} from 'lucide-angular';
import { WORKSPACE_SCENES } from '../../data/workspace-studio.store';
import {
  ClockSize,
  ClockStyleId,
  FocusShieldConfig,
  SoundChannelId,
  SoundChannelState,
  WorkspaceSceneId,
  WorkspaceToolPopover,
} from '../../models/workspace.model';

interface ClockStyleOption {
  id: ClockStyleId;
  label: string;
  description: string;
}

const CLOCK_STYLE_OPTIONS: readonly ClockStyleOption[] = [
  {
    id: 'editorial',
    label: 'Editorial Display',
    description: 'Số lớn thanh lịch',
  },
  {
    id: 'ring',
    label: 'Architectural Ring',
    description: 'Vòng tiến độ tối giản',
  },
  {
    id: 'flip',
    label: 'Flip Clock',
    description: 'Thẻ lật cơ học',
  },
  {
    id: 'minimal',
    label: 'Minimal Digital',
    description: 'Số hiện đại, gọn gàng',
  },
];

@Component({
  selector: 'ff-workspace-tool-panel',
  standalone: true,
  imports: [LucideAngularModule],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        ArrowLeft,
        Check,
        Clock,
        CloudRain,
        Coffee,
        Flame,
        Lock,
        Maximize2,
        Minimize2,
        Music,
        Palette,
        Plus,
        Radio,
        Shield,
        Sparkles,
        Trash2,
        Volume2,
        VolumeX,
        Waves,
        X,
      }),
    },
  ],
  templateUrl: './workspace-tool-panel.component.html',
  host: {
    '(document:keydown.escape)': 'onEscapeKey()',
  },
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class WorkspaceToolPanelComponent {
  protected readonly Math = Math;
  protected readonly sceneOptions = WORKSPACE_SCENES;
  protected readonly clockStyleOptions = CLOCK_STYLE_OPTIONS;

  // Inputs
  readonly activeTool = input.required<WorkspaceToolPopover>();
  readonly scene = input.required<WorkspaceSceneId>();
  readonly clockStyle = input.required<ClockStyleId>();
  readonly clockSize = input.required<ClockSize>();
  readonly showSeconds = input.required<boolean>();
  readonly showInTabTitle = input.required<boolean>();
  readonly masterVolume = input.required<number>();
  readonly isMuted = input.required<boolean>();
  readonly chimeEnabled = input.required<boolean>();
  readonly channels = input.required<SoundChannelState[]>();
  readonly embedProvider = input<'youtube' | 'spotify' | null>(null);
  readonly safeEmbedUrl = input<SafeResourceUrl | null>(null);
  readonly embedRawInput = input<string>('');
  readonly embedError = input<string | null>(null);
  readonly shieldConfig = input.required<FocusShieldConfig>();
  readonly distractionCount = input<number>(0);
  readonly focusScore = input<number>(100);
  readonly isFullscreen = input<boolean>(false);

  // Outputs
  readonly closePanel = output<void>();
  readonly selectScene = output<WorkspaceSceneId>();
  readonly selectClockStyle = output<ClockStyleId>();
  readonly selectClockSize = output<ClockSize>();
  readonly toggleShowSeconds = output<void>();
  readonly toggleShowInTabTitle = output<void>();
  readonly toggleChannel = output<SoundChannelId>();
  readonly changeChannelVolume = output<{
    id: SoundChannelId;
    volume: number;
  }>();
  readonly changeMasterVolume = output<number>();
  readonly toggleMute = output<void>();
  readonly toggleChime = output<void>();
  readonly applySceneAudio = output<void>();
  readonly applyMediaEmbed = output<string>();
  readonly clearMediaEmbed = output<void>();
  readonly toggleTabGuard = output<boolean>();
  readonly toggleZenLock = output<boolean>();
  readonly toggleFullscreen = output<void>();
  readonly addBlockedSite = output<string>();
  readonly removeBlockedSite = output<string>();
  readonly addParkingThought = output<string>();
  readonly toggleParkingThought = output<string>();
  readonly removeParkingThought = output<string>();

  // Local UI state
  readonly shieldTab = signal<'blocklist' | 'parking'>('blocklist');
  readonly embedDraft = signal<string>('');
  readonly blockedSiteDraft = signal<string>('');
  readonly parkingDraft = signal<string>('');
  private readonly failedThumbIds = signal<ReadonlySet<WorkspaceSceneId>>(
    new Set()
  );

  readonly masterVolumePercent = computed(() =>
    Math.round(this.masterVolume() * 100)
  );

  constructor() {
    effect(() => {
      this.embedDraft.set(this.embedRawInput());
    });
  }

  protected hasThumbError(id: WorkspaceSceneId): boolean {
    return this.failedThumbIds().has(id);
  }

  protected onThumbError(id: WorkspaceSceneId): void {
    this.failedThumbIds.update((prev) => {
      if (prev.has(id)) {
        return prev;
      }
      const next = new Set(prev);
      next.add(id);
      return next;
    });
  }

  protected onEscapeKey(): void {
    if (this.activeTool() !== null) {
      this.closePanel.emit();
    }
  }

  protected toolTitle(tool: Exclude<WorkspaceToolPopover, null>): string {
    switch (tool) {
      case 'audio':
        return 'Âm thanh & Nhạc nền';
      case 'shield':
        return 'Chặn sao nhãng';
      case 'scene':
        return 'Bối cảnh không gian';
      case 'clock':
        return 'Giao diện đồng hồ';
    }
  }

  protected channelIcon(id: SoundChannelId): string {
    switch (id) {
      case 'rain':
        return 'cloud-rain';
      case 'cafe':
        return 'coffee';
      case 'brown':
        return 'waves';
      case 'white':
        return 'radio';
      case 'fireplace':
        return 'flame';
    }
  }

  protected onMasterVolumeInput(event: Event): void {
    const target = event.target as HTMLInputElement;
    const val = Number.parseFloat(target.value);
    if (!Number.isNaN(val)) {
      this.changeMasterVolume.emit(val);
    }
  }

  protected onChannelVolumeInput(id: SoundChannelId, event: Event): void {
    const target = event.target as HTMLInputElement;
    const val = Number.parseFloat(target.value);
    if (!Number.isNaN(val)) {
      this.changeChannelVolume.emit({ id, volume: val });
    }
  }

  protected onEmbedDraftInput(event: Event): void {
    this.embedDraft.set((event.target as HTMLInputElement).value);
  }

  protected onSubmitEmbed(event: Event): void {
    event.preventDefault();
    this.applyMediaEmbed.emit(this.embedDraft().trim());
  }

  protected onClearEmbed(): void {
    this.embedDraft.set('');
    this.clearMediaEmbed.emit();
  }

  protected onBlockedSiteInput(event: Event): void {
    this.blockedSiteDraft.set((event.target as HTMLInputElement).value);
  }

  protected onSubmitBlockedSite(event: Event): void {
    event.preventDefault();
    const site = this.blockedSiteDraft().trim();
    if (!site) {
      return;
    }
    this.addBlockedSite.emit(site);
    this.blockedSiteDraft.set('');
  }

  protected onParkingInput(event: Event): void {
    this.parkingDraft.set((event.target as HTMLInputElement).value);
  }

  protected onSubmitParkingThought(event: Event): void {
    event.preventDefault();
    const text = this.parkingDraft().trim();
    if (!text) {
      return;
    }
    this.addParkingThought.emit(text);
    this.parkingDraft.set('');
  }
}
