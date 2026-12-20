import { provideRouter } from '@angular/router';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { of, throwError } from 'rxjs';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { AdminOperationsPanelComponent } from './admin-operations-panel.component';
import {
  AdminDashboardService,
  AdminOperationsDashboardDTO,
} from '../services/admin-dashboard.service';

const overview: AdminOperationsDashboardDTO = {
  generated_at: '2026-12-03T00:00:00Z',
  users: { total_users: 10, free_users: 8, premium_users: 2, locked_users: 1, premium_ratio: 0.2 },
  ai_usage: {
    window_days: 30,
    total_calls: 10,
    success_calls: 8,
    failed_calls: 1,
    timeout_calls: 1,
    rate_limited_calls: 3,
    error_calls: 2,
    success_rate: 0.8,
    prompt_tokens: 1000,
    completion_tokens: 500,
    latency_p50_ms: 120,
    latency_p95_ms: 900,
    estimated_cost_usd: 1.5,
    unpriced_calls: 0,
    incomplete_cost_calls: 0,
    cost_completeness_status: 'COMPLETE',
  },
  payments: {
    pending: 1,
    paid: 2,
    failed: 3,
    cancelled: 4,
    expired: 5,
    revenue_week_vnd: 100000,
    revenue_month_vnd: 300000,
  },
  health: {
    process_uptime_seconds: 7300,
    database: { status: 'ok', latency_ms: 4.2 },
    redis: { status: 'ok', latency_ms: 1.5 },
    outbox: { pending_count: 2, failed_count: 0, oldest_pending_age_seconds: 45 },
  },
  series: {
    ai_daily: [
      { date: '2026-12-01', total_calls: 4, error_calls: 1, estimated_cost_usd: 0.5 },
      { date: '2026-12-02', total_calls: 6, error_calls: 1, estimated_cost_usd: 1.0 },
    ],
    revenue_daily: [
      { date: '2026-12-01', paid_count: 1, revenue_vnd: 99000 },
      { date: '2026-12-02', paid_count: 1, revenue_vnd: 201000 },
    ],
    users_daily: [
      { date: '2026-12-01', new_users: 3 },
      { date: '2026-12-02', new_users: 2 },
    ],
  },
};

describe('AdminOperationsPanelComponent', () => {
  let fixture: ComponentFixture<AdminOperationsPanelComponent>;
  let service: { getOverview: ReturnType<typeof vi.fn>; getOutboxFailures: ReturnType<typeof vi.fn> };

  async function create(): Promise<void> {
    await TestBed.configureTestingModule({
      imports: [AdminOperationsPanelComponent],
      providers: [provideRouter([]), { provide: AdminDashboardService, useValue: service }],
    }).compileComponents();
    fixture = TestBed.createComponent(AdminOperationsPanelComponent);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
  }

  beforeEach(() => {
    service = { getOverview: vi.fn().mockReturnValue(of(overview)), getOutboxFailures: vi.fn().mockReturnValue(of({ items: [], total: 3, unread_count: 3 })) };
  });

  it('loads the overview with the default 30-day window', async () => {
    await create();
    expect(service.getOverview).toHaveBeenCalledWith(30);
  });

  it('renders metric cards and live dependency health from the response', async () => {
    await create();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('[data-testid="admin-ops-users-premium"]')?.textContent).toContain(
      '20.0%',
    );
    expect(el.querySelector('[data-testid="admin-ops-health-success"]')?.textContent).toContain(
      '80.0%',
    );
    expect(el.querySelector('[data-testid="admin-ops-health-uptime"]')?.textContent).toContain(
      '2h 1m',
    );
    expect(el.querySelector('[data-testid="admin-ops-health-db"]')?.textContent).toContain('Ổn định');
    expect(el.querySelector('[data-testid="admin-ops-health-db"]')?.textContent).toContain('4 ms');
    expect(el.querySelector('[data-testid="admin-ops-health-redis"]')?.textContent).toContain('2 ms');
    expect(el.querySelector('[data-testid="admin-ops-health-outbox"]')?.textContent).toContain('2 / 0');
    expect(el.querySelector('[data-testid="admin-ops-health-alert"]')).toBeNull();
  });

  it('builds chart datasets from series and shows empty state when series are empty', async () => {
    await create();
    const cmp = fixture.componentInstance;
    expect(cmp.aiDailyChartData().labels).toEqual(['01/12', '02/12']);
    expect(cmp.aiDailyChartData().datasets[0].data).toEqual([4, 6]);
    expect(cmp.revenueDailyChartData().datasets[0].data).toEqual([99000, 201000]);
    expect(cmp.userTierChartData().datasets[0].data).toEqual([8, 2, 1]);
    expect(cmp.usersDailyChartData().datasets[0].data).toEqual([3, 2]);

    TestBed.resetTestingModule();
    service.getOverview.mockReturnValue(
      of({
        ...overview,
        series: { ai_daily: [], revenue_daily: [], users_daily: [] },
      }),
    );
    await create();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('[data-testid="admin-chart-ai-empty"]')).toBeTruthy();
    expect(el.querySelector('[data-testid="admin-chart-revenue-empty"]')).toBeTruthy();
    expect(el.querySelector('[data-testid="admin-chart-users-empty"]')).toBeTruthy();
  });

  it('shows infrastructure alert banner when redis or outbox has errors', async () => {
    service.getOverview.mockReturnValue(
      of({
        ...overview,
        health: {
          ...overview.health,
          redis: { status: 'error', latency_ms: null },
          outbox: { pending_count: 1, failed_count: 3, oldest_pending_age_seconds: 120 },
        },
      }),
    );
    await create();
    const el = fixture.nativeElement as HTMLElement;
    const alert = el.querySelector('[data-testid="admin-ops-health-alert"]');
    expect(alert?.textContent).toContain('Redis');
    expect(alert?.textContent).toContain('3 sự kiện lỗi');
  });

  it('shows dashes when there is no AI data', async () => {
    service.getOverview.mockReturnValue(
      of({
        ...overview,
        ai_usage: { ...overview.ai_usage, success_rate: null, latency_p50_ms: null, latency_p95_ms: null },
      }),
    );
    await create();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('[data-testid="admin-ops-health-success"]')?.textContent).toContain('—');
  });

  it('shows an error message when loading fails', async () => {
    service.getOverview.mockReturnValue(throwError(() => new Error('boom')));
    await create();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('[data-testid="admin-ops-error"]')).toBeTruthy();
  });

  it('labels known costs as incomplete when some calls are UNPRICED', async () => {
    service.getOverview.mockReturnValue(
      of({
        ...overview,
        ai_usage: {
          ...overview.ai_usage,
          cost_completeness_status: 'INCOMPLETE_LOWER_BOUND',
          unpriced_calls: 2,
          incomplete_cost_calls: 3,
        },
      }),
    );
    await create();
    const card = (fixture.nativeElement as HTMLElement).querySelector('[data-testid="admin-ops-ai-cost"]');
    expect(card?.textContent).toContain('chưa đầy đủ');
    expect(card?.textContent).toContain('2 lượt UNPRICED');
    expect(card?.textContent).toContain('không phải miễn phí');
  });
});
