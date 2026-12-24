import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  Directive,
  ElementRef,
  afterNextRender,
  inject,
  signal,
} from '@angular/core';
import { RouterOutlet } from '@angular/router';
import { Confirmation, ToastMessageOptions } from 'primeng/api';
import { ConfirmDialog } from 'primeng/confirmdialog';
import { Toast } from 'primeng/toast';
import {
  AlertTriangle,
  Check,
  CheckCircle2,
  CircleX,
  Copy,
  Crown,
  Info,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  ShieldAlert,
  Sparkles,
  Trash2,
  X,
} from 'lucide-angular';
import { NetworkStatusService } from './core/services/network-status.service';
import { OfflineBannerComponent } from './shared/ui/offline-banner/offline-banner.component';
import { SystemPopupComponent } from './shared/ui/system-popup/system-popup.component';
import { ConsentRequiredComponent } from './features/auth/pages/consent-required/consent-required.component';

export type ConfirmDialogTone = 'danger' | 'warn' | 'primary';

// PrimeNG renders the modal around the headless template and generates its label ID.
@Directive({ selector: '[ffConfirmTitle]' })
class ConfirmTitleDirective {
  constructor() {
    const title = inject<ElementRef<HTMLHeadingElement>>(ElementRef).nativeElement;
    afterNextRender(() => {
      const dialog = title.closest('[role="alertdialog"]');
      dialog?.setAttribute('aria-labelledby', title.id);
    });
  }
}

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [
    RouterOutlet,
    Toast,
    ConfirmDialog,
    ConfirmTitleDirective,
    OfflineBannerComponent,
    SystemPopupComponent,
    ConsentRequiredComponent,
    LucideAngularModule,
  ],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        Info,
        AlertTriangle,
        CircleX,
        CheckCircle2,
        Crown,
        ShieldAlert,
        Sparkles,
        Trash2,
        X,
        Copy,
        Check,
      }),
    },
  ],
  templateUrl: './app.html',
  styleUrl: './app.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class App {
  private readonly destroyRef = inject(DestroyRef);
  private readonly networkStatus = inject(NetworkStatusService);

  readonly title = signal('FocusFlow');
  readonly isOffline = this.networkStatus.isOffline;
  readonly copiedCorrelationId = signal<string | null>(null);
  readonly toastBreakpoints: Record<string, Record<string, string>> = {
    '640px': {
      width: 'calc(100vw - 1.5rem)',
      right: '0.75rem',
      left: '0.75rem',
    },
  };

  private copyTimerId: ReturnType<typeof setTimeout> | null = null;

  constructor() {
    this.destroyRef.onDestroy(() => {
      this.clearCopyTimer();
    });
  }

  getToastIcon(severity: string | undefined): string {
    switch (severity) {
      case 'success':
        return 'check-circle-2';
      case 'warn':
        return 'alert-triangle';
      case 'error':
        return 'circle-x';
      case 'info':
      default:
        return 'info';
    }
  }

  getToastAccentVar(severity: string | undefined): string {
    switch (severity) {
      case 'success':
        return 'var(--primary)';
      case 'warn':
        return 'var(--warning)';
      case 'error':
        return 'var(--error)';
      case 'info':
      default:
        return 'var(--on-surface-variant)';
    }
  }

  getToastSoftBgVar(severity: string | undefined): string {
    switch (severity) {
      case 'success':
        return 'var(--primary-soft)';
      case 'warn':
        return 'var(--warning-soft)';
      case 'error':
        return 'var(--error-soft)';
      case 'info':
      default:
        return 'var(--surface-container-low)';
    }
  }

  getCorrelationId(message: ToastMessageOptions | null | undefined): string | null {
    const data: unknown = message?.data;
    if (typeof data !== 'object' || data === null) {
      return null;
    }
    const candidate = (data as Record<string, unknown>)['correlationId'];
    if (typeof candidate !== 'string') {
      return null;
    }
    const trimmed = candidate.trim();
    return trimmed.length > 0 ? trimmed : null;
  }

  copyCorrelationId(cid: string): void {
    const trimmed = cid.trim();
    if (!trimmed) {
      return;
    }

    if (typeof navigator !== 'undefined' && navigator.clipboard?.writeText) {
      void navigator.clipboard.writeText(trimmed).catch(() => undefined);
    }

    this.copiedCorrelationId.set(trimmed);
    this.clearCopyTimer();
    this.copyTimerId = setTimeout(() => {
      this.copiedCorrelationId.set(null);
      this.copyTimerId = null;
    }, 2000);
  }

  getConfirmTone(confirmation: Confirmation | null | undefined): ConfirmDialogTone {
    const acceptClass = (confirmation?.acceptButtonStyleClass ?? '').toLowerCase();
    const icon = (confirmation?.icon ?? '').toLowerCase();
    if (acceptClass.includes('danger') || icon.includes('trash')) {
      return 'danger';
    }
    if (
      acceptClass.includes('warn') ||
      icon.includes('exclamation') ||
      icon.includes('warning')
    ) {
      return 'warn';
    }
    return 'primary';
  }

  getConfirmIcon(tone: ConfirmDialogTone): string {
    switch (tone) {
      case 'danger':
        return 'trash-2';
      case 'warn':
        return 'shield-alert';
      case 'primary':
      default:
        return 'sparkles';
    }
  }

  getConfirmHaloBgVar(tone: ConfirmDialogTone): string {
    switch (tone) {
      case 'danger':
        return 'var(--error-soft)';
      case 'warn':
        return 'var(--warning-soft)';
      case 'primary':
      default:
        return 'var(--primary-soft)';
    }
  }

  getConfirmAccentVar(tone: ConfirmDialogTone): string {
    switch (tone) {
      case 'danger':
        return 'var(--error)';
      case 'warn':
        return 'var(--warning)';
      case 'primary':
      default:
        return 'var(--primary)';
    }
  }

  getConfirmAcceptBgVar(tone: ConfirmDialogTone): string {
    return tone === 'danger' ? 'var(--destructive)' : 'var(--primary)';
  }

  getConfirmAcceptFgVar(tone: ConfirmDialogTone): string {
    return tone === 'danger' ? 'var(--destructive-foreground)' : 'var(--on-primary)';
  }

  private clearCopyTimer(): void {
    if (this.copyTimerId !== null) {
      clearTimeout(this.copyTimerId);
      this.copyTimerId = null;
    }
  }
}
