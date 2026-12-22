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
import { AppToastService } from '../../../core/services/app-toast.service';
import { PageHeaderComponent } from '../../../shared/ui/page-header/page-header.component';
import {
  AdminRevealPiiResponseDTO,
  AdminUserDTO,
  AdminUsersService,
} from '../services/admin-users.service';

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
  styleUrls: ['./admin-page.scss', './admin-users-panel.component.scss'],
  template: `
    <section class="admin-page" data-testid="admin-users-panel">
      <div class="admin-head">
        <ff-page-header
          title="Người dùng"
          subtitle="Khóa/mở khóa tài khoản, đổi gói và điều chỉnh hạn ngạch. Mọi thao tác đều ghi nhật ký."
        >
          @if (!loading() || total() > 0) {
            <span ffPageHeaderActions class="admin-badge-pill ff-tabular" data-testid="admin-users-total-badge">
              {{ total().toLocaleString('vi-VN') }} tài khoản
            </span>
          }
        </ff-page-header>
      </div>

      <div class="admin-body">
        <div class="admin-card--muted">
          <div class="filters">
            <label>Tìm người dùng
              <input
                pInputText
                type="text"
                placeholder="Tìm theo email hoặc tên"
                [ngModel]="search()"
                (ngModelChange)="search.set($event)"
                (keyup.enter)="search$()"
                data-testid="admin-users-search"
              />
            </label>
            <label>Gói tài khoản
              <p-select
                ariaLabel="Lọc theo gói tài khoản"
                [options]="tierOptions"
                optionLabel="label"
                optionValue="value"
                [ngModel]="tier()"
                (ngModelChange)="tier.set($event); search$()"
                data-testid="admin-users-tier-filter"
              />
            </label>
            <label>Trạng thái
              <p-select
                [options]="lockOptions"
                optionLabel="label"
                optionValue="value"
                [ngModel]="lockFilter()"
                (ngModelChange)="lockFilter.set($event); search$()"
                ariaLabel="Lọc theo trạng thái tài khoản"
                data-testid="admin-users-lock-filter"
              />
            </label>
            <p-button label="Tìm" [rounded]="true" (onClick)="search$()" data-testid="admin-users-refresh" />
          </div>
        </div>

        @if (error()) {
          <p
            class="p-4 rounded-2xl border border-[var(--error)] bg-[var(--error-soft)] text-sm text-[var(--on-surface)]"
            role="alert"
            data-testid="admin-users-error"
          >
            {{ error() }}
          </p>
        }

        <div class="admin-table-card">
          <div class="users-table-wrap">
            <p-table [value]="users()" [loading]="loading()" dataKey="id">
              <ng-template #header>
                <tr class="column-headings">
                  <th>Tài khoản</th>
                  <th>ID</th>
                  <th>Vai trò</th>
                  <th>Gói</th>
                  <th>Hạn ngạch AI</th>
                  <th>Lộ trình</th>
                  <th>Trạng thái</th>
                </tr>
              </ng-template>
              <ng-template #body let-u>
                <tr class="user-row" [attr.data-testid]="'admin-user-row-' + u.id">
                  <td>
                    <button type="button" class="account-link" (click)="openDetail(u)" aria-haspopup="dialog">
                      <strong>{{ u.full_name || u.email }}</strong>
                      <span>{{ u.email }}</span>
                    </button>
                  </td>
                  <td data-label="ID">
                    <div class="inline-flex items-center gap-1.5">
                      <code class="text-xs font-mono text-[var(--on-surface-variant)]" [title]="u.id" [attr.data-testid]="'admin-user-id-' + u.id">
                        {{ shortId(u.id) }}
                      </code>
                      <button
                        type="button"
                        class="p-1 rounded-full hover:bg-[var(--surface-container-low)] text-[var(--on-surface-variant)] hover:text-[var(--on-surface)] transition-colors cursor-pointer"
                        [attr.aria-label]="'Sao chép ID của ' + u.email"
                        [attr.data-testid]="'admin-user-copy-id-' + u.id"
                        (click)="copyUserId(u.id, $event)"
                      >
                        <lucide-icon name="copy" [size]="14" aria-hidden="true"></lucide-icon>
                      </button>
                    </div>
                  </td>
                  <td data-label="Vai trò">
                    <p-tag
                      [value]="u.role"
                      [severity]="u.role === 'ADMIN' ? 'info' : 'secondary'"
                      [attr.data-testid]="'admin-user-role-' + u.id"
                    />
                  </td>
                  <td data-label="Gói" class="font-medium">{{ u.tier }}</td>
                  <td data-label="Hạn ngạch AI" class="ff-tabular text-sm" [attr.data-testid]="'admin-user-quota-' + u.id">
                    {{ u.quota ? u.quota.used_calls + ' / ' + u.quota.monthly_limit : '—' }}
                  </td>
                  <td data-label="Lộ trình" class="ff-tabular text-sm" [attr.data-testid]="'admin-user-roadmaps-cell-' + u.id">
                    {{ u.active_roadmaps }}
                  </td>
                  <td data-label="Trạng thái">
                    <p-tag [value]="u.is_locked ? 'Đã khóa' : 'Hoạt động'" [severity]="u.is_locked ? 'danger' : 'success'" />
                  </td>
                </tr>
              </ng-template>
              <ng-template #emptymessage>
                <tr>
                  <td colspan="7" class="text-center py-8 text-sm text-[var(--on-surface-variant)]">
                    Không có người dùng phù hợp.
                  </td>
                </tr>
              </ng-template>
            </p-table>
          </div>

          <nav class="admin-table-footer" aria-label="Phân trang người dùng">
            <span class="ff-tabular" data-testid="admin-users-range">{{ rangeLabel() }}</span>
            <span class="flex items-center gap-2">
              <p-button
                size="small"
                [rounded]="true"
                [outlined]="true"
                label="Trước"
                [disabled]="page() === 0 || loading()"
                (onClick)="goTo(page() - 1)"
                data-testid="admin-users-prev"
              />
              <p-button
                size="small"
                [rounded]="true"
                [outlined]="true"
                label="Sau"
                [disabled]="(page() + 1) * pageSize >= total() || loading()"
                (onClick)="goTo(page() + 1)"
                data-testid="admin-users-next"
              />
            </span>
          </nav>
        </div>
      </div>

      <p-drawer
        ariaCloseLabel="Đóng chi tiết tài khoản"
        position="right"
        header="Chi tiết tài khoản"
        [visible]="detail() !== null"
        (visibleChange)="!$event && closeDetail()"
        [style]="{width: 'min(28rem, 100vw)'}"
      >
        @if (detail(); as u) {
          <div class="p-4 rounded-2xl border border-[var(--outline-variant)] bg-[var(--surface-container-low)] space-y-1">
            <div class="flex items-start justify-between gap-2">
              <h2 class="text-lg font-semibold text-[var(--on-surface)] tracking-tight">{{ u.full_name || u.email }}</h2>
              <p-tag [value]="u.is_locked ? 'Đã khóa' : 'Hoạt động'" [severity]="u.is_locked ? 'danger' : 'success'" />
            </div>
            <p class="text-sm text-[var(--on-surface-variant)] break-all">{{ u.email }}</p>
            @if (detailLoading()) {
              <p class="text-xs text-[var(--on-surface-variant)] pt-1" role="status" data-testid="admin-user-detail-loading">
                Đang đồng bộ thông tin mới nhất…
              </p>
            }
            @if (detailError(); as derr) {
              <p class="text-xs text-[var(--error)] pt-1" role="alert" data-testid="admin-user-detail-error">
                {{ derr }}
              </p>
            }
          </div>

          <dl class="detail-list">
            <dt>User ID</dt>
            <dd class="flex items-center gap-1.5 justify-end">
              <code class="text-xs font-mono break-all text-[var(--on-surface)]" data-testid="admin-user-detail-id">{{ u.id }}</code>
              <button
                type="button"
                class="p-1 rounded-full hover:bg-[var(--surface-container-low)] text-[var(--on-surface-variant)] hover:text-[var(--on-surface)] transition-colors cursor-pointer shrink-0"
                aria-label="Sao chép User ID"
                data-testid="admin-user-detail-copy-id"
                (click)="copyUserId(u.id, $event)"
              >
                <lucide-icon name="copy" [size]="14" aria-hidden="true"></lucide-icon>
              </button>
            </dd>
            <dt>Vai trò</dt><dd class="font-medium text-right" data-testid="admin-user-detail-role">{{ u.role }}</dd>
            <dt>Gói tài khoản</dt><dd class="font-medium text-right">{{ u.tier }}</dd>
            <dt>Trạng thái</dt><dd class="font-medium text-right">{{ u.is_locked ? 'Đã khóa' : 'Hoạt động' }}</dd>
            <dt>Hạn ngạch đã dùng</dt><dd class="ff-tabular text-right" data-testid="admin-user-detail-quota">{{ u.quota ? u.quota.used_calls + ' / ' + u.quota.monthly_limit : '—' }}</dd>
            <dt>Lộ trình đang học</dt><dd class="ff-tabular text-right" [attr.data-testid]="'admin-user-roadmaps-' + u.id">{{ u.active_roadmaps }}</dd>
            <dt>Ngày tham gia</dt><dd class="ff-tabular text-right">{{ u.created_at | date: 'dd/MM/yyyy' }}</dd>
          </dl>

          <div class="flex flex-wrap gap-2 pt-2">
            <p-button
              label="Xem PII"
              size="small"
              [rounded]="true"
              [outlined]="true"
              (onClick)="openRevealPii(u)"
              data-testid="admin-user-detail-reveal-pii"
            />
            @if (u.role !== 'ADMIN') {
              <p-button label="Đổi gói" size="small" [rounded]="true" (onClick)="open(u, 'TIER')" />
              <p-button label="Hạn ngạch" size="small" [rounded]="true" [outlined]="true" (onClick)="open(u, 'QUOTA')" />
              <p-button [label]="u.is_locked ? 'Mở khóa' : 'Khóa'" size="small" [rounded]="true" [text]="true" (onClick)="open(u, 'LOCK')" />
            }
          </div>
        }
      </p-drawer>

      <p-dialog
        [visible]="revealTarget() !== null"
        (visibleChange)="!$event && closeRevealPii()"
        [modal]="true"
        [closable]="!revealingPii()"
        [closeOnEscape]="!revealingPii()"
        header="Xem thông tin định danh cá nhân (PII)"
        [style]="{ width: '28rem', maxWidth: '94vw' }"
        data-testid="admin-reveal-pii-dialog"
      >
        @if (revealTarget(); as target) {
          <div class="space-y-4">
            <div class="p-3 rounded-xl border border-amber-500/40 bg-amber-500/10 text-xs text-[var(--on-surface)]">
              <strong>Lưu ý kiểm toán:</strong> Thao tác xem PII đầy đủ sẽ được ghi lại vào nhật ký
              kiểm toán cùng lý do bạn cung cấp. Dữ liệu sẽ tự động bị xóa khỏi hộp thoại khi đóng.
            </div>

            @if (!revealedPii()) {
              <div class="space-y-2">
                <label class="block text-xs font-medium text-[var(--on-surface)]" for="admin-reveal-pii-reason">
                  Lý do truy cập (bắt buộc, tối thiểu 5 ký tự)
                </label>
                <input
                  id="admin-reveal-pii-reason"
                  pInputText
                  class="w-full"
                  type="text"
                  placeholder="Ví dụ: Hỗ trợ đối soát giao dịch theo ticket #1234"
                  [ngModel]="revealReason()"
                  (ngModelChange)="revealReason.set($event)"
                  data-testid="admin-reveal-pii-reason"
                />
              </div>
            } @else {
              @if (revealedPii(); as pii) {
                <dl class="p-3.5 rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-low)] space-y-2 text-sm" data-testid="admin-reveal-pii-result">
                  <div>
                    <dt class="text-xs text-[var(--on-surface-variant)]">Họ và tên đầy đủ</dt>
                    <dd class="font-medium text-[var(--on-surface)]" data-testid="admin-reveal-pii-name">{{ pii.full_name }}</dd>
                  </div>
                  <div>
                    <dt class="text-xs text-[var(--on-surface-variant)]">Email đầy đủ</dt>
                    <dd class="text-[var(--on-surface)] break-all" data-testid="admin-reveal-pii-email">{{ pii.email }}</dd>
                  </div>
                  <div>
                    <dt class="text-xs text-[var(--on-surface-variant)]">Thời điểm ghi nhận</dt>
                    <dd class="text-xs ff-tabular text-[var(--on-surface-variant)]">{{ pii.revealed_at | date: 'dd/MM/yyyy HH:mm:ss' }}</dd>
                  </div>
                </dl>
              }
            }

            @if (revealError()) {
              <p
                class="p-3 rounded-xl border border-[var(--error)] bg-[var(--error-soft)] text-sm text-[var(--on-surface)]"
                role="alert"
                data-testid="admin-reveal-pii-error"
              >
                {{ revealError() }}
              </p>
            }
          </div>
        }
        <ng-template #footer>
          <p-button
            [label]="revealedPii() ? 'Đóng & xóa khỏi màn hình' : 'Hủy'"
            size="small"
            [rounded]="true"
            [disabled]="revealingPii()"
            [text]="true"
            (onClick)="closeRevealPii()"
            data-testid="admin-reveal-pii-close"
          />
          @if (!revealedPii()) {
            <p-button
              label="Xác nhận xem PII"
              size="small"
              [rounded]="true"
              [disabled]="revealReason().trim().length < 5 || revealingPii()"
              [loading]="revealingPii()"
              (onClick)="submitRevealPii()"
              data-testid="admin-reveal-pii-submit"
            />
          }
        </ng-template>
      </p-dialog>

      <p-dialog
        [visible]="selected() !== null"
        (visibleChange)="!$event && close()"
        [modal]="true"
        [closable]="!saving()" [closeOnEscape]="!saving()"
        [header]="dialogTitle()"
        [style]="{ width: '28rem', maxWidth: '94vw' }"
      >
        @if (selected(); as u) {
          <div class="space-y-4">
            <div class="px-3.5 py-2.5 rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-low)]">
              <p class="text-sm font-medium text-[var(--on-surface)] break-all">{{ u.email }}</p>
            </div>
            @if (action() === 'TIER') {
              <div class="space-y-3">
                <p-select
                  [options]="tierChoices"
                  optionLabel="label"
                  optionValue="value"
                  styleClass="w-full"
                  [ngModel]="newTier()"
                  (ngModelChange)="newTier.set($event)"
                  data-testid="admin-users-new-tier"
                />
                @if (newTier() === 'PREMIUM') {
                  <p-inputnumber
                    styleClass="w-full"
                    [ngModel]="durationDays()"
                    (ngModelChange)="durationDays.set($event)"
                    [min]="1"
                    [max]="366"
                    suffix=" ngày"
                  />
                }
              </div>
            }
            @if (action() === 'QUOTA') {
              <div class="space-y-3">
                <p-inputnumber
                  styleClass="w-full"
                  [ngModel]="monthlyLimit()"
                  (ngModelChange)="monthlyLimit.set($event)"
                  [min]="1"
                  [max]="1000"
                  suffix=" lượt/tháng"
                  data-testid="admin-users-quota-limit"
                />
                <label class="flex items-center gap-2 text-sm text-[var(--on-surface)] cursor-pointer">
                  <input type="checkbox" [ngModel]="resetUsed()" (ngModelChange)="resetUsed.set($event)" />
                  Đặt lại số lượt đã dùng
                </label>
              </div>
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
              <p
                class="p-3 rounded-xl border border-[var(--error)] bg-[var(--error-soft)] text-sm text-[var(--on-surface)]"
                role="alert"
              >
                {{ dialogError() }}
              </p>
            }
          </div>
        }
        <ng-template #footer>
          <p-button label="Hủy" size="small" [rounded]="true" [disabled]="saving()" [text]="true" (onClick)="close()" />
          <p-button
            label="Xác nhận"
            size="small"
            [rounded]="true"
            [disabled]="reason().trim().length < 3 || saving()"
            [loading]="saving()"
            (onClick)="submit()"
            data-testid="admin-users-confirm"
          />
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
