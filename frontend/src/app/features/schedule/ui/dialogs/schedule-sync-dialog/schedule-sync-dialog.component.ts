import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  inject,
  input,
  output,
  signal,
} from '@angular/core';
import { Dialog } from 'primeng/dialog';
import {
  AlertTriangle,
  Calendar,
  Check,
  CheckCircle2,
  Copy,
  Download,
  Link2,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  RefreshCw,
  Trash2,
  Unlink,
} from 'lucide-angular';
import { AppToastService } from '@core/services/app-toast.service';
import { WebcalStatusResponseDTO } from '../../../models/schedule.model';

@Component({
  selector: 'ff-schedule-sync-dialog',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [Dialog, LucideAngularModule],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        AlertTriangle,
        Calendar,
        Check,
        CheckCircle2,
        Copy,
        Download,
        Link2,
        RefreshCw,
        Trash2,
        Unlink,
      }),
    },
  ],
  styleUrl: './schedule-sync-dialog.component.scss',
  templateUrl: './schedule-sync-dialog.component.html',
})
export class ScheduleSyncDialogComponent {
  readonly visible = input<boolean>(false);
  readonly googleConnected = input<boolean>(false);
  readonly googleLoading = input<boolean>(false);
  readonly webcalStatus = input<WebcalStatusResponseDTO | null>(null);
  readonly revealedWebcalUrl = input<string | null>(null);
  readonly webcalLoading = input<boolean>(false);
  readonly exportingIcs = input<boolean>(false);

  readonly visibleChange = output<boolean>();
  readonly connectGoogle = output<void>();
  readonly disconnectGoogle = output<void>();
  readonly rotateWebcal = output<void>();
  readonly revokeWebcal = output<void>();
  readonly exportIcs = output<void>();
  readonly copySuccess = output<void>();

  private readonly destroyRef = inject(DestroyRef);
  private readonly appToast = inject(AppToastService);
  private copiedTimer: ReturnType<typeof setTimeout> | null = null;

  readonly copied = signal<boolean>(false);

  constructor() {
    this.destroyRef.onDestroy(() => {
      if (this.copiedTimer !== null) {
        clearTimeout(this.copiedTimer);
        this.copiedTimer = null;
      }
    });
  }

  async copyWebcalUrl(url: string): Promise<void> {
    try {
      if (typeof navigator === 'undefined' || !navigator.clipboard?.writeText) {
        throw new Error('Clipboard unavailable');
      }
      await navigator.clipboard.writeText(url);
      this.copied.set(true);
      this.copySuccess.emit();
      if (this.copiedTimer !== null) {
        clearTimeout(this.copiedTimer);
      }
      this.copiedTimer = setTimeout(() => {
        this.copied.set(false);
        this.copiedTimer = null;
      }, 2500);
    } catch {
      this.copied.set(false);
      this.appToast.warn(
        'Không thể tự động sao chép',
        'Vui lòng bôi đen liên kết và nhấn Ctrl+C / Cmd+C.'
      );
    }
  }

  formatDateTime(iso: string): string {
    const dt = new Date(iso);
    if (Number.isNaN(dt.getTime())) return iso;
    return dt.toLocaleString('vi-VN', {
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
      hour12: false,
    });
  }
}
