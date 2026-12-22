import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { DashboardService, EMPTY_DASHBOARD_SUMMARY, mapDashboardSummary } from './dashboard.service';
import { EntityInvalidationService } from '../../../core/services/entity-invalidation.service';

describe('DashboardService', () => {
  let service: DashboardService;
  let httpTesting: HttpTestingController;

  const mockBackendResponse = {
    kpi: {
      monthly_hours: 42.5,
      target_hours: 50.0,
      monthly_progress_pct: 85.0,
      streak_days: 12,
      personal_best_streak: 18,
      streak_history_last_7_days: [true, true, true, true, false, false, false],
      adherence_rate_pct: 91.2,
      adherence_delta_pct: 3.4,
      completed_pomodoro_count: 68,
      deep_work_hours: 34.0,
    },
    active_roadmaps: [
      {
        id: 'rm-1',
        code: 'RD-IELTS-75',
        title: 'IELTS Academic 7.5',
        category: 'English',
        commitment_hours_per_week: 10,
        deadline: '2026-12-31',
        completed_tasks: 28,
        total_tasks: 40,
        progress_pct: 70.0,
        next_task_code: 'TSK-1',
        next_task_title: 'Writing Task 2',
      },
    ],
    today_queue: [
      {
        id: 'q-1',
        task_code: 'TSK-05',
        title: 'Redis Cache & Distributed Lock',
        roadmap_title: 'Go Hexagonal',
        scheduled_time: '10:00 - 11:30',
        duration_minutes: 90,
        pomodoro_estimate: 3,
        status: 'READY',
      },
    ],
    study_distribution: [
      { day_label: 'Mon', hours: 2.5, is_today: false },
      { day_label: 'Tue', hours: 3.5, is_today: false },
      { day_label: 'Wed', hours: 4.5, is_today: true },
    ],
    schedule_blocks: [
      {
        id: 'sb-1',
        title: 'MATH201',
        day_of_week: 1,
        day_label: 'T2',
        start_time: '08:00',
        end_time: '10:00',
        status: 'COMPLETED',
        pomodoro_count: 2,
        duration_minutes: 120,
      },
    ],
    ai_insight: {
      model_version: 'FocusFlow AI v2',
      message: 'Khả năng tập trung buổi sáng cao.',
      peak_hours: '09:00 - 11:30',
      efficiency_growth_pct: 14.2,
    },
    adaptation_status: {
      is_balanced: true,
      message: 'Lịch trình cân bằng.',
      domino_shift_ready: true,
    },
    latest_weekly_review: {
      id: 'rev-week-1',
      roadmap_id: 'rm-1',
      roadmap_title: 'IELTS Academic 7.5',
      review_cycle: 'WEEKLY' as const,
      period_start: '2026-12-14',
      period_end: '2026-12-20',
      generated_at: '2026-12-20T21:00:00Z',
      adherence_rate_pct: 88.5,
      total_study_hours: 11.5,
      completed_tasks_count: 9,
      completed_sessions_count: 14,
      trend: 'UP',
      main_bottleneck: null,
      strengths_summary: 'Duy trì đều các buổi sáng và hoàn thành bài Writing đúng hạn.',
      bottlenecks_summary: 'Cuối tuần bị gián đoạn 1 phiên nghe.',
      action_items_count: 2,
    },
    latest_monthly_review: {
      id: 'rev-month-1',
      roadmap_id: 'rm-1',
      roadmap_title: 'IELTS Academic 7.5',
      review_cycle: 'MONTHLY' as const,
      period_start: '2026-12-01',
      period_end: '2026-12-31',
      generated_at: '2026-12-21T08:00:00Z',
      adherence_rate_pct: 82.0,
      total_study_hours: 42.5,
      completed_tasks_count: 28,
      completed_sessions_count: 54,
      trend: 'FLAT',
      main_bottleneck: 'Thiếu thời gian luyện Speaking',
      strengths_summary: 'Hoàn thành ổn định 42.5 giờ học tích lũy trong tháng.',
      bottlenecks_summary: 'Cần thêm 2 phiên luyện nói mỗi tuần.',
      action_items_count: 3,
    },
  };

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        DashboardService,
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });

    service = TestBed.inject(DashboardService);
    httpTesting = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpTesting.verify();
  });

  it('khởi tạo với dữ liệu ban đầu an toàn (không có dữ liệu giả định hardcoded)', () => {
    const summary = service.summary();
    expect(summary).not.toBeNull();
    expect(summary.kpi.monthlyHours).toBe(0);
    expect(summary.kpi.streakDays).toBe(0);
    expect(summary.activeRoadmaps).toEqual([]);
    expect(service.currentState()).toBe('normal');
  });

  it('chuyển trạng thái sang new-user cập nhật summary với danh sách rỗng', () => {
    service.setState('new-user');
    expect(service.currentState()).toBe('new-user');
    const summary = service.summary();
    expect(summary.activeRoadmaps).toEqual([]);
    expect(summary.scheduleBlocks).toEqual([]);
    expect(summary.todayQueue).toEqual([]);
    expect(summary.kpi.monthlyHours).toBe(0);
  });

  it('chuyển trạng thái sang unscheduled giữ nguyên lộ trình nhưng xóa scheduleBlocks', () => {
    service.setState('unscheduled');
    expect(service.currentState()).toBe('unscheduled');
    const summary = service.summary();
    expect(summary.scheduleBlocks).toEqual([]);
    expect(summary.todayQueue).toEqual([]);
  });

  it('chuyển trạng thái sang empty-week xóa scheduleBlocks', () => {
    service.setState('empty-week');
    expect(service.currentState()).toBe('empty-week');
    expect(service.summary().scheduleBlocks).toEqual([]);
  });

  it('setWeekOffset cập nhật giá trị offset', () => {
    service.setWeekOffset(2);
    expect(service.weekOffset()).toBe(2);
  });

  it('loadSummary tải dữ liệu thành công từ backend và ánh xạ snake_case sang camelCase chính xác', () => {
    service.loadSummary().subscribe((data) => {
      expect(data).toBeDefined();
      expect(data.kpi.monthlyHours).toBe(42.5);
      expect(data.kpi.monthlyTarget).toBe(50.0);
      expect(data.kpi.streakDays).toBe(12);
      expect(data.kpi.streakRecord).toBe(18);
      expect(data.kpi.adherenceRate).toBe(91.2);
      expect(data.kpi.adherenceChange).toBe(3.4);
      expect(data.kpi.pomodoroCompleted).toBe(68);
      expect(data.kpi.pomodoroDeepWorkHours).toBe(34.0);
      expect(data.kpi.weeklyCommitment).toBe(10);
      expect(data.activeRoadmaps.length).toBe(1);
      expect(data.activeRoadmaps[0].title).toBe('IELTS Academic 7.5');
      expect(data.activeRoadmaps[0].progressPercentage).toBe(70.0);
      expect(data.todayQueue.length).toBe(1);
      expect(data.todayQueue[0].status).toBe('active');
      expect(data.latestWeeklyReview).toEqual({
        id: 'rev-week-1',
        roadmapId: 'rm-1',
        roadmapTitle: 'IELTS Academic 7.5',
        reviewCycle: 'WEEKLY',
        periodStart: '2026-12-14',
        periodEnd: '2026-12-20',
        generatedAt: '2026-12-20T21:00:00Z',
        adherenceRatePct: 88.5,
        totalStudyHours: 11.5,
        completedTasksCount: 9,
        completedSessionsCount: 14,
        trend: 'UP',
        mainBottleneck: null,
        strengthsSummary: 'Duy trì đều các buổi sáng và hoàn thành bài Writing đúng hạn.',
        bottlenecksSummary: 'Cuối tuần bị gián đoạn 1 phiên nghe.',
        actionItemsCount: 2,
      });
      expect(data.latestMonthlyReview).toEqual({
        id: 'rev-month-1',
        roadmapId: 'rm-1',
        roadmapTitle: 'IELTS Academic 7.5',
        reviewCycle: 'MONTHLY',
        periodStart: '2026-12-01',
        periodEnd: '2026-12-31',
        generatedAt: '2026-12-21T08:00:00Z',
        adherenceRatePct: 82.0,
        totalStudyHours: 42.5,
        completedTasksCount: 28,
        completedSessionsCount: 54,
        trend: 'FLAT',
        mainBottleneck: 'Thiếu thời gian luyện Speaking',
        strengthsSummary: 'Hoàn thành ổn định 42.5 giờ học tích lũy trong tháng.',
        bottlenecksSummary: 'Cần thêm 2 phiên luyện nói mỗi tuần.',
        actionItemsCount: 3,
      });
    });

    const req = httpTesting.expectOne('/api/v1/evaluation/dashboard-summary');
    expect(req.request.method).toBe('GET');
    req.flush(mockBackendResponse);
  });

  it('hàm mapDashboardSummary an toàn tuyệt đối khi DTO rỗng hoặc thiếu trường', () => {
    const emptyResult = mapDashboardSummary({});
    expect(emptyResult.kpi.monthlyHours).toBe(0);
    expect(emptyResult.kpi.monthlyTarget).toBe(0);
    expect(emptyResult.kpi.weeklyCommitment).toBe(0);
    expect(emptyResult.kpi.streakDays).toBe(0);
    expect(emptyResult.kpi.streakRecord).toBe(0);
    expect(emptyResult.kpi.adherenceRate).toBe(0);
    expect(emptyResult.kpi.adherenceChange).toBe(0);
    expect(emptyResult.kpi.pomodoroCompleted).toBe(0);
    expect(emptyResult.kpi.pomodoroDeepWorkHours).toBe(0);
    expect(emptyResult.kpi.pomodoroTargetRate).toBe(0);
    expect(emptyResult.activeRoadmaps).toEqual([]);
    expect(emptyResult.todayQueue).toEqual([]);
    expect(emptyResult.latestWeeklyReview).toBeNull();
    expect(emptyResult.latestMonthlyReview).toBeNull();
  });

  it('mapDashboardSummary trả về null cho periodic reviews khi trường là null hoặc thiếu id', () => {
    const mapped = mapDashboardSummary({
      latest_weekly_review: null,
      latest_monthly_review: {
        roadmap_id: 'rm-1',
        roadmap_title: 'Missing ID',
      },
    });
    expect(mapped.latestWeeklyReview).toBeNull();
    expect(mapped.latestMonthlyReview).toBeNull();
  });

  it('mapDashboardSummary ánh xạ learning_resources hợp lệ cho schedule_blocks và lọc bỏ URL không an toàn', () => {
    const mapped = mapDashboardSummary({
      schedule_blocks: [
        {
          id: 'sb-res-1',
          title: 'Học FastAPI Async',
          day_of_week: 2,
          day_label: 'T3',
          start_time: '19:00',
          end_time: '20:00',
          status: 'SCHEDULED',
          pomodoro_count: 2,
          duration_minutes: 60,
          learning_resources: [
            { title: 'FastAPI Docs', url: 'https://fastapi.tiangolo.com', type: 'DOCS' },
            { title: 'Bad Link', url: 'javascript:alert(1)', type: 'DOCS' },
          ],
        },
      ],
    });

    expect(mapped.scheduleBlocks[0].learningResources).toEqual([
      {
        title: 'FastAPI Docs',
        url: 'https://fastapi.tiangolo.com',
        type: 'DOCS',
        description: null,
      },
    ]);
  });

  it('loadSummary fallback an toàn về EMPTY_DASHBOARD_SUMMARY khi backend gặp lỗi', () => {
    service.loadSummary().subscribe((data) => {
      expect(data).toEqual(EMPTY_DASHBOARD_SUMMARY);
      expect(service.summary()).toEqual(EMPTY_DASHBOARD_SUMMARY);
    });

    const req = httpTesting.expectOne('/api/v1/evaluation/dashboard-summary');
    req.error(new ProgressEvent('error'));
  });

  it('bỏ qua phản hồi loadSummary() cũ đến sau và cập nhật chính xác isSummaryStale()', () => {
    const invalidation = TestBed.inject(EntityInvalidationService);
    invalidation.resetForTests();

    expect(service.isSummaryStale()).toBe(false);
    invalidation.invalidate('dashboard');
    expect(service.isSummaryStale()).toBe(true);

    service.loadSummary().subscribe();
    service.loadSummary().subscribe();

    const reqs = httpTesting.match('/api/v1/evaluation/dashboard-summary');
    expect(reqs).toHaveLength(2);
    expect(reqs[0].request.withCredentials).toBe(true);
    expect(reqs[1].request.withCredentials).toBe(true);

    reqs[1].flush(mockBackendResponse);
    expect(service.summary().kpi.streakDays).toBe(12);
    expect(service.isSummaryStale()).toBe(false);

    // Phản hồi cũ trả về sau không ghi đè dữ liệu mới
    reqs[0].flush({ kpi: { streak_days: 1 } });
    expect(service.summary().kpi.streakDays).toBe(12);
  });
});
