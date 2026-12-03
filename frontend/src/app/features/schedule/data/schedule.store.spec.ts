import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ScheduleStore } from './schedule.store';
import { ScheduleService } from '../services/schedule.service';
import { EntityInvalidationService } from '../../../core/services/entity-invalidation.service';
import { RoadmapStore } from '../../../core/stores/roadmap.store';
import { WeeklyScheduleResponse, getLocalMondayIso } from '../models/schedule.model';

describe('ScheduleStore', () => {
  let store: ScheduleStore;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [ScheduleStore, ScheduleService, provideHttpClient(), provideHttpClientTesting()],
    });
    store = TestBed.inject(ScheduleStore);
    httpMock = TestBed.inject(HttpTestingController);
    store.reset();
  });

  afterEach(() => {
    httpMock.verify();
  });

  it('bỏ qua phản hồi loadWeeklySchedule() cũ khi người dùng chuyển tuần nhanh', () => {
    const week0 = getLocalMondayIso(0);
    const week1 = getLocalMondayIso(1);

    store.loadWeeklySchedule().subscribe();
    store.navigateWeek(1).subscribe();

    const oldReq = httpMock.expectOne(`/api/v1/tasks/schedule/week?week_start=${week0}`);
    const newReq = httpMock.expectOne(`/api/v1/tasks/schedule/week?week_start=${week1}`);

    const resNew: WeeklyScheduleResponse = {
      week_start: week1,
      week_end: week1,
      items: [],
    };
    const resOld: WeeklyScheduleResponse = {
      week_start: week0,
      week_end: week0,
      items: [],
    };

    newReq.flush(resNew);
    expect(store.weeklyData()?.week_start).toBe(week1);

    oldReq.flush(resOld);
    expect(store.weeklyData()?.week_start).toBe(week1);
  });

  it('tính toán dayColumns, dayGroups và overdueRoadmapCounts từ WeeklyScheduleResponse', () => {
    const monday = getLocalMondayIso(0);
    store.loadWeeklySchedule().subscribe();

    const req = httpMock.expectOne(`/api/v1/tasks/schedule/week?week_start=${monday}`);
    req.flush({
      week_start: monday,
      week_end: monday,
      availability_mode: 'MODE_A',
      daily_capacity_minutes: 120,
      daily_capacity_by_day: { monday: 90 },
      items: [
        {
          block_id: 'blk-1',
          roadmap_id: 'rm-1',
          roadmap_title: 'Python Backend',
          roadmap_status: 'ACTIVE',
          official_schedule_id: 'os-1',
          task_id: 'tsk-1',
          sequence_in_task: 1,
          block_type: 'STUDY',
          block_date: monday,
          start_time: `${monday}T09:00:00`,
          end_time: `${monday}T10:00:00`,
          scheduled_duration_minutes: 60,
          block_status: 'SCHEDULED',
          sync_status: 'SYNCED',
          is_protected: true,
          task: {
            id: 'tsk-1',
            roadmap_id: 'rm-1',
            milestone_id: 'ms-1',
            title: 'Học FastAPI Async',
            estimated_minutes: 60,
            status: 'TODO',
            reschedule_count: 0,
            is_overdue: true,
            is_blocked: false,
            is_stalled: false,
            created_at: `${monday}T00:00:00Z`,
            updated_at: `${monday}T00:00:00Z`,
          },
        },
      ],
      external_busy_blocks: [
        {
          start_at: `${monday}T14:00:00`,
          end_at: `${monday}T15:00:00`,
          summary: 'Họp nhóm',
          source: 'GOOGLE_CALENDAR',
        },
      ],
    } satisfies WeeklyScheduleResponse);

    expect(store.dayColumns()).toHaveLength(7);
    expect(store.dayColumns()[0].capacityMinutes).toBe(90);
    expect(store.dayColumns()[0].scheduledMinutes).toBe(60);
    expect(store.dayGroups()).toHaveLength(1);
    expect(store.dayGroups()[0].busyBlocks).toHaveLength(1);
    expect(store.overdueRoadmapCounts()['rm-1']).toBe(1);
  });

  it('batchMoveTodayToBacklog(), pauseRoadmap() và resumeRoadmap() cập nhật store & invalidation', () => {
    const invalidation = TestBed.inject(EntityInvalidationService);
    const roadmapStore = TestBed.inject(RoadmapStore);
    invalidation.resetForTests();
    roadmapStore.reset();

    store.batchMoveTodayToBacklog(['tsk-1', 'tsk-1'], false).subscribe();
    const batchReq = httpMock.expectOne('/api/v1/tasks/batch-backlog');
    expect(batchReq.request.body.task_ids).toEqual(['tsk-1']);
    batchReq.flush({
      moved_tasks: [
        {
          id: 'tsk-1',
          roadmap_id: 'rm-1',
          milestone_id: 'ms-1',
          title: 'Task 1',
          estimated_minutes: 45,
          status: 'TODO',
          reschedule_count: 1,
          is_overdue: false,
          is_blocked: false,
          is_stalled: false,
          created_at: '2026-11-18T00:00:00Z',
          updated_at: '2026-11-18T00:00:00Z',
        },
      ],
      skipped_task_ids: [],
      skipped_reasons: {},
    });
    expect(invalidation.versionFor('dashboard')()).toBe(1);

    store.pauseRoadmap('rm-1', { reason: 'Nghỉ phép', confirm_soft_overflow: false }).subscribe();
    const pauseReq = httpMock.expectOne('/api/v1/roadmaps/rm-1/pause');
    expect(pauseReq.request.body).toEqual({ reason: 'Nghỉ phép', confirm_soft_overflow: false });
    pauseReq.flush({
      id: 'rm-1',
      user_id: 'u-1',
      goal_id: 'g-1',
      title: 'Python',
      status: 'PAUSED',
      weekly_reschedule_budget: 3,
      weekly_reschedule_used: 0,
      weekly_reschedule_remaining: 3,
      created_at: '2026-11-01T00:00:00Z',
      updated_at: '2026-11-18T00:00:00Z',
    });
    expect(store.pausedRoadmaps().map((r) => r.id)).toEqual(['rm-1']);

    store.resumeRoadmap('rm-1', { confirm_soft_overflow: true }).subscribe();
    const resumeReq = httpMock.expectOne('/api/v1/roadmaps/rm-1/resume');
    expect(resumeReq.request.body).toEqual({ confirm_soft_overflow: true });
    resumeReq.flush({
      id: 'rm-1',
      user_id: 'u-1',
      goal_id: 'g-1',
      title: 'Python',
      status: 'ACTIVE',
      weekly_reschedule_budget: 3,
      weekly_reschedule_used: 0,
      weekly_reschedule_remaining: 3,
      created_at: '2026-11-01T00:00:00Z',
      updated_at: '2026-11-19T00:00:00Z',
    });
    expect(store.activeRoadmaps().map((r) => r.id)).toEqual(['rm-1']);
    expect(invalidation.versionFor('dashboard')()).toBe(3);
  });

  it('lưu softOverflowWarnings vào error() khi pauseRoadmap() gặp 409 SOFT_OVERFLOW_CONFIRMATION_REQUIRED', () => {
    let errored = false;
    store.pauseRoadmap('rm-1', { confirm_soft_overflow: false }).subscribe({
      error: () => {
        errored = true;
      },
    });

    const req = httpMock.expectOne('/api/v1/roadmaps/rm-1/pause');
    req.flush(
      {
        code: 'SOFT_OVERFLOW_CONFIRMATION_REQUIRED',
        overflow_minutes: 15,
        soft_overflow_warnings: [
          {
            task_index: 0,
            task_title: 'Task cuối ngày',
            scheduled_date: '2026-12-02',
            overflow_minutes: 15,
            message: 'Tràn 15 phút',
          },
        ],
      },
      { status: 409, statusText: 'Conflict' }
    );

    expect(errored).toBe(true);
    expect(store.error()?.code).toBe('SOFT_OVERFLOW_CONFIRMATION_REQUIRED');
    expect(store.error()?.softOverflowWarnings).toHaveLength(1);
    expect(store.error()?.overflowMinutes).toBe(15);
  });

  it('rotateWebcalToken() lưu URL một lần trong bộ nhớ và clearRevealedWebcalUrl() xóa sạch (NFR-SEC-004)', () => {
    store.rotateWebcalToken().subscribe();
    httpMock.expectOne('/api/v1/account/calendar/webcal/rotate').flush({
      webcal_url: 'webcal://focusflow.app/api/v1/feeds/one-time-token.ics',
      feed_url: 'https://focusflow.app/api/v1/feeds/one-time-token.ics',
      rotated_at: '2026-11-18T08:00:00Z',
    });

    expect(store.revealedWebcalUrl()).toContain('one-time-token.ics');
    expect(store.webcalStatus()?.has_active_token).toBe(true);

    store.clearRevealedWebcalUrl();
    expect(store.revealedWebcalUrl()).toBeNull();
  });
});
