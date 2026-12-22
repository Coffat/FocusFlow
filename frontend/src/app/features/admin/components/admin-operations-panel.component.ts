import { AdminOutboxDialogComponent } from './admin-outbox-dialog.component';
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
import { RouterLink } from '@angular/router';
import { Subscription } from 'rxjs';
import { FormsModule } from '@angular/forms';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ButtonModule } from 'primeng/button';
import { ChartModule } from 'primeng/chart';
import { SelectModule } from 'primeng/select';
import { TagModule } from 'primeng/tag';
import { PageHeaderComponent } from '../../../shared/ui/page-header/page-header.component';
import {
  AdminDashboardService,
  AdminOperationsDashboardDTO,
} from '../services/admin-dashboard.service';

interface MetricCard {
  readonly id: string;
  readonly label: string;
  readonly value: string;
  readonly hint?: string;
  readonly status?: 'ok' | 'error' | 'warn';
}

function detectCanvas2DSupport(): boolean {
  if (typeof document === 'undefined' || typeof HTMLCanvasElement === 'undefined') {
    return false;
  }
  try {
    const canvas = document.createElement('canvas');
    return typeof canvas.getContext === 'function' && canvas.getContext('2d') !== null;
  } catch {
    return false;
  }
}

@Component({
  selector: 'app-admin-operations-panel',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [AdminOutboxDialogComponent, DatePipe, RouterLink, FormsModule, ButtonModule, ChartModule, SelectModule, TagModule, PageHeaderComponent],
  styleUrl: './admin-page.scss',
  template: `
    <section class="admin-page" data-testid="admin-operations-panel" aria-labelledby="admin-ops-title">
      <div class="admin-head">
        <ff-page-header title="Tổng quan vận hành" headingId="admin-ops-title">
          <span ffPageHeaderMeta>
            @if (data(); as overview) {
              Cập nhật lúc {{ overview.generated_at | date: 'HH:mm, dd/MM/yyyy' }}
            } @else {
              Theo dõi người học, tiêu thụ AI, doanh thu và sức khỏe hạ tầng theo thời gian thực.
            }
          </span>
          <div ffPageHeaderActions class="flex flex-wrap items-center gap-2">
            <p-select
              [options]="windowOptions"
              optionLabel="label"
              optionValue="value"
              size="small"
              [ngModel]="windowDays()"
              (ngModelChange)="windowDays.set($event); load()"
              ariaLabel="Khoảng thời gian thống kê AI"
              data-testid="admin-ops-window"
            />
            <p-button
              label="Làm mới"
              size="small"
              [rounded]="true"
              [loading]="loading()"
              (onClick)="load()"
              data-testid="admin-ops-refresh"
            />
          </div>
        </ff-page-header>
      </div>

      <div class="admin-body">
        @if (error(); as err) {
          <p
            role="alert"
            class="p-4 rounded-2xl border border-[var(--error)] bg-[var(--error-soft)] text-sm text-[var(--on-surface)]"
            data-testid="admin-ops-error"
          >
            {{ err }}
          </p>
        } @else if (loading() && !data()) {
          <p class="admin-card text-sm text-[var(--on-surface-variant)]" data-testid="admin-ops-loading">
            Đang tải số liệu…
          </p>
        } @else if (data(); as overview) {
          <dl class="summary-grid overview-summary">
            <div class="!bg-[var(--primary-soft)] !border-[rgba(0,82,52,0.28)]">
              <dt class="font-medium text-[var(--primary)]">Người học</dt>
              <dd class="ff-tabular !text-[var(--primary)]">{{ overview.users.total_users.toLocaleString('vi-VN') }}</dd>
            </div>
            <div>
              <dt>Doanh thu tháng</dt>
              <dd class="ff-tabular">{{ overview.payments.revenue_month_vnd.toLocaleString('vi-VN') }} ₫</dd>
            </div>
            <div>
              <dt>Lượt gọi AI · {{ overview.ai_usage.window_days }} ngày</dt>
              <dd class="ff-tabular">{{ overview.ai_usage.total_calls.toLocaleString('vi-VN') }}</dd>
            </div>
          </dl>

          @if (hasDependencyAlert()) {
            <section class="attention" role="alert" data-testid="admin-ops-health-alert">
              <div>
                <h2 class="text-sm text-[var(--on-surface)]">Cảnh báo hạ tầng</h2>
                <p class="text-sm text-[var(--on-surface-variant)] mt-0.5">{{ dependencyAlertMessage() }}</p>
              </div>
              @if (overview.health.outbox.failed_count > 0) {
                <button class="admin-action admin-action--secondary" (click)="outboxOpen.set(true)">Xem lỗi Outbox</button>
              }
            </section>
          }

          @if ((overview.ai_usage.unread_error_calls ?? overview.ai_usage.error_calls) > 0) {
            <section class="attention">
              <div>
                <h2 class="text-sm text-[var(--on-surface)]">Cần chú ý</h2>
                <p class="text-sm text-[var(--on-surface-variant)] mt-0.5">
                  {{ overview.ai_usage.unread_error_calls ?? overview.ai_usage.error_calls }} lượt gọi AI gặp lỗi chưa xem trong {{ overview.ai_usage.window_days }} ngày.
                </p>
              </div>
              <a class="admin-action" routerLink="/admin/telemetry" [queryParams]="{days: overview.ai_usage.window_days, review_before: overview.generated_at}">Xem thống kê AI →</a>
            </section>
          }

          <!-- Trend Charts (PrimeNG Chart.js) -->
          <section class="space-y-3" aria-labelledby="admin-ops-charts-heading" data-testid="admin-ops-charts">
            <div class="flex items-center justify-between gap-2">
              <h2 id="admin-ops-charts-heading" class="text-base font-semibold text-[var(--on-surface)]">
                Biểu đồ xu hướng ({{ overview.ai_usage.window_days }} ngày)
              </h2>
            </div>
            <div class="grid grid-cols-1 lg:grid-cols-2 gap-5">
              <article class="admin-card space-y-3" data-testid="admin-chart-ai-daily">
                <div class="flex items-center justify-between gap-2">
                  <h3 class="text-sm font-semibold text-[var(--on-surface)]">Lượt gọi AI &amp; lỗi theo ngày</h3>
                  <span class="admin-badge-pill ff-tabular">{{ overview.series.ai_daily.length }} ngày</span>
                </div>
                @if (overview.series.ai_daily.length === 0) {
                  <p class="text-xs text-[var(--on-surface-variant)] py-8 text-center rounded-xl bg-[var(--surface-container-low)]" data-testid="admin-chart-ai-empty">
                    Chưa có dữ liệu gọi AI theo ngày trong khoảng thời gian này.
                  </p>
                } @else if (chartsSupported()) {
                  <p-chart type="bar" [data]="aiDailyChartData()" [options]="barChartOptions" height="220px" />
                } @else {
                  <p class="text-xs text-[var(--on-surface-variant)] py-4">
                    Tổng {{ overview.ai_usage.total_calls }} lượt gọi ({{ overview.ai_usage.error_calls }} lỗi).
                  </p>
                }
              </article>

              <article class="admin-card space-y-3" data-testid="admin-chart-revenue-daily">
                <div class="flex items-center justify-between gap-2">
                  <h3 class="text-sm font-semibold text-[var(--on-surface)]">Doanh thu theo ngày (VND)</h3>
                  <span class="admin-badge-pill ff-tabular">{{ overview.series.revenue_daily.length }} ngày</span>
                </div>
                @if (overview.series.revenue_daily.length === 0) {
                  <p class="text-xs text-[var(--on-surface-variant)] py-8 text-center rounded-xl bg-[var(--surface-container-low)]" data-testid="admin-chart-revenue-empty">
                    Chưa có giao dịch PAID trong khoảng thời gian này.
                  </p>
                } @else if (chartsSupported()) {
                  <p-chart type="bar" [data]="revenueDailyChartData()" [options]="revenueChartOptions" height="220px" />
                } @else {
                  <p class="text-xs text-[var(--on-surface-variant)] py-4">
                    Doanh thu tháng: {{ overview.payments.revenue_month_vnd.toLocaleString('vi-VN') }} ₫.
                  </p>
                }
              </article>

              <article class="admin-card space-y-3" data-testid="admin-chart-user-tiers">
                <div class="flex items-center justify-between gap-2">
                  <h3 class="text-sm font-semibold text-[var(--on-surface)]">Phân bố gói người học</h3>
                  <span class="admin-badge-pill ff-tabular">{{ overview.users.total_users }} tài khoản</span>
                </div>
                @if (overview.users.total_users === 0) {
                  <p class="text-xs text-[var(--on-surface-variant)] py-8 text-center rounded-xl bg-[var(--surface-container-low)]" data-testid="admin-chart-tiers-empty">
                    Chưa có tài khoản người học nào.
                  </p>
                } @else if (chartsSupported()) {
                  <p-chart type="doughnut" [data]="userTierChartData()" [options]="doughnutChartOptions" height="220px" />
                } @else {
                  <p class="text-xs text-[var(--on-surface-variant)] py-4">
                    Miễn phí: {{ overview.users.free_users }} · Premium: {{ overview.users.premium_users }} · Đã khóa: {{ overview.users.locked_users }}.
                  </p>
                }
              </article>

              <article class="admin-card space-y-3" data-testid="admin-chart-users-daily">
                <div class="flex items-center justify-between gap-2">
                  <h3 class="text-sm font-semibold text-[var(--on-surface)]">Người học đăng ký mới theo ngày</h3>
                  <span class="admin-badge-pill ff-tabular">{{ overview.series.users_daily.length }} ngày</span>
                </div>
                @if (overview.series.users_daily.length === 0) {
                  <p class="text-xs text-[var(--on-surface-variant)] py-8 text-center rounded-xl bg-[var(--surface-container-low)]" data-testid="admin-chart-users-empty">
                    Chưa có lượt đăng ký mới trong khoảng thời gian này.
                  </p>
                } @else if (chartsSupported()) {
                  <p-chart type="line" [data]="usersDailyChartData()" [options]="lineChartOptions" height="220px" />
                } @else {
                  <p class="text-xs text-[var(--on-surface-variant)] py-4">
                    Có {{ overview.series.users_daily.length }} ngày phát sinh đăng ký mới.
                  </p>
                }
              </article>
            </div>
          </section>

          <div class="operation-ledger">
            @for (group of groups(); track group.title) {
              <section class="admin-card">
                <h2>{{ group.title }}</h2>
                <dl>
                  @for (m of group.cards; track m.id) {
                    <div class="ledger-row" [attr.data-testid]="'admin-ops-' + m.id">
                      <dt>{{ m.label }}</dt>
                      <dd class="flex items-center gap-2 ff-tabular">
                        @if (m.status) {
                          <p-tag
                            [value]="m.value"
                            [severity]="m.status === 'ok' ? 'success' : m.status === 'warn' ? 'warn' : 'danger'"
                          />
                        } @else {
                          {{ m.value }}
                        }
                        @if (m.id === 'health-outbox' && overview.health.outbox.failed_count > 0) {
                          <button class="underline text-xs font-sans" (click)="outboxOpen.set(true)">Xem lỗi</button>
                        }
                      </dd>
                      @if (m.hint) { <small>{{ m.hint }}</small> }
                    </div>
                  }
                </dl>
              </section>
            }
          </div>

          <p class="text-xs text-[var(--on-surface-variant)] leading-relaxed" data-testid="admin-ops-note">
            Uptime là thời gian chạy của tiến trình API hiện tại, không phải SLA nền tảng. Lượt bị giới
            hạn quota không tính vào lỗi. Doanh thu tính theo các giao dịch PAID.
          </p>
        }
      </div>
      @if (outboxOpen()) {
        <app-admin-outbox-dialog (closed)="outboxOpen.set(false)" (unreadChanged)="outboxUnread.set($event)" />
      }
    </section>
  `,
})
export class AdminOperationsPanelComponent implements OnInit {
  private readonly service = inject(AdminDashboardService);
  private readonly destroyRef = inject(DestroyRef);

  readonly outboxOpen = signal(false);
  readonly outboxUnread = signal<number | null>(null);

  readonly chartsSupported = signal<boolean>(detectCanvas2DSupport());

  readonly windowOptions = [
    { label: '7 ngày', value: 7 },
    { label: '30 ngày', value: 30 },
    { label: '90 ngày', value: 90 },
  ];
  readonly windowDays = signal(30);
  readonly data = signal<AdminOperationsDashboardDTO | null>(null);
  readonly loading = signal(false);
  readonly error = signal<string | null>(null);

  readonly hasDependencyAlert = computed<boolean>(() => {
    const h = this.data()?.health;
    if (!h) return false;
    return h.database.status !== 'ok' || h.redis.status !== 'ok' || (this.outboxUnread() ?? h.outbox.failed_count) > 0;
  });

  readonly dependencyAlertMessage = computed<string>(() => {
    const h = this.data()?.health;
    if (!h) return '';
    const issues: string[] = [];
    if (h.database.status !== 'ok') issues.push('PostgreSQL đang gặp sự cố');
    if (h.redis.status !== 'ok') issues.push('Redis đang gặp sự cố');
    if ((this.outboxUnread() ?? h.outbox.failed_count) > 0) issues.push(`Outbox có ${this.outboxUnread() ?? h.outbox.failed_count} sự kiện lỗi chưa xem`);
    return issues.join(' · ');
  });

  readonly aiDailyChartData = computed(() => {
    const items = this.data()?.series.ai_daily ?? [];
    return {
      labels: items.map((d) => this.shortDate(d.date)),
      datasets: [
        {
          label: 'Thành công',
          data: items.map((d) => d.total_calls),
          backgroundColor: '#005234',
          borderRadius: 6,
        },
        {
          label: 'Lỗi',
          data: items.map((d) => d.error_calls),
          backgroundColor: '#ba1a1a',
          borderRadius: 6,
        },
      ],
    };
  });

  readonly revenueDailyChartData = computed(() => {
    const items = this.data()?.series.revenue_daily ?? [];
    return {
      labels: items.map((d) => this.shortDate(d.date)),
      datasets: [
        {
          label: 'Doanh thu (VND)',
          data: items.map((d) => d.revenue_vnd),
          backgroundColor: '#246b4a',
          borderRadius: 6,
        },
      ],
    };
  });

  readonly userTierChartData = computed(() => {
    const u = this.data()?.users;
    if (!u) {
      return { labels: [], datasets: [] };
    }
    return {
      labels: ['Miễn phí', 'Premium', 'Bị khóa'],
      datasets: [
        {
          data: [u.free_users, u.premium_users, u.locked_users],
          backgroundColor: ['#94a39c', '#005234', '#ba1a1a'],
          hoverOffset: 4,
        },
      ],
    };
  });

  readonly usersDailyChartData = computed(() => {
    const items = this.data()?.series.users_daily ?? [];
    return {
      labels: items.map((d) => this.shortDate(d.date)),
      datasets: [
        {
          label: 'Đăng ký mới',
          data: items.map((d) => d.new_users),
          borderColor: '#005234',
          backgroundColor: 'rgba(0, 82, 52, 0.12)',
          fill: true,
          tension: 0.3,
        },
      ],
    };
  });

  readonly barChartOptions = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: { legend: { position: 'bottom' as const } },
    scales: {
      y: { beginAtZero: true, ticks: { precision: 0 } },
    },
  };

  readonly revenueChartOptions = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: { legend: { position: 'bottom' as const } },
    scales: {
      y: { beginAtZero: true },
    },
  };

  readonly lineChartOptions = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: { legend: { position: 'bottom' as const } },
    scales: {
      y: { beginAtZero: true, ticks: { precision: 0 } },
    },
  };

  readonly doughnutChartOptions = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: { legend: { position: 'bottom' as const } },
  };

  readonly groups = computed<{ title: string; cards: MetricCard[] }[]>(() => {
    const d = this.data();
    if (!d) {
      return [];
    }
    const num = (n: number): string => n.toLocaleString('vi-VN');
    const pct = (r: number | null | undefined): string =>
      r === null || r === undefined ? '—' : `${(r * 100).toFixed(1)}%`;
    const ms = (v: number | null | undefined): string =>
      v === null || v === undefined ? '—' : `${Math.round(v)} ms`;
    const { users, ai_usage: ai, payments: p, health } = d;
    const outboxStatus: 'ok' | 'warn' | 'error' =
      health.outbox.failed_count > 0
        ? 'error'
        : health.outbox.pending_count > 0
          ? 'warn'
          : 'ok';
    const outboxHint =
      health.outbox.oldest_pending_age_seconds != null
        ? `Sự kiện chờ lâu nhất: ${this.formatAge(health.outbox.oldest_pending_age_seconds)}`
        : 'Không có sự kiện tồn đọng';

    return [
      {
        title: 'Người dùng & chuyển đổi',
        cards: [
          { id: 'users-total', label: 'Tổng người học', value: num(users.total_users) },
          { id: 'users-free', label: 'Gói miễn phí', value: num(users.free_users) },
          {
            id: 'users-premium',
            label: 'Gói Premium',
            value: num(users.premium_users),
            hint: `Tỷ lệ ${pct(users.premium_ratio)}`,
          },
          { id: 'users-locked', label: 'Đang bị khóa', value: num(users.locked_users) },
        ],
      },
      {
        title: `Tiêu thụ AI (${ai.window_days} ngày)`,
        cards: [
          { id: 'ai-calls', label: 'Số cuộc gọi AI', value: num(ai.total_calls) },
          {
            id: 'ai-tokens',
            label: 'Tokens (prompt / completion)',
            value: `${num(ai.prompt_tokens)} / ${num(ai.completion_tokens)}`,
          },
          {
            id: 'ai-latency',
            label: 'Độ trễ p50 / p95',
            value: `${ms(ai.latency_p50_ms)} / ${ms(ai.latency_p95_ms)}`,
          },
          {
            id: 'ai-cost',
            label: ai.cost_completeness_status === 'INCOMPLETE_LOWER_BOUND' ? 'Chi phí đã biết (chưa đầy đủ)' : 'Chi phí dự toán',
            value: `$${ai.estimated_cost_usd.toFixed(4)}`,
            hint: ai.cost_completeness_status === 'INCOMPLETE_LOWER_BOUND'
              ? `${ai.unpriced_calls ?? 0} lượt UNPRICED · ${ai.incomplete_cost_calls ?? 0} lượt thiếu dữ liệu chi phí; không phải miễn phí.`
              : 'Ước tính; hóa đơn gateway chưa đối soát.',
          },
        ],
      },
      {
        title: 'Sức khỏe hệ thống',
        cards: [
          {
            id: 'health-db',
            label: 'PostgreSQL',
            value: health.database.status === 'ok' ? 'Ổn định' : 'Lỗi kết nối',
            hint: health.database.latency_ms != null ? `Độ trễ ${ms(health.database.latency_ms)}` : undefined,
            status: health.database.status === 'ok' ? 'ok' : 'error',
          },
          {
            id: 'health-redis',
            label: 'Redis',
            value: health.redis.status === 'ok' ? 'Ổn định' : 'Lỗi kết nối',
            hint: health.redis.latency_ms != null ? `Độ trễ ${ms(health.redis.latency_ms)}` : undefined,
            status: health.redis.status === 'ok' ? 'ok' : 'error',
          },
          {
            id: 'health-outbox',
            label: 'Outbox (chờ / lỗi)',
            value: `${num(health.outbox.pending_count)} / ${num(health.outbox.failed_count)}`,
            hint: outboxHint,
            status: outboxStatus,
          },
          {
            id: 'health-success',
            label: 'Tỷ lệ AI thành công',
            value: pct(ai.success_rate),
            hint: `Lỗi ${num(ai.failed_calls)} · Timeout ${num(ai.timeout_calls)} · Quota ${num(ai.rate_limited_calls)}`,
          },
          {
            id: 'health-uptime',
            label: 'Uptime tiến trình API',
            value: this.formatUptime(health.process_uptime_seconds),
          },
        ],
      },
      {
        title: 'Giao dịch & doanh thu',
        cards: [
          { id: 'pay-paid', label: 'Đã thanh toán', value: num(p.paid) },
          { id: 'pay-pending', label: 'Đang chờ', value: num(p.pending) },
          {
            id: 'pay-other',
            label: 'Lỗi / Đã hủy / Hết hạn',
            value: `${num(p.failed)} / ${num(p.cancelled)} / ${num(p.expired)}`,
          },
          {
            id: 'pay-revenue',
            label: 'Doanh thu tuần / tháng',
            value: `${num(p.revenue_week_vnd)}đ / ${num(p.revenue_month_vnd)}đ`,
          },
        ],
      },
    ];
  });

  ngOnInit(): void {
    this.load();
  }

  private pending?: Subscription;

  load(): void {
    this.pending?.unsubscribe();
    this.loading.set(true);
    this.error.set(null);
    this.pending = this.service
      .getOverview(this.windowDays())
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (d) => {
          this.data.set(d);
          this.loading.set(false);
          if (d.health.outbox.failed_count > 0) {
            this.service.getOutboxFailures(1).pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
              next: failures => this.outboxUnread.set(failures.unread_count),
              error: () => this.outboxUnread.set(null),
            });
          } else { this.outboxUnread.set(0); }
        },
        error: () => {
          this.error.set('Không tải được số liệu vận hành. Vui lòng thử lại.');
          this.loading.set(false);
        },
      });
  }

  private shortDate(isoDate: string): string {
    const parts = isoDate.split('-');
    if (parts.length === 3) {
      return `${parts[2]}/${parts[1]}`;
    }
    return isoDate;
  }

  private formatUptime(seconds: number): string {
    const d = Math.floor(seconds / 86400);
    const h = Math.floor((seconds % 86400) / 3600);
    const m = Math.floor((seconds % 3600) / 60);
    return d > 0 ? `${d}d ${h}h` : h > 0 ? `${h}h ${m}m` : `${m}m`;
  }

  private formatAge(seconds: number): string {
    if (seconds < 60) return `${Math.round(seconds)}s`;
    const m = Math.floor(seconds / 60);
    if (m < 60) return `${m}p`;
    const h = Math.floor(m / 60);
    return `${h}g ${m % 60}p`;
  }
}
