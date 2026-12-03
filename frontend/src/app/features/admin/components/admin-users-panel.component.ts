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
import { Observable } from 'rxjs';
import { ButtonModule } from 'primeng/button';
import { DialogModule } from 'primeng/dialog';
import { InputNumberModule } from 'primeng/inputnumber';
import { InputTextModule } from 'primeng/inputtext';
import { SelectModule } from 'primeng/select';
import { TableModule } from 'primeng/table';
import { TagModule } from 'primeng/tag';
import { AppToastService } from '../../../core/services/app-toast.service';
import { AdminUserDTO, AdminUsersService } from '../services/admin-users.service';

type UserAction = 'LOCK' | 'TIER' | 'QUOTA';

@Component({
  selector: 'app-admin-users-panel',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    DatePipe,
    FormsModule,
    ButtonModule,
    DialogModule,
    InputNumberModule,
    InputTextModule,
    SelectModule,
    TableModule,
    TagModule,
  ],
  template: `
    <section class="space-y-4" data-testid="admin-users-panel">
      <header>
        <h2 class="text-base font-semibold">Quản lý người dùng &amp; hạn ngạch AI (UC-26)</h2>
        <p class="text-sm text-[var(--muted-foreground)]">
          Khóa/mở khóa tài khoản, đổi gói và điều chỉnh hạn ngạch. Mọi thao tác đều ghi nhật ký.
        </p>
      </header>

      <div class="flex flex-wrap gap-2">
        <input
          pInputText
          type="text"
          placeholder="Tìm theo email hoặc tên"
          [ngModel]="search()"
          (ngModelChange)="search.set($event)"
          (keyup.enter)="search$()"
          data-testid="admin-users-search"
        />
        <p-select
          [options]="tierOptions"
          optionLabel="label"
          optionValue="value"
          [ngModel]="tier()"
          (ngModelChange)="tier.set($event); search$()"
          data-testid="admin-users-tier-filter"
        />
        <p-select
          [options]="lockOptions"
          optionLabel="label"
          optionValue="value"
          [ngModel]="lockFilter()"
          (ngModelChange)="lockFilter.set($event); search$()"
          ariaLabel="Lọc theo trạng thái tài khoản"
          data-testid="admin-users-lock-filter"
        />
        <p-button label="Tìm" (onClick)="search$()" data-testid="admin-users-refresh" />
      </div>

      @if (error()) {
        <p class="text-sm text-[var(--destructive)]" role="alert" data-testid="admin-users-error">
          {{ error() }}
        </p>
      }

      <p-table [value]="users()" [loading]="loading()" dataKey="id">
        <ng-template #header>
          <tr>
            <th>Email</th>
            <th>Gói</th>
            <th>Hạn ngạch</th>
            <th>Roadmap ACTIVE</th>
            <th>Trạng thái</th>
            <th>Tham gia</th>
            <th></th>
          </tr>
        </ng-template>
        <ng-template #body let-u>
          <tr [attr.data-testid]="'admin-user-row-' + u.id">
            <td>
              {{ u.email }}<br /><small class="text-[var(--muted-foreground)]">{{ u.full_name }}</small>
            </td>
            <td><p-tag [value]="u.tier" [severity]="u.tier === 'PREMIUM' ? 'success' : 'secondary'" /></td>
            <td>
              @if (u.quota) {
                {{ u.quota.used_calls }} / {{ u.quota.monthly_limit }}
              } @else {
                —
              }
            </td>
            <td [attr.data-testid]="'admin-user-roadmaps-' + u.id">{{ u.active_roadmaps }}</td>
            <td>
              <p-tag
                [value]="u.is_locked ? 'Đã khóa' : 'Hoạt động'"
                [severity]="u.is_locked ? 'danger' : 'success'"
              />
            </td>
            <td>{{ u.created_at | date: 'dd/MM/yyyy' }}</td>
            <td class="whitespace-nowrap">
              @if (u.role !== 'ADMIN') {
                <p-button size="small" [text]="true" [label]="u.is_locked ? 'Mở khóa' : 'Khóa'" (onClick)="open(u, 'LOCK')" [attr.data-testid]="'admin-user-lock-' + u.id" />
                <p-button size="small" [text]="true" label="Đổi gói" (onClick)="open(u, 'TIER')" />
                <p-button size="small" [text]="true" label="Hạn ngạch" (onClick)="open(u, 'QUOTA')" />
              }
            </td>
          </tr>
        </ng-template>
        <ng-template #emptymessage>
          <tr><td colspan="7">Không có người dùng phù hợp.</td></tr>
        </ng-template>
      </p-table>

      <nav class="flex items-center justify-between text-sm" aria-label="Phân trang người dùng">
        <span data-testid="admin-users-range">{{ rangeLabel() }}</span>
        <span class="flex gap-2">
          <p-button
            size="small"
            [outlined]="true"
            label="Trước"
            [disabled]="page() === 0 || loading()"
            (onClick)="goTo(page() - 1)"
            data-testid="admin-users-prev"
          />
          <p-button
            size="small"
            [outlined]="true"
            label="Sau"
            [disabled]="(page() + 1) * pageSize >= total() || loading()"
            (onClick)="goTo(page() + 1)"
            data-testid="admin-users-next"
          />
        </span>
      </nav>

      <p-dialog
        [visible]="selected() !== null"
        (visibleChange)="!$event && close()"
        [modal]="true"
        [header]="dialogTitle()"
        [style]="{ width: '28rem' }"
      >
        @if (selected(); as u) {
          <div class="space-y-3">
            <p class="text-sm">{{ u.email }}</p>
            @if (action() === 'TIER') {
              <p-select
                [options]="tierChoices"
                optionLabel="label"
                optionValue="value"
                [ngModel]="newTier()"
                (ngModelChange)="newTier.set($event)"
                data-testid="admin-users-new-tier"
              />
              @if (newTier() === 'PREMIUM') {
                <p-inputnumber [ngModel]="durationDays()" (ngModelChange)="durationDays.set($event)" [min]="1" [max]="366" suffix=" ngày" />
              }
            }
            @if (action() === 'QUOTA') {
              <p-inputnumber [ngModel]="monthlyLimit()" (ngModelChange)="monthlyLimit.set($event)" [min]="1" [max]="1000" suffix=" lượt/tháng" data-testid="admin-users-quota-limit" />
              <label class="flex items-center gap-2 text-sm">
                <input type="checkbox" [ngModel]="resetUsed()" (ngModelChange)="resetUsed.set($event)" />
                Đặt lại số lượt đã dùng
              </label>
            }
            <input
              pInputText
              class="w-full"
              type="text"
              placeholder="Lý do (bắt buộc, tối thiểu 3 ký tự)"
              [ngModel]="reason()"
              (ngModelChange)="reason.set($event)"
              data-testid="admin-users-reason"
            />
            @if (dialogError()) {
              <p class="text-sm text-[var(--destructive)]" role="alert">{{ dialogError() }}</p>
            }
          </div>
        }
        <ng-template #footer>
          <p-button label="Hủy" [text]="true" (onClick)="close()" />
          <p-button label="Xác nhận" [disabled]="reason().trim().length < 3 || saving()" [loading]="saving()" (onClick)="submit()" data-testid="admin-users-confirm" />
        </ng-template>
      </p-dialog>
    </section>
  `,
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

  readonly selected = signal<AdminUserDTO | null>(null);
  readonly action = signal<UserAction>('LOCK');
  readonly reason = signal('');
  readonly newTier = signal<'FREE' | 'PREMIUM'>('PREMIUM');
  readonly durationDays = signal(30);
  readonly monthlyLimit = signal(30);
  readonly resetUsed = signal(false);
  readonly saving = signal(false);
  readonly dialogError = signal<string | null>(null);

  ngOnInit(): void {
    this.load();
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
    this.loading.set(true);
    this.error.set(null);
    const lock = this.lockFilter();
    this.service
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

  submit(): void {
    const user = this.selected();
    if (!user || this.reason().trim().length < 3) {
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
        this.users.update((rows) => rows.map((r) => (r.id === updated.id ? updated : r)));
        this.saving.set(false);
        this.close();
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
