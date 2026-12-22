import { AppIconComponent } from '../../shared/ui/app-icon/app-icon.component';
import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  PLATFORM_ID,
  computed,
  inject,
  signal,
} from '@angular/core';
import { isPlatformBrowser } from '@angular/common';
import { Router } from '@angular/router';
import { FormsModule } from '@angular/forms';
import { ScrollRevealDirective } from '../../shared/directives/scroll-reveal.directive';
import { AuthService } from '../../core/services/auth.service';
import { AmbientAudioService } from '../workspace/data/ambient-audio.service';
import {
  SoundChannelId,
  WorkspaceSceneId,
} from '../workspace/models/workspace.model';
import { FloatingNavbarComponent } from '../../shared/components/floating-navbar/floating-navbar.component';
import { LandingFooterComponent } from '../../shared/components/landing-footer/landing-footer.component';

export type EntityTab = 'roadmap' | 'schedule' | 'learner-model';
export type StageId = 'stage-1' | 'stage-2' | 'stage-3' | 'stage-4';
export type AdaptiveStrategyId = 'domino' | 'recovery' | 'stalled';

export interface TakeawayValidationResult {
  valid: boolean;
  length: number;
  distinctWords: number;
  lengthOk: boolean;
  distinctWordsOk: boolean;
  noRepetitionOk: boolean;
  message: string;
}

export interface SceneOption {
  id: WorkspaceSceneId;
  label: string;
  sublabel: string;
  icon: string;
  bannerClass: string;
  isDarkBanner: boolean;
}

@Component({
  selector: 'app-how-it-works',
  standalone: true,
  imports: [
    AppIconComponent,
    FormsModule,
    FloatingNavbarComponent,
    LandingFooterComponent,
    ScrollRevealDirective,
  ],
  templateUrl: './how-it-works.component.html',
  styleUrl: './how-it-works.component.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class HowItWorksComponent {
  protected readonly authService = inject(AuthService);
  protected readonly ambientAudio = inject(AmbientAudioService);
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);
  private readonly platformId = inject(PLATFORM_ID);

  // Core Architectural State Signals
  readonly activeEntityTab = signal<EntityTab>('roadmap');
  readonly activeStageId = signal<StageId>('stage-1');
  readonly selectedSceneId = signal<WorkspaceSceneId>('architectural');
  readonly previewScheduleMode = signal<'A' | 'B'>('A');
  readonly previewAdaptiveStrategy = signal<AdaptiveStrategyId>('domino');

  // Interactive Validator & Quick Onboarding Inputs
  readonly takeawayInput = signal<string>(
    'Tách riêng lộ trình và lịch học giúp mình dễ sắp xếp lại khi bận đột xuất.'
  );
  readonly quickGoalInput = signal<string>('');

  // 5 Study Workspace Studio Scenes
  readonly sceneOptions: readonly SceneOption[] = [
    {
      id: 'architectural',
      label: 'Giấy kiến trúc',
      sublabel: 'Tối giản, trung tính, tĩnh lặng để đọc sâu.',
      icon: 'architecture',
      bannerClass:
        'bg-gradient-to-br from-[#F7F5F0] to-[#ECEAE2] text-[#1C1F1D] border-outline-variant/60',
      isDarkBanner: false,
    },
    {
      id: 'lofi-night',
      label: 'Đêm Lofi',
      sublabel: 'Ánh đèn vàng ấm áp cho phiên học buổi tối.',
      icon: 'dark_mode',
      bannerClass:
        'bg-gradient-to-br from-[#1B1D2C] to-[#131521] text-[#F4F3F8] border-[#2C3048]',
      isDarkBanner: true,
    },
    {
      id: 'rain',
      label: 'Mưa bên cửa sổ',
      sublabel: 'Tiếng mưa dịu nhẹ bên khung cửa, dễ tập trung.',
      icon: 'rainy',
      bannerClass:
        'bg-gradient-to-br from-[#162332] to-[#0F1824] text-[#F1F6FA] border-[#263B52]',
      isDarkBanner: true,
    },
    {
      id: 'cafe',
      label: 'Quán cafe chiều',
      sublabel: 'Không khí quán chiều ấm cúng, nhịp nền dễ chịu.',
      icon: 'coffee',
      bannerClass:
        'bg-gradient-to-br from-[#F6EFE6] to-[#EADFD1] text-[#2A1D15] border-[#DFD1C0]',
      isDarkBanner: false,
    },
    {
      id: 'library',
      label: 'Thư viện cổ điển',
      sublabel: 'Sắc giấy cổ điển ấm mắt, yên tĩnh và sâu lắng.',
      icon: 'local_library',
      bannerClass:
        'bg-gradient-to-br from-[#261A14] to-[#1A110C] text-[#F7EFE6] border-[#3E2C22]',
      isDarkBanner: true,
    },
  ];

  readonly activeScene = computed<SceneOption>(
    () =>
      this.sceneOptions.find((scene) => scene.id === this.selectedSceneId()) ??
      this.sceneOptions[0]
  );

  readonly activeSoundCount = computed<number>(
    () => this.ambientAudio.channels().filter((channel) => channel.active).length
  );

  private readonly channelDisplayLabels: Record<SoundChannelId, string> = {
    rain: 'Tiếng mưa',
    cafe: 'Quán cafe ấm',
    brown: 'Tiếng ồn nâu',
    white: 'Tiếng ồn trắng',
    fireplace: 'Lò sưởi & Gió',
  };

  // TakeawayGuard live validation rules
  readonly takeawayValidation = computed<TakeawayValidationResult>(() => {
    const raw = this.takeawayInput();
    const length = raw.trim().length;
    const words = raw
      .trim()
      .toLowerCase()
      .split(/[\s,.;:!?()"-]+/)
      .filter((w) => w.length > 0);
    const distinctWords = new Set(words).size;

    // Repetition check: matches backend MAX_CONSECUTIVE_SAME_CHAR = 5 (rejects 6+ identical consecutive chars)
    const hasExcessiveRepetition = /(.)\1{5,}/.test(raw);

    const lengthOk = length >= 30;
    const distinctWordsOk = distinctWords >= 6;
    const noRepetitionOk = !hasExcessiveRepetition;
    const valid = lengthOk && distinctWordsOk && noRepetitionOk;

    let message = '';
    if (length === 0) {
      message = 'Hãy nhập thử một ý chính bạn rút ra được sau buổi học.';
    } else if (!lengthOk) {
      message = `Cần tối thiểu 30 ký tự để ghi chú đủ rõ ý (hiện có ${length}/30).`;
    } else if (!distinctWordsOk) {
      message = `Cần tối thiểu 6 từ khác nhau để tránh ghi qua loa hoặc lặp từ (hiện có ${distinctWords}/6).`;
    } else if (!noRepetitionOk) {
      message = 'Phát hiện ký tự lặp quá 5 lần liên tiếp. Hãy viết lại điều bạn thật sự học được nhé.';
    } else {
      message = 'Rất tốt! Ghi chú đạt chuẩn, lưu ngay vào lịch sử học tập và không tốn lượt AI.';
    }

    return {
      valid,
      length,
      distinctWords,
      lengthOk,
      distinctWordsOk,
      noRepetitionOk,
      message,
    };
  });

  constructor() {
    // Stop all testing audio channels when leaving this page to prevent background noise
    this.destroyRef.onDestroy(() => {
      this.ambientAudio.stopAllSounds();
    });
  }

  setEntityTab(tab: EntityTab): void {
    this.activeEntityTab.set(tab);
  }

  setStage(stage: StageId): void {
    this.activeStageId.set(stage);
  }

  setScheduleMode(mode: 'A' | 'B'): void {
    this.previewScheduleMode.set(mode);
  }

  setAdaptiveStrategy(strategy: AdaptiveStrategyId): void {
    this.previewAdaptiveStrategy.set(strategy);
  }

  getChannelDisplayLabel(channelId: SoundChannelId, fallback: string): string {
    return this.channelDisplayLabels[channelId] ?? fallback;
  }

  selectScene(sceneId: WorkspaceSceneId): void {
    this.selectedSceneId.set(sceneId);
    if (this.ambientAudio.isAnySoundPlaying()) {
      this.ambientAudio.applyScenePreset(sceneId);
    }
  }

  toggleAudioChannel(channelId: SoundChannelId): void {
    this.ambientAudio.toggleChannel(channelId);
  }

  toggleMasterAudio(): void {
    if (this.ambientAudio.isAnySoundPlaying()) {
      this.ambientAudio.stopAllSounds();
    } else {
      this.ambientAudio.applyScenePreset(this.selectedSceneId());
      if (!this.ambientAudio.isAnySoundPlaying()) {
        this.ambientAudio.toggleChannel('rain');
      }
    }
  }

  setTakeawayInput(text: string): void {
    this.takeawayInput.set(text);
  }

  setQuickGoal(goal: string): void {
    this.quickGoalInput.set(goal);
  }

  startJourney(goal?: string): void {
    const targetGoal = (goal ?? this.quickGoalInput()).trim();
    if (this.authService.isAuthenticated()) {
      this.router.navigate(['/roadmaps'], {
        queryParams: targetGoal ? { goal: targetGoal } : undefined,
      });
    } else {
      this.router.navigate(['/sign-up'], {
        queryParams: targetGoal ? { goal: targetGoal } : undefined,
      });
    }
  }

  scrollTo(elementId: string, event?: Event): void {
    if (event) {
      event.preventDefault();
    }
    if (isPlatformBrowser(this.platformId)) {
      const element = document.getElementById(elementId);
      if (element && typeof element.scrollIntoView === 'function') {
        element.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    }
  }
}
