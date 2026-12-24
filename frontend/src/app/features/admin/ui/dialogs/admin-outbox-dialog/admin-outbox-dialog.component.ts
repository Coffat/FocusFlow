import { ChangeDetectionStrategy, Component, DestroyRef, inject, output, signal } from '@angular/core';
import { DatePipe } from '@angular/common';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { DialogModule } from 'primeng/dialog';
import { AdminDashboardService, AdminOutboxFailures } from '../../../data/admin-dashboard.service';

@Component({
  selector: 'app-admin-outbox-dialog', standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [DatePipe, DialogModule], styleUrl: '../../../styles/admin-page.scss',
  templateUrl: './admin-outbox-dialog.component.html',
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
