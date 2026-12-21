import { AdminDashboardService } from '../services/admin-dashboard.service';
import { provideRouter } from '@angular/router';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { HttpErrorResponse } from '@angular/common/http';
import { NoopAnimationsModule } from '@angular/platform-browser/animations';
import { Subject, of, throwError } from 'rxjs';
import {
  AdminAIQualityTelemetryResponse,
  AdminTelemetryService,
} from '../services/admin-telemetry.service';
import { AdminUsersService } from '../services/admin-users.service';
import { AdminTelemetryPanelComponent } from './admin-telemetry-panel.component';

describe('AdminTelemetryPanelComponent (UC-28)', () => {
  let fixture: ComponentFixture<AdminTelemetryPanelComponent>;
  let component: AdminTelemetryPanelComponent;
  let adminTelemetryServiceMock: {
    getAiQualityTelemetry: ReturnType<typeof vi.fn>;
  };
  let adminUsersServiceMock: {
    listUsers: ReturnType<typeof vi.fn>;
  };

  const fullReportMock: AdminAIQualityTelemetryResponse = {
    scope: 'SYSTEM',
    user_id: null,
    roadmap_id: null,
    window_days: 30,
    generated_at: '2026-11-28T06:00:00Z',
    active_users_count: 14,
    total_roadmaps_count: 23,
    apply_rate: 0.785,
    total_proposals: 20,
    applied_proposals: 15,
    discarded_proposals: 4,
    proposal_edit_rate: 0.35,
    avg_proposal_edits: 1.4,
    task_cancel_rate: 0.08,
    task_manual_edit_rate: 0.22,
    task_completion_rate: 0.81,
    session_completion_rate: 0.76,
    session_early_stop_rate: 0.24,
    mean_actual_to_planned_ratio: 0.94,
    mastery_delta: 14.5,
    milestones_with_repeat_proofs: 6,
    mean_concept_mastery: 0.725,
    mean_calibration_error: 0.112,
    illusion_of_competence_rate: 0.15,
    proof_attempts_count: 18,
    concept_masteries_count: 42,
    insufficient_data_signals: [],
    ai_call_summary: {
      total_calls: 42,
      success_calls: 39,
      failed_calls: 2,
      timeout_calls: 1,
      rate_limited_calls: 0,
      prompt_tokens: 12000,
      completion_tokens: 4500,
      estimated_cost_usd: 0.1234,
      unpriced_calls: 0,
      incomplete_cost_calls: 0,
      cost_completeness_status: 'COMPLETE',
    },
  };

  const insufficientReportMock: AdminAIQualityTelemetryResponse = {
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
    insufficient_data_signals: [
      'apply_rate',
      'proposal_edit_rate',
      'avg_proposal_edits',
      'task_cancel_rate',
      'task_manual_edit_rate',
      'task_completion_rate',
      'session_completion_rate',
      'session_early_stop_rate',
      'mean_actual_to_planned_ratio',
      'mastery_delta',
      'mean_concept_mastery',
      'mean_calibration_error',
      'illusion_of_competence_rate',
    ],
  };

  beforeEach(async () => {
    adminTelemetryServiceMock = {
      getAiQualityTelemetry: vi.fn().mockReturnValue(of(fullReportMock)),
    };
    adminUsersServiceMock = {
      listUsers: vi.fn().mockReturnValue(
        of({
          items: [
            {
              id: '550e8400-e29b-41d4-a716-446655440000',
              email: 'alice@focusflow.vn',
              full_name: 'Alice Nguyen',
              role: 'LEARNER',
              tier: 'PREMIUM',
              premium_expires_at: null,
              is_locked: false,
              active_roadmaps: 1,
              created_at: '2026-11-01T00:00:00Z',
              quota: null,
            },
          ],
          total: 1,
        }),
      ),
    };

    await TestBed.configureTestingModule({
      imports: [AdminTelemetryPanelComponent, NoopAnimationsModule],
      providers: [
        provideRouter([]),
        { provide: AdminDashboardService, useValue: { acknowledgeAiErrors: vi.fn().mockReturnValue(of(undefined)) } },
        { provide: AdminTelemetryService, useValue: adminTelemetryServiceMock },
        { provide: AdminUsersService, useValue: adminUsersServiceMock },
      ],
    }).compileComponents();
  });

  it('hiển thị trạng thái loading khi đang chờ dữ liệu từ máy chủ', () => {
    const pending$ = new Subject<AdminAIQualityTelemetryResponse>();
    adminTelemetryServiceMock.getAiQualityTelemetry.mockReturnValueOnce(pending$.asObservable());

    fixture = TestBed.createComponent(AdminTelemetryPanelComponent);
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    const loadingEl = el.querySelector('[data-testid="admin-telemetry-loading"]');
    expect(loadingEl).toBeTruthy();
    expect(loadingEl?.getAttribute('role')).toBe('status');
    expect(loadingEl?.getAttribute('aria-live')).toBe('polite');

    pending$.next(fullReportMock);
    pending$.complete();
    fixture.detectChanges();

    expect(el.querySelector('[data-testid="admin-telemetry-loading"]')).toBeNull();
    expect(el.querySelector('[data-testid="admin-telemetry-overview"]')).toBeTruthy();
  });

  it('hiển thị đầy đủ ai_call_summary và 4 nhóm KPI hành vi thật khi có dữ liệu', () => {
    fixture = TestBed.createComponent(AdminTelemetryPanelComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    expect(adminTelemetryServiceMock.getAiQualityTelemetry).toHaveBeenCalledTimes(1);
    expect(adminTelemetryServiceMock.getAiQualityTelemetry).toHaveBeenCalledWith({
      windowDays: 30,
      allTime: false,
      userId: null,
      roadmapId: null,
    });

    expect(el.querySelector('[data-testid="ai-summary-total-calls"]')?.textContent?.trim()).toBe('42');
    expect(el.querySelector('[data-testid="ai-summary-failed-calls"]')?.textContent?.trim()).toBe('2 / 1');
    expect(el.querySelector('[data-testid="ai-summary-cost"]')?.textContent?.trim()).toBe('$0.1234');

    expect(el.querySelector('[data-testid="telemetry-active-users-count"]')?.textContent?.trim()).toBe(
      '14',
    );
    expect(
      el.querySelector('[data-testid="telemetry-total-roadmaps-count"]')?.textContent?.trim(),
    ).toBe('23');
    expect(el.querySelector('[data-testid="telemetry-scope-badge"]')?.textContent).toContain(
      'Toàn hệ thống',
    );

    expect(el.querySelector('[data-testid="metric-apply-rate-value"]')?.textContent?.trim()).toBe(
      '78.5%',
    );
    expect(
      el.querySelector('[data-testid="metric-mastery-delta-value"]')?.textContent?.trim(),
    ).toBe('+14.5 điểm');
  });

  it('hiển thị trung thực "Chưa đủ dữ liệu" khi chỉ số null hoặc thuộc insufficient_data_signals', () => {
    adminTelemetryServiceMock.getAiQualityTelemetry.mockReturnValueOnce(of(insufficientReportMock));

    fixture = TestBed.createComponent(AdminTelemetryPanelComponent);
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('[data-testid="admin-telemetry-empty-banner"]')).toBeTruthy();
    expect(el.querySelector('[data-testid="metric-apply-rate-insufficient"]')?.textContent).toContain(
      'Chưa đủ dữ liệu',
    );
    expect(el.querySelector('[data-testid="metric-apply-rate-value"]')).toBeNull();
  });

  it('gọi lại API đúng query params khi đổi cửa sổ, lọc theo User ID và Roadmap ID', () => {
    fixture = TestBed.createComponent(AdminTelemetryPanelComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();

    component.onWindowOptionChange('7');
    expect(adminTelemetryServiceMock.getAiQualityTelemetry).toHaveBeenLastCalledWith({
      windowDays: 7,
      allTime: false,
      userId: null,
      roadmapId: null,
    });

    component.onWindowOptionChange('ALL');
    expect(adminTelemetryServiceMock.getAiQualityTelemetry).toHaveBeenLastCalledWith({
      allTime: true,
      userId: null,
      roadmapId: null,
    });

    // Reject invalid UUID without calling API
    const callCountBeforeInvalid = adminTelemetryServiceMock.getAiQualityTelemetry.mock.calls.length;
    component.onUserIdInputChange('not-a-valid-uuid');
    component.applyUserFilter();
    fixture.detectChanges();
    expect(adminTelemetryServiceMock.getAiQualityTelemetry).toHaveBeenCalledTimes(
      callCountBeforeInvalid,
    );
    expect(
      fixture.nativeElement.querySelector('[data-testid="admin-telemetry-userid-validation-error"]'),
    ).toBeTruthy();

    // Valid UUIDs call API with userId and roadmapId
    const validUserUuid = '550e8400-e29b-41d4-a716-446655440000';
    const validRoadmapUuid = '660e8400-e29b-41d4-a716-446655440111';
    component.onUserIdInputChange(validUserUuid);
    component.onRoadmapIdInputChange(validRoadmapUuid);
    component.applyUserFilter();
    expect(adminTelemetryServiceMock.getAiQualityTelemetry).toHaveBeenLastCalledWith({
      allTime: true,
      userId: validUserUuid,
      roadmapId: validRoadmapUuid,
    });
  });

  it('tìm và chọn người học bằng User search picker', () => {
    fixture = TestBed.createComponent(AdminTelemetryPanelComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();

    component.userSearchQuery.set('alice');
    component.searchUsers();
    fixture.detectChanges();

    expect(adminUsersServiceMock.listUsers).toHaveBeenCalledWith({ search: 'alice', limit: 8 });
    const el = fixture.nativeElement as HTMLElement;
    const pickBtn = el.querySelector<HTMLButtonElement>(
      '[data-testid="telemetry-pick-user-550e8400-e29b-41d4-a716-446655440000"]',
    );
    expect(pickBtn).toBeTruthy();
    pickBtn!.click();
    fixture.detectChanges();

    expect(component.appliedUserId()).toBe('550e8400-e29b-41d4-a716-446655440000');
    expect(adminTelemetryServiceMock.getAiQualityTelemetry).toHaveBeenLastCalledWith(
      expect.objectContaining({ userId: '550e8400-e29b-41d4-a716-446655440000' }),
    );
  });

  it('thu gọn trường ID và tự mở lại khi áp dụng giá trị không hợp lệ', () => {
    fixture = TestBed.createComponent(AdminTelemetryPanelComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
    const el = fixture.nativeElement as HTMLElement;
    const toggle = el.querySelector<HTMLButtonElement>('[aria-controls="telemetry-advanced-filters"]');
    expect(toggle?.getAttribute('aria-expanded')).toBe('false');
    expect(el.querySelector('#admin-telemetry-user-id-input')).toBeNull();
    toggle?.click();
    fixture.detectChanges();
    expect(el.querySelector('#admin-telemetry-user-id-input')).toBeTruthy();
    component.onUserIdInputChange('invalid');
    toggle?.click();
    component.applyUserFilter();
    fixture.detectChanges();
    expect(toggle?.getAttribute('aria-expanded')).toBe('true');
    expect(el.querySelector('[data-testid="admin-telemetry-userid-validation-error"]')).toBeTruthy();
    expect(adminTelemetryServiceMock.getAiQualityTelemetry).toHaveBeenCalledTimes(1);
  });

  it('giữ phạm vi đã áp dụng khi thu gọn bộ lọc nâng cao và xóa được toàn bộ tra cứu', () => {
    fixture = TestBed.createComponent(AdminTelemetryPanelComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
    const el = fixture.nativeElement as HTMLElement;
    const toggle = el.querySelector<HTMLButtonElement>('[aria-controls="telemetry-advanced-filters"]');
    toggle?.click();
    component.onRoadmapIdInputChange('660e8400-e29b-41d4-a716-446655440111');
    component.applyUserFilter();
    fixture.detectChanges();
    toggle?.click();
    fixture.detectChanges();
    expect(el.querySelector('[data-testid="telemetry-applied-filters"]')?.textContent).toContain(
      '660e8400-e29b-41d4-a716-446655440111',
    );
    el.querySelector<HTMLButtonElement>('[data-testid="admin-telemetry-clear-filter-btn"]')?.click();
    fixture.detectChanges();
    expect(component.appliedRoadmapId()).toBeNull();
    expect(el.querySelector('[data-testid="telemetry-applied-filters"]')).toBeNull();
    expect(adminTelemetryServiceMock.getAiQualityTelemetry).toHaveBeenLastCalledWith({
      windowDays: 30, allTime: false, userId: null, roadmapId: null,
    });
  });

  it('hiển thị thông báo lỗi 403 / 500 thân thiện và cho phép bấm nút Thử lại', () => {
    adminTelemetryServiceMock.getAiQualityTelemetry.mockReturnValueOnce(
      throwError(() => new HttpErrorResponse({ status: 403, statusText: 'Forbidden' })),
    );

    fixture = TestBed.createComponent(AdminTelemetryPanelComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    const err403 = el.querySelector('[data-testid="admin-telemetry-error"]');
    expect(err403).toBeTruthy();
    expect(err403?.textContent).toContain('không có quyền ADMIN');

    adminTelemetryServiceMock.getAiQualityTelemetry.mockReturnValueOnce(
      throwError(() => new HttpErrorResponse({ status: 500, statusText: 'Server Error' })),
    );
    const retryBtn = el.querySelector('[data-testid="admin-telemetry-retry-btn"]') as HTMLButtonElement;
    retryBtn.click();
    fixture.detectChanges();

    const err500 = el.querySelector('[data-testid="admin-telemetry-error"]');
    expect(err500?.textContent).toContain('500');

    adminTelemetryServiceMock.getAiQualityTelemetry.mockReturnValueOnce(of(fullReportMock));
    const retryBtn2 = el.querySelector(
      '[data-testid="admin-telemetry-retry-btn"]',
    ) as HTMLButtonElement;
    retryBtn2.click();
    fixture.detectChanges();

    expect(el.querySelector('[data-testid="admin-telemetry-error"]')).toBeNull();
    expect(el.querySelector('[data-testid="admin-telemetry-overview"]')).toBeTruthy();
  });
});
