import { ChangeDetectionStrategy, Component, DestroyRef, inject, output, signal } from '@angular/core';
import { DatePipe } from '@angular/common';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { DialogModule } from 'primeng/dialog';
import { AdminDashboardService, AdminOutboxFailures } from '../services/admin-dashboard.service';

@Component({
  selector: 'app-admin-outbox-dialog', standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [DatePipe, DialogModule], styleUrl: './admin-page.scss',
  template: `
    <p-dialog header="Lỗi Outbox" [visible]="true" (visibleChange)="!$event && closed.emit()" [modal]="true" [closable]="!saving()" [style]="{ width: '800px', maxWidth: '94vw' }">
      <p class="text-sm mb-4 text-[var(--on-surface-variant)]">Đánh dấu đã xem sẽ xóa thông báo chưa đọc của bạn. Sự kiện lỗi vẫn được giữ lại để theo dõi và xử lý.</p>
      @if (error(); as message) {
        <p role="alert" class="attention mb-3">{{ message }} <button class="underline" [disabled]="saving()" (click)="load()">Thử lại</button></p>
      }
      @if (loading()) { <p role="status">Đang tải lỗi Outbox…</p> }
      @else if (data(); as d) {
        <p class="text-sm mb-3" role="status">{{ d.unread_count }} chưa xem / {{ d.total }} sự kiện lỗi</p>
        @if (!d.items.length) { <p class="admin-card">Không có sự kiện lỗi.</p> }
        <ul class="divide-y divide-[var(--outline-variant)]">
          @for (item of d.items; track item.id) {
            <li class="py-4 space-y-2 text-sm min-w-0">
              <div class="flex flex-wrap items-center justify-between gap-2"><strong class="break-all">{{ item.event_type }}</strong><span class="admin-badge-pill">{{ item.acknowledged ? 'Đã xem' : 'Chưa xem' }}</span></div>
              <p>{{ failureDescription(item.failure_code) }}</p>
              <dl class="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs text-[var(--on-surface-variant)]">
                <div><dt>Mã lỗi</dt><dd class="break-all">{{ item.failure_code }}</dd></div>
                <div><dt>Số lần thử lại</dt><dd>{{ item.retry_count }}</dd></div>
                <div><dt>Thời gian tạo</dt><dd>{{ item.created_at | date:'HH:mm dd/MM/yyyy' }}</dd></div>
                @if (item.error_type) { <div><dt>Loại lỗi</dt><dd>{{ item.error_type }}</dd></div> }
                <div class="sm:col-span-2"><dt>ID sự kiện</dt><dd class="break-all">{{ item.id }}</dd></div>
                @if (item.correlation_id) { <div class="sm:col-span-2"><dt>Mã tham chiếu</dt><dd class="break-all">{{ item.correlation_id }}</dd></div> }
              </dl>
            </li>
          }
        </ul>
        @if (d.total > pageSize) {
          <div class="flex flex-wrap items-center justify-between gap-2 mt-4">
            <button class="admin-action admin-action--secondary" [disabled]="offset() === 0 || saving()" (click)="changePage(-1)">Trang trước</button>
            <span class="text-xs">Trang {{ offset() / pageSize + 1 }}</span>
            <button class="admin-action admin-action--secondary" [disabled]="offset() + pageSize >= d.total || saving()" (click)="changePage(1)">Trang sau</button>
          </div>
        }
      }
      <ng-template #footer>
        <div class="flex flex-wrap justify-end gap-2">
          <button class="admin-action admin-action--secondary" [disabled]="saving()" (click)="closed.emit()">Đóng</button>
          <button class="admin-action admin-action--secondary" [disabled]="loading() || saving() || !data()?.items?.length" (click)="acknowledge(false)">Đã xem trang này</button>
          <button class="admin-action" [disabled]="loading() || saving() || !data()?.unread_count" (click)="acknowledge(true)">{{ saving() ? 'Đang lưu…' : 'Đánh dấu tất cả đã xem' }}</button>
        </div>
      </ng-template>
    </p-dialog>
  `,
})
export class AdminOutboxDialogComponent {
  private readonly service = inject(AdminDashboardService);
  private readonly destroyRef = inject(DestroyRef);
  readonly closed = output<void>();
  readonly unreadChanged = output<number>();
  readonly pageSize = 20;
  readonly offset = signal(0);
  readonly data = signal<AdminOutboxFailures | null>(null);
  readonly loading = signal(true);
  readonly saving = signal(false);
  readonly error = signal<string | null>(null);
  constructor() { this.load(); }
  load(): void {
    this.loading.set(true); this.error.set(null);
    this.service.getOutboxFailures(this.pageSize, this.offset()).pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
      next: d => { this.data.set(d); this.unreadChanged.emit(d.unread_count); this.loading.set(false); },
      error: () => { this.loading.set(false); this.error.set('Không tải được danh sách lỗi Outbox.'); },
    });
  }
  changePage(direction: number): void { this.offset.update(offset => Math.max(0, offset + direction * this.pageSize)); this.load(); }
  acknowledge(all: boolean): void {
    const d = this.data();
    if (!d || this.saving()) return;
    this.saving.set(true); this.error.set(null);
    const request = all ? this.service.acknowledgeAllOutbox(d.snapshot_at) : this.service.acknowledgeOutbox(d.items.map(item => item.id));
    request.pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
      next: () => { this.saving.set(false); this.load(); },
      error: () => { this.saving.set(false); this.error.set('Chưa lưu được trạng thái đã xem. Vui lòng thử lại.'); },
    });
  }
  failureDescription(code: string): string {
    switch (code) {
      case 'NO_HANDLER_REGISTERED': return 'Chưa đăng ký bộ xử lý cho loại sự kiện này.';
      case 'MAX_RETRIES_EXCEEDED': return 'Gửi sự kiện thất bại sau khi đã hết số lần thử lại.';
      case 'DISPATCH_FAILED': return 'Không gửi được sự kiện tới bộ xử lý.';
      default: return 'Sự kiện xử lý thất bại. Dùng mã tham chiếu để kiểm tra nhật ký máy chủ.';
    }
  }
}
