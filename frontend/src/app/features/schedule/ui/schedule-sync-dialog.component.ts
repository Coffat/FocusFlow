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
import { AppToastService } from '../../../core/services/app-toast.service';
import { WebcalStatusResponseDTO } from '../models/schedule.model';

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
  styles: [`
    :host ::ng-deep .ff-schedule-dialog {
      border: 1px solid var(--outline-variant);
      border-radius: 14px;
      overflow: hidden;
      box-shadow: 0 20px 50px -20px rgba(27, 28, 28, 0.22);
    }
    :host ::ng-deep .ff-schedule-dialog .p-dialog-header {
      padding: 18px 22px 14px;
      border-bottom: 1px solid var(--hairline);
    }
    :host ::ng-deep .ff-schedule-dialog .p-dialog-content {
      padding: 16px 22px 20px;
    }
  `],
  template: `
    <p-dialog
      [visible]="visible()"
      (visibleChange)="visibleChange.emit($event)"
      [modal]="true"
      [dismissableMask]="true"
      [closeOnEscape]="true"
      [draggable]="false"
      [resizable]="false"
      styleClass="ff-schedule-dialog"
      [style]="{ width: 'min(94vw, 560px)', background: 'var(--surface-container-lowest)', color: 'var(--on-surface)' }"
      data-testid="schedule-sync-dialog"
    >
      <ng-template #header>
        <div>
          <span class="text-[11px] font-medium uppercase tracking-wider text-[var(--on-surface-variant)] block mb-0.5">
            Kết nối &amp; Xuất lịch
          </span>
          <h2 class="text-lg font-semibold text-[var(--on-surface)]">
            Đồng bộ lịch học FocusFlow
          </h2>
        </div>
      </ng-template>

      <div class="divide-y divide-[var(--hairline)] pt-1">
        <!-- 1. Google Calendar (Two-way Sync UC-17) -->
        <section class="pb-4 space-y-3" aria-label="Đồng bộ Google Calendar">
          <div class="flex items-start justify-between gap-3">
            <div class="space-y-0.5">
              <div class="flex items-center gap-2">
                <lucide-icon name="calendar" [size]="15" class="text-[var(--primary)]" aria-hidden="true"></lucide-icon>
                <h3 class="font-sans text-sm font-semibold text-[var(--on-surface)]">
                  Google Calendar (2 chiều)
                </h3>
              </div>
              <p class="text-xs text-[var(--on-surface-variant)] leading-relaxed">
                Tự động hiển thị các khoảng bận từ Google Calendar lên lưới và đồng bộ khung học FocusFlow sang lịch của bạn.
              </p>
            </div>

            @if (googleConnected()) {
              <span class="inline-flex items-center gap-1.5 text-xs font-medium text-[var(--primary)] shrink-0">
                <span class="w-1.5 h-1.5 rounded-full bg-[var(--primary)]" aria-hidden="true"></span>
                <span>Đã kết nối</span>
              </span>
            } @else {
              <span class="text-xs text-[var(--on-surface-variant)] shrink-0">
                Chưa liên kết
              </span>
            }
          </div>

          <div class="flex flex-wrap items-center gap-2">
            @if (!googleConnected()) {
              <button
                type="button"
                class="btn-pill-action primary"
                [disabled]="googleLoading()"
                (click)="connectGoogle.emit()"
                data-testid="sync-connect-google-btn"
              >
                <lucide-icon name="link-2" [size]="14" aria-hidden="true"></lucide-icon>
                <span>{{ googleLoading() ? 'Đang chuyển hướng...' : 'Kết nối Google Calendar' }}</span>
              </button>
            } @else {
              <button
                type="button"
                class="btn-pill-action outline"
                [disabled]="googleLoading()"
                (click)="disconnectGoogle.emit()"
                data-testid="sync-disconnect-google-btn"
              >
                <lucide-icon name="unlink" [size]="14" aria-hidden="true"></lucide-icon>
                <span>Ngắt kết nối Google Calendar</span>
              </button>
            }
          </div>
        </section>

        <!-- 2. Calendar Sync Subscription (Read-only, One-time Reveal) -->
        <section class="py-4 space-y-3" aria-label="Đăng ký liên kết đồng bộ lịch">
          <div class="flex items-start justify-between gap-3">
            <div class="space-y-0.5">
              <div class="flex items-center gap-2">
                <lucide-icon name="link-2" [size]="15" class="text-[var(--sched-slate,#475569)]" aria-hidden="true"></lucide-icon>
                <h3 class="font-sans text-sm font-semibold text-[var(--on-surface)]">
                  Đăng ký liên kết đồng bộ lịch (chỉ đọc)
                </h3>
              </div>
              <p class="text-xs text-[var(--on-surface-variant)] leading-relaxed">
                Dùng liên kết đồng bộ lịch riêng tư để theo dõi lịch học trên Apple Calendar, Outlook hoặc Google Calendar.
              </p>
            </div>

            @if (webcalStatus()?.has_active_token) {
              <span class="inline-flex items-center gap-1.5 text-xs font-medium text-[var(--primary)] shrink-0">
                <span class="w-1.5 h-1.5 rounded-full bg-[var(--primary)]" aria-hidden="true"></span>
                <span>Đang hoạt động</span>
              </span>
            } @else {
              <span class="text-xs text-[var(--on-surface-variant)] shrink-0">
                Chưa tạo
              </span>
            }
          </div>

          @if (webcalStatus()?.rotated_at; as rotatedAt) {
            <div class="text-[11px] text-[var(--on-surface-variant)] ff-tabular flex flex-wrap gap-x-4 gap-y-1">
              <span>Cấp gần nhất: {{ formatDateTime(rotatedAt) }}</span>
              @if (webcalStatus()?.last_used_at; as lastUsed) {
                <span>Truy cập cuối: {{ formatDateTime(lastUsed) }}</span>
              }
            </div>
          }

          <!-- One-time revealed Sync URL -->
          @if (revealedWebcalUrl(); as url) {
            <div
              role="status"
              data-testid="webcal-one-time-url-box"
              class="p-3.5 rounded-lg border border-[var(--warning)]/40 bg-[var(--warning-soft)] space-y-2.5"
            >
              <div class="flex items-start gap-2 text-xs text-[var(--warning)] font-semibold">
                <lucide-icon name="alert-triangle" [size]="14" class="shrink-0 mt-0.5" aria-hidden="true"></lucide-icon>
                <span>
                  Liên kết chỉ hiển thị MỘT LẦN DUY NHẤT. Hãy sao chép ngay trước khi đóng hộp thoại.
                </span>
              </div>

              <div class="flex items-center gap-2">
                <input
                  type="text"
                  readonly
                  [value]="url"
                  aria-label="Liên kết đồng bộ lịch riêng tư"
                  class="flex-1 min-w-0 h-9 rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] text-[var(--on-surface)] px-3 text-xs font-mono ff-tabular"
                />
                <button
                  type="button"
                  class="btn-pill-action primary shrink-0"
                  (click)="copyWebcalUrl(url)"
                  data-testid="copy-webcal-url-btn"
                >
                  <lucide-icon [name]="copied() ? 'check' : 'copy'" [size]="13" aria-hidden="true"></lucide-icon>
                  <span>{{ copied() ? 'Đã chép' : 'Sao chép' }}</span>
                </button>
              </div>
            </div>
          }

          <div class="flex flex-wrap items-center gap-2">
            <button
              type="button"
              class="btn-pill-action outline"
              [disabled]="webcalLoading()"
              (click)="rotateWebcal.emit()"
              data-testid="rotate-webcal-btn"
            >
              <lucide-icon name="refresh-cw" [size]="13" [class.animate-spin]="webcalLoading()" aria-hidden="true"></lucide-icon>
              <span>
                {{ webcalStatus()?.has_active_token ? 'Tạo lại liên kết mới' : 'Tạo liên kết đồng bộ lịch' }}
              </span>
            </button>

            @if (webcalStatus()?.has_active_token) {
              <button
                type="button"
                class="btn-pill-action outline"
                [disabled]="webcalLoading()"
                (click)="revokeWebcal.emit()"
                data-testid="revoke-webcal-btn"
              >
                <lucide-icon name="trash-2" [size]="13" aria-hidden="true"></lucide-icon>
                <span>Thu hồi liên kết</span>
              </button>
            }
          </div>
        </section>

        <!-- 3. Export .ics Snapshot -->
        <section class="pt-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div class="space-y-0.5">
            <h3 class="font-sans text-sm font-semibold text-[var(--on-surface)]">
              Xuất tệp lịch chuẩn (.ics)
            </h3>
            <p class="text-xs text-[var(--on-surface-variant)]">
              Tải bản sao lịch học chính thức (<code class="ff-tabular">focusflow-schedule.ics</code>) để nhập nhanh vào mọi ứng dụng lịch.
            </p>
          </div>
          <button
            type="button"
            class="btn-pill-action outline shrink-0"
            [disabled]="exportingIcs()"
            (click)="exportIcs.emit()"
            data-testid="export-ics-btn"
          >
            <lucide-icon name="download" [size]="14" aria-hidden="true"></lucide-icon>
            <span>{{ exportingIcs() ? 'Đang xuất...' : 'Tải file .ics ngay' }}</span>
          </button>
        </section>
      </div>
    </p-dialog>
  `,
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
