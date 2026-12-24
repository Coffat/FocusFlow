import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  OnInit,
  computed,
  inject,
  signal,
} from '@angular/core';
import { DatePipe } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
import { FormsModule } from '@angular/forms';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Observable, Subscription } from 'rxjs';
import { Copy, LUCIDE_ICONS, LucideAngularModule, LucideIconProvider } from 'lucide-angular';
import { ButtonModule } from 'primeng/button';
import { DrawerModule } from 'primeng/drawer';
import { DialogModule } from 'primeng/dialog';
import { InputNumberModule } from 'primeng/inputnumber';
import { InputTextModule } from 'primeng/inputtext';
import { SelectModule } from 'primeng/select';
import { TableModule } from 'primeng/table';
import { TagModule } from 'primeng/tag';
import { AppToastService } from '@core/services/app-toast.service';
import { PageHeaderComponent } from '@shared/ui/page-header/page-header.component';
import {
  AdminRevealPiiResponseDTO,
  AdminUserDTO,
  AdminUsersService,
} from '../../data/admin-users.service';

type UserAction = 'LOCK' | 'TIER' | 'QUOTA';

@Component({
  selector: 'app-admin-users-panel',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({ Copy }),
    },
  ],
  imports: [
    DatePipe,
    FormsModule,
    LucideAngularModule,
    ButtonModule,
    DialogModule,
    DrawerModule,
    InputNumberModule,
    InputTextModule,
    SelectModule,
    TableModule,
    TagModule,
    PageHeaderComponent,
  ],
  styleUrls: ['../../styles/admin-page.scss', './admin-users-panel.component.scss'],
  templateUrl: './admin-users-panel.component.html',
})
export class AdminUsersPanelComponent implements OnInit {
  private readonly service = inject(AdminUsersService);
  private readonly toast = inject(AppToastService);
  private readonly destroyRef = inject(DestroyRef);

  readonly tierOptions = [
    { label: 'Tất cả gói', value: 'ALL' },
    { label: 'FREE', value: 'FREE' },
    { label: 'PREMIUM', value: 'PREMIUM' },
  ];
  readonly tierChoices = this.tierOptions.slice(1);

  readonly users = signal<AdminUserDTO[]>([]);
  readonly loading = signal(false);
  readonly error = signal<string | null>(null);
  readonly search = signal('');
  readonly tier = signal('ALL');
  readonly lockOptions = [
    { label: 'Mọi trạng thái', value: 'ALL' },
    { label: 'Hoạt động', value: 'ACTIVE' },
    { label: 'Đã khóa', value: 'LOCKED' },
  ];
  readonly lockFilter = signal<'ALL' | 'ACTIVE' | 'LOCKED'>('ALL');
  readonly pageSize = 50;
  readonly page = signal(0);
  readonly total = signal(0);
  readonly rangeLabel = computed(() => {
    const total = this.total();
    if (total === 0) {
      return '0 người dùng';
    }
    const from = this.page() * this.pageSize + 1;
    const to = Math.min(total, (this.page() + 1) * this.pageSize);
    return `${from}–${to} / ${total}`;
  });

  readonly detail = signal<AdminUserDTO | null>(null);
  readonly detailLoading = signal(false);
  readonly detailError = signal<string | null>(null);
  readonly selected = signal<AdminUserDTO | null>(null);
  readonly action = signal<UserAction>('LOCK');
  readonly reason = signal('');
  readonly newTier = signal<'FREE' | 'PREMIUM'>('PREMIUM');
  readonly durationDays = signal(30);
  readonly monthlyLimit = signal(30);
  readonly resetUsed = signal(false);
  readonly saving = signal(false);
  readonly dialogError = signal<string | null>(null);

  readonly revealTarget = signal<AdminUserDTO | null>(null);
  readonly revealReason = signal('');
  readonly revealingPii = signal(false);
  readonly revealError = signal<string | null>(null);
  readonly revealedPii = signal<AdminRevealPiiResponseDTO | null>(null);

  private listRequest?: Subscription;
  private detailRequest?: Subscription;
  private revealRequest?: Subscription;

  ngOnInit(): void {
    this.load();
  }

  shortId(id: string): string {
    return id.length > 8 ? `${id.slice(0, 8)}…` : id;
  }

  copyUserId(id: string, event?: Event): void {
    event?.stopPropagation();
    if (typeof navigator !== 'undefined' && navigator.clipboard?.writeText) {
      void navigator.clipboard.writeText(id).then(() => {
        this.toast.success('Đã sao chép User ID.');
      });
    }
  }

  openDetail(user: AdminUserDTO): void {
    this.detailRequest?.unsubscribe();
    this.detail.set(user);
    this.detailLoading.set(true);
    this.detailError.set(null);
    this.detailRequest = this.service
      .getUserDetail(user.id)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (fresh) => {
          if (this.detail()?.id === fresh.id) {
            this.detail.set(fresh);
          }
          this.users.update((rows) => rows.map((r) => (r.id === fresh.id ? fresh : r)));
          this.detailLoading.set(false);
        },
        error: () => {
          this.detailLoading.set(false);
          this.detailError.set('Không đồng bộ được dữ liệu mới nhất; đang hiển thị bản lưu gần nhất.');
        },
      });
  }

  closeDetail(): void {
    this.detailRequest?.unsubscribe();
    this.detail.set(null);
    this.detailLoading.set(false);
    this.detailError.set(null);
  }

  search$(): void {
    this.page.set(0);
    this.load();
  }

  goTo(page: number): void {
    this.page.set(Math.max(0, page));
    this.load();
  }

  load(): void {
    this.listRequest?.unsubscribe();
    this.loading.set(true);
    this.error.set(null);
    const lock = this.lockFilter();
    this.listRequest = this.service
      .listUsers({
        search: this.search(),
        tier: this.tier(),
        is_locked: lock === 'ALL' ? undefined : lock === 'LOCKED',
        limit: this.pageSize,
        offset: this.page() * this.pageSize,
      })
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (res) => {
          this.users.set(res.items);
          this.total.set(res.total);
          this.loading.set(false);
        },
        error: (err: HttpErrorResponse) => {
          this.error.set(this.messageOf(err));
          this.loading.set(false);
        },
      });
  }

  dialogTitle(): string {
    const a = this.action();
    return a === 'LOCK' ? 'Khóa / mở khóa tài khoản' : a === 'TIER' ? 'Đổi gói người dùng' : 'Điều chỉnh hạn ngạch AI';
  }

  open(user: AdminUserDTO, action: UserAction): void {
    this.selected.set(user);
    this.action.set(action);
    this.reason.set('');
    this.dialogError.set(null);
    this.resetUsed.set(false);
    this.newTier.set(user.tier === 'PREMIUM' ? 'FREE' : 'PREMIUM');
    this.monthlyLimit.set(user.quota?.monthly_limit ?? 30);
  }

  close(): void {
    this.selected.set(null);
  }

  openRevealPii(user: AdminUserDTO): void {
    this.revealRequest?.unsubscribe();
    this.revealTarget.set(user);
    this.revealReason.set('');
    this.revealError.set(null);
    this.revealedPii.set(null);
    this.revealingPii.set(false);
  }

  closeRevealPii(): void {
    this.revealRequest?.unsubscribe();
    this.revealTarget.set(null);
    this.revealReason.set('');
    this.revealError.set(null);
    this.revealedPii.set(null);
    this.revealingPii.set(false);
  }

  submitRevealPii(): void {
    const target = this.revealTarget();
    const reason = this.revealReason().trim();
    if (!target || this.revealingPii() || reason.length < 5) {
      return;
    }
    this.revealingPii.set(true);
    this.revealError.set(null);
    this.revealRequest = this.service
      .revealPii(target.id, { reason })
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (res) => {
          this.revealedPii.set(res);
          this.revealingPii.set(false);
        },
        error: (err: HttpErrorResponse) => {
          this.revealingPii.set(false);
          this.revealError.set(this.messageOf(err));
        },
      });
  }

  submit(): void {
    const user = this.selected();
    if (!user || this.saving() || this.reason().trim().length < 3) {
      return;
    }
    const reason = this.reason().trim();
    let request$: Observable<AdminUserDTO>;
    switch (this.action()) {
      case 'LOCK':
        request$ = this.service.setLock(user.id, { is_locked: !user.is_locked, reason });
        break;
      case 'TIER':
        request$ = this.service.changeTier(user.id, {
          tier: this.newTier(),
          duration_days: this.durationDays(),
          reason,
        });
        break;
      default:
        request$ = this.service.updateQuota(user.id, {
          monthly_limit: this.monthlyLimit(),
          reset_used_calls: this.resetUsed(),
          reason,
        });
    }
    this.saving.set(true);
    this.dialogError.set(null);
    request$.pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
      next: (updated) => {
        if (this.detail()?.id === updated.id) this.detail.set(updated);
        this.users.update((rows) => rows.map((r) => (r.id === updated.id ? updated : r)));
        this.saving.set(false);
        this.close();
        if (this.tier() !== 'ALL' || this.lockFilter() !== 'ALL') this.load();
        this.toast.success('Đã cập nhật người dùng.');
      },
      error: (err: HttpErrorResponse) => {
        this.saving.set(false);
        this.dialogError.set(this.messageOf(err));
      },
    });
  }

  private messageOf(err: HttpErrorResponse): string {
    const detail: unknown = err.error?.detail;
    return typeof detail === 'string' ? detail : 'Không thể thực hiện thao tác. Vui lòng thử lại.';
  }
}
