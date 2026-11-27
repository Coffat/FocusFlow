import { ComponentFixture, TestBed } from '@angular/core/testing';
import { HttpErrorResponse } from '@angular/common/http';
import { NoopAnimationsModule } from '@angular/platform-browser/animations';
import { provideRouter } from '@angular/router';
import { of, throwError } from 'rxjs';
import { AdminDashboardPageComponent } from './admin-dashboard-page.component';
import { AdminStatusService } from '../services/admin-status.service';
import { AdminBillingService } from '../services/admin-billing.service';
import { AdminDashboardService } from '../services/admin-dashboard.service';
import { AdminTelemetryService } from '../services/admin-telemetry.service';
import { AdminUsersService } from '../services/admin-users.service';

describe('AdminDashboardPageComponent (FE-MOCK-06 + UC-27 + UC-28)', () => {
  let fixture: ComponentFixture<AdminDashboardPageComponent>;
  let mockAdminStatusService: { getStatus: ReturnType<typeof vi.fn> };
  let mockAdminBillingService: {
    listTransactions: ReturnType<typeof vi.fn>;
    reconcileTransaction: ReturnType<typeof vi.fn>;
  };
  let mockAdminTelemetryService: {
    getAiQualityTelemetry: ReturnType<typeof vi.fn>;
  };

  beforeEach(async () => {
    mockAdminStatusService = {
      getStatus: vi.fn().mockReturnValue(
        of({
          enabled: true,
          role: 'ADMIN',
          features: {
            billing_reconciliation: true,
            ai_quality_telemetry: true,
            user_quota_management: true,
          },
          message:
            'Cổng quản trị đã kích hoạt Đối soát thanh toán (UC-27) và Giám sát chất lượng AI (UC-28). Quản lý tài khoản & hạn ngạch (UC-26) đã được kích hoạt.',
        }),
      ),
    };
    mockAdminBillingService = {
      listTransactions: vi.fn().mockReturnValue(
        of({
          items: [],
          total: 0,
          summary: {
            total_paid_vnd: 0,
            paid_count: 0,
            pending_count: 0,
            expired_count: 0,
            failed_count: 0,
            cancelled_count: 0,
            late_reconciled_count: 0,
            manual_reconciled_count: 0,
          },
        }),
      ),
      reconcileTransaction: vi.fn(),
    };
    mockAdminTelemetryService = {
      getAiQualityTelemetry: vi.fn().mockReturnValue(
        of({
          scope: 'SYSTEM',
          user_id: null,
          roadmap_id: null,
          window_days: 30,
          generated_at: '2026-11-28T06:00:00Z',
          active_users_count: 0,
          total_roadmaps_count: 0,
          apply_rate: null,
          total_proposals: 0,
          applied_proposals: 0,
          discarded_proposals: 0,
          proposal_edit_rate: null,
          avg_proposal_edits: null,
          task_cancel_rate: null,
          task_manual_edit_rate: null,
          task_completion_rate: null,
          session_completion_rate: null,
          session_early_stop_rate: null,
          mean_actual_to_planned_ratio: null,
          mastery_delta: null,
          milestones_with_repeat_proofs: 0,
          mean_concept_mastery: null,
          mean_calibration_error: null,
          illusion_of_competence_rate: null,
          proof_attempts_count: 0,
          concept_masteries_count: 0,
          insufficient_data_signals: ['apply_rate'],
        }),
      ),
    };

    await TestBed.configureTestingModule({
      imports: [AdminDashboardPageComponent, NoopAnimationsModule],
      providers: [
        provideRouter([]),
        { provide: AdminStatusService, useValue: mockAdminStatusService },
        { provide: AdminBillingService, useValue: mockAdminBillingService },
        { provide: AdminTelemetryService, useValue: mockAdminTelemetryService },
        { provide: AdminDashboardService, useValue: { getOverview: vi.fn().mockReturnValue(of({
          generated_at: '2026-12-03T00:00:00Z',
          users: { total_users: 0, free_users: 0, premium_users: 0, locked_users: 0, premium_ratio: null },
          ai_usage: { window_days: 30, total_calls: 0, success_calls: 0, failed_calls: 0, timeout_calls: 0, rate_limited_calls: 0, error_calls: 0, success_rate: null, prompt_tokens: 0, completion_tokens: 0, latency_p50_ms: null, latency_p95_ms: null, estimated_cost_usd: 0 },
          payments: { pending: 0, paid: 0, failed: 0, cancelled: 0, expired: 0, revenue_week_vnd: 0, revenue_month_vnd: 0 },
          health: { process_uptime_seconds: 0 },
        })) } },
        { provide: AdminUsersService, useValue: { listUsers: vi.fn().mockReturnValue(of({ items: [], total: 0 })) } },
      ],
    }).compileComponents();
  });

  it('hiển thị thẻ trạng thái trung thực, nhúng bảng AI Telemetry UC-28, bảng đối soát UC-27 và không còn nút +5 AI Quota giả', () => {
    fixture = TestBed.createComponent(AdminDashboardPageComponent);
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    expect(mockAdminStatusService.getStatus).toHaveBeenCalledTimes(1);
    expect(el.querySelector('[data-testid="admin-honest-status-card"]')).toBeTruthy();
    expect(el.querySelector('[data-testid="admin-telemetry-panel"]')).toBeTruthy();
    expect(el.querySelector('[data-testid="admin-billing-panel"]')).toBeTruthy();
    expect(el.querySelector('[data-testid="admin-feature-uc27-active"]')).toBeTruthy();
    expect(el.querySelector('[data-testid="admin-feature-uc28-active"]')).toBeTruthy();
    expect(el.querySelector('[data-testid="admin-feature-uc26-active"]')).toBeTruthy();
    expect(el.textContent).toContain('UC-26');
    expect(el.textContent).not.toContain('+5 AI Quota');
  });

  it('hiển thị thông báo 403 Forbidden khi backend từ chối quyền truy cập', () => {
    mockAdminStatusService.getStatus.mockReturnValue(
      throwError(() => new HttpErrorResponse({ status: 403, statusText: 'Forbidden' })),
    );

    fixture = TestBed.createComponent(AdminDashboardPageComponent);
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('[data-testid="admin-status-forbidden"]')).toBeTruthy();
    expect(el.querySelector('[data-testid="admin-telemetry-panel"]')).toBeNull();
    expect(el.querySelector('[data-testid="admin-billing-panel"]')).toBeNull();
    expect(el.textContent).toContain('403 Forbidden');
  });
});
