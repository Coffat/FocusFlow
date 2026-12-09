import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  OnInit,
  computed,
  inject,
  signal,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ButtonModule } from 'primeng/button';
import { SelectModule } from 'primeng/select';
import {
  AdminDashboardService,
  AdminOperationsDashboardDTO,
} from '../services/admin-dashboard.service';

interface MetricCard {
  readonly id: string;
  readonly label: string;
  readonly value: string;
  readonly hint?: string;
}

@Component({
  selector: 'app-admin-operations-panel',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [FormsModule, ButtonModule, SelectModule],
  template: `
    <section class="space-y-4" data-testid="admin-operations-panel" aria-labelledby="admin-ops-title">
      <header class="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 id="admin-ops-title" class="text-base font-semibold">
            Giám sát vận hành, tiêu thụ AI &amp; doanh thu (UC-28)
          </h2>
          <p class="text-sm text-[var(--muted-foreground)]">
            Số liệu tổng hợp từ người dùng, nhật ký gọi AI và giao dịch thanh toán.
          </p>
        </div>
        <div class="flex items-center gap-2">
          <p-select
            [options]="windowOptions"
            optionLabel="label"
            optionValue="value"
            [ngModel]="windowDays()"
            (ngModelChange)="windowDays.set($event); load()"
            ariaLabel="Khoảng thời gian thống kê AI"
            data-testid="admin-ops-window"
          />
          <p-button
            label="Làm mới"
            [loading]="loading()"
            (onClick)="load()"
            data-testid="admin-ops-refresh"
          />
        </div>
      </header>

      @if (error(); as err) {
        <p role="alert" class="text-sm text-[var(--destructive)]" data-testid="admin-ops-error">
          {{ err }}
        </p>
      } @else if (loading() && !data()) {
        <p class="text-sm text-[var(--muted-foreground)]" data-testid="admin-ops-loading">
          Đang tải số liệu…
        </p>
      } @else if (data()) {
        @for (group of groups(); track group.title) {
          <div>
            <h3 class="mb-2 text-sm font-semibold text-[var(--on-surface)]">{{ group.title }}</h3>
            <div class="grid grid-cols-2 gap-3 md:grid-cols-4">
              @for (m of group.cards; track m.id) {
                <div
                  class="rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-low)] p-3"
                  [attr.data-testid]="'admin-ops-' + m.id"
                >
                  <div class="text-xs text-[var(--muted-foreground)]">{{ m.label }}</div>
                  <div class="text-lg font-bold ff-tabular">{{ m.value }}</div>
                  @if (m.hint) {
                    <div class="text-xs text-[var(--muted-foreground)]">{{ m.hint }}</div>
                  }
                </div>
              }
            </div>
          </div>
        }
        <p class="text-xs text-[var(--muted-foreground)]" data-testid="admin-ops-note">
          Uptime là thời gian chạy của tiến trình API hiện tại, không phải SLA nền tảng. Lượt bị giới
          hạn quota không tính vào lỗi. Doanh thu tính theo các giao dịch PAID.
        </p>
      }
    </section>
  `,
})
export class AdminOperationsPanelComponent implements OnInit {
  private readonly service = inject(AdminDashboardService);
  private readonly destroyRef = inject(DestroyRef);

  readonly windowOptions = [
    { label: '7 ngày', value: 7 },
    { label: '30 ngày', value: 30 },
    { label: '90 ngày', value: 90 },
  ];
  readonly windowDays = signal(30);
  readonly data = signal<AdminOperationsDashboardDTO | null>(null);
  readonly loading = signal(false);
  readonly error = signal<string | null>(null);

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
    return [
      {
        title: 'Người dùng & chuyển đổi',
        cards: [
          { id: 'users-total', label: 'Tổng người học', value: num(users.total_users) },
          { id: 'users-free', label: 'FREE', value: num(users.free_users) },
          {
            id: 'users-premium',
            label: 'PREMIUM',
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
            id: 'health-success',
            label: 'Tỷ lệ AI thành công',
            value: pct(ai.success_rate),
          },
          {
            id: 'health-errors',
            label: 'Lỗi / timeout',
            value: `${num(ai.failed_calls)} / ${num(ai.timeout_calls)}`,
            hint: `Bị giới hạn quota: ${num(ai.rate_limited_calls)}`,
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
          { id: 'pay-paid', label: 'PAID', value: num(p.paid) },
          { id: 'pay-pending', label: 'PENDING', value: num(p.pending) },
          {
            id: 'pay-other',
            label: 'FAILED / CANCELLED / EXPIRED',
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

  load(): void {
    this.loading.set(true);
    this.error.set(null);
    this.service
      .getOverview(this.windowDays())
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: d => {
          this.data.set(d);
          this.loading.set(false);
        },
        error: () => {
          this.error.set('Không tải được số liệu vận hành. Vui lòng thử lại.');
          this.loading.set(false);
        },
      });
  }

  private formatUptime(seconds: number): string {
    const d = Math.floor(seconds / 86400);
    const h = Math.floor((seconds % 86400) / 3600);
    const m = Math.floor((seconds % 3600) / 60);
    return d > 0 ? `${d}d ${h}h` : h > 0 ? `${h}h ${m}m` : `${m}m`;
  }
}
