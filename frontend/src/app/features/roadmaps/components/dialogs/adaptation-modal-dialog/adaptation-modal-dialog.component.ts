import {
  ChangeDetectionStrategy,
  Component,
  HostListener,
  computed,
  input,
  linkedSignal,
  output,
  signal,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Dialog } from 'primeng/dialog';
import {
  AlertTriangle,
  ArrowRight,
  CalendarClock,
  Check,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  PlayCircle,
  ShieldCheck,
  Sparkles,
} from 'lucide-angular';
import { AlertBannerComponent } from '../../../../../shared/ui/alert-banner/alert-banner.component';
import { SoftOverflowWarningSchema } from '../../../models/roadmap.model';

export type AdaptationStrategyType = 'DOMINO_SHIFT' | 'COMPACT_REBALANCE' | 'BACKLOG_PAUSE';
export type AdaptationModalMode = 'overdue_recovery' | 'resume_domino';

export interface AdaptationConfirmEvent {
  strategy: AdaptationStrategyType;
  roadmapId?: string | null;
  confirmSoftOverflow?: boolean;
}

@Component({
  selector: 'app-adaptation-modal-dialog',
  standalone: true,
  imports: [Dialog, FormsModule, LucideAngularModule, AlertBannerComponent],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        AlertTriangle,
        ArrowRight,
        CalendarClock,
        Check,
        PlayCircle,
        ShieldCheck,
        Sparkles,
      }),
    },
  ],
  templateUrl: './adaptation-modal-dialog.component.html',
  styleUrl: './adaptation-modal-dialog.component.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AdaptationModalDialogComponent {
  readonly open = input<boolean>(false);
  readonly mode = input<AdaptationModalMode>('overdue_recovery');
  readonly roadmapId = input<string | null>(null);
  readonly roadmapTitle = input<string>('');
  readonly missedSessionsCount = input<number>(0);
  readonly missedMinutes = input<number>(0);
  readonly currentDeadline = input<string>('');
  readonly shiftedDeadline = input<string>('');
  readonly submitting = input<boolean>(false);
  readonly errorMessage = input<string | null>(null);
  readonly softOverflowRequired = input<boolean>(false);
  readonly softOverflowWarnings = input<SoftOverflowWarningSchema[]>([]);

  readonly closeModal = output<void>();
  readonly confirmAdaptation = output<AdaptationConfirmEvent>();

  readonly selectedStrategy = signal<AdaptationStrategyType>('DOMINO_SHIFT');

  readonly softOverflowConfirmed = linkedSignal<
    { open: boolean; required: boolean; warnings: SoftOverflowWarningSchema[] },
    boolean
  >({
    source: () => ({
      open: this.open(),
      required: this.softOverflowRequired(),
      warnings: this.softOverflowWarnings(),
    }),
    computation: () => false,
  });

  readonly hasSoftOverflowWarnings = computed<boolean>(
    () => this.softOverflowWarnings().length > 0
  );

  readonly requiresSoftOverflowConfirmation = computed<boolean>(
    () => this.softOverflowRequired() || this.hasSoftOverflowWarnings()
  );

  readonly isConfirmDisabled = computed<boolean>(() => {
    if (this.submitting()) return true;
    if (this.mode() === 'resume_domino' && this.requiresSoftOverflowConfirmation()) {
      return !this.softOverflowConfirmed();
    }
    return false;
  });

  @HostListener('document:keydown.escape')
  onEscapeKey(): void {
    if (this.open() && !this.submitting()) {
      this.closeModal.emit();
    }
  }

  selectStrategy(strategy: AdaptationStrategyType): void {
    if (this.submitting()) {
      return;
    }
    this.selectedStrategy.set(strategy);
  }

  onVisibleChange(nextVisible: boolean): void {
    if (!nextVisible) {
      this.onClose();
    }
  }

  onClose(): void {
    if (this.submitting()) {
      return;
    }
    this.closeModal.emit();
  }

  onConfirm(): void {
    if (this.isConfirmDisabled()) {
      return;
    }

    if (this.mode() === 'resume_domino') {
      this.confirmAdaptation.emit({
        strategy: 'DOMINO_SHIFT',
        roadmapId: this.roadmapId(),
        confirmSoftOverflow: this.requiresSoftOverflowConfirmation()
          ? this.softOverflowConfirmed()
          : false,
      });
      return;
    }

    this.confirmAdaptation.emit({
      strategy: this.selectedStrategy(),
      roadmapId: this.roadmapId(),
    });
  }
}
