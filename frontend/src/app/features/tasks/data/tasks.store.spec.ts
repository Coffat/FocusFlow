import { TestBed } from '@angular/core/testing';
import { HttpHeaders, provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TasksStore } from './tasks.store';
import { RoadmapResponse, TaskResponse } from '../models/task.model';

const makeTask = (overrides: Partial<TaskResponse> = {}): TaskResponse => ({
  id: 'task-1',
  roadmap_id: 'rm-1',
  milestone_id: 'ms-1',
  title: 'Học kiến trúc Hexagonal',
  description: 'Tìm hiểu Ports và Adapters',
  estimated_minutes: 60,
  learning_resources: [],
  scheduled_date: '2026-11-20',
  status: 'TODO',
  reschedule_count: 0,
  is_overdue: false,
  is_blocked: false,
  is_stalled: false,
  predecessor_ids: [],
  roadmap_title: 'Kiến trúc Backend',
  milestone_title: 'Nền tảng',
  out_degree: 0,
  created_at: '2026-11-18T00:00:00Z',
  updated_at: '2026-11-18T00:00:00Z',
  ...overrides,
});

const makeRoadmap = (overrides: Partial<RoadmapResponse> = {}): RoadmapResponse => ({
  id: 'rm-1',
  user_id: 'user-1',
  goal_id: 'goal-1',
  title: 'Kiến trúc Backend',
  status: 'ACTIVE',
  weekly_reschedule_budget: 3,
  weekly_reschedule_used: 2,
  weekly_reschedule_remaining: 1,
  created_at: '2026-11-01T00:00:00Z',
  updated_at: '2026-11-18T00:00:00Z',
  ...overrides,
});

describe('TasksStore', () => {
  let store: TasksStore;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [TasksStore, provideHttpClient(), provideHttpClientTesting()],
    });
    store = TestBed.inject(TasksStore);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify();
  });

  it('initialize() tải tasks, backlog, roadmaps và tính tabCounts + attentionSummary chính xác', () => {
    const tOverdue = makeTask({ id: 't-over', is_overdue: true });
    const tStalled = makeTask({ id: 't-stall', is_stalled: true, reschedule_count: 3 });
    const tBlocked = makeTask({ id: 't-block', is_blocked: true, predecessor_ids: ['t-over'] });
    const tDone = makeTask({ id: 't-done', status: 'COMPLETED' });
    const tBacklog = makeTask({ id: 't-back', scheduled_date: null, priority_rank: 1 });

    store.initialize().subscribe();
    httpMock
      .expectOne('/api/v1/tasks')
      .flush([tOverdue, tStalled, tBlocked, tDone], {
        headers: new HttpHeaders({ 'X-Total-Count': '4' }),
      });
    httpMock.expectOne('/api/v1/tasks/backlog').flush([tBacklog]);
    httpMock.expectOne('/api/v1/roadmaps').flush([makeRoadmap()]);

    expect(store.tabCounts()).toEqual({
      all: 4,
      overdue: 1,
      stalled: 1,
      blocked: 1,
      backlog: 1,
      scheduled: 3,
      completed: 1,
    });
    expect(store.totalCount()).toBe(4);

    const attention = store.attentionSummary();
    expect(attention.overdueCount).toBe(1);
    expect(attention.stalledCount).toBe(1);
    expect(attention.blockedCount).toBe(1);
    expect(attention.roadmapsWithOverdue).toHaveLength(1);
    expect(attention.activeBudgetRoadmaps[0].weeklyUsed).toBe(2);
    expect(attention.activeBudgetRoadmaps[0].weeklyBudget).toBe(3);
  });

  it('setActiveTab("overdue") gọi API với overdue_only=true và giữ nguyên tabCounts', () => {
    const tOverdue = makeTask({ id: 't-over', is_overdue: true });
    const tNormal = makeTask({ id: 't-norm', is_overdue: false });

    store.initialize().subscribe();
    httpMock.expectOne('/api/v1/tasks').flush([tOverdue, tNormal]);
    httpMock.expectOne('/api/v1/tasks/backlog').flush([]);
    httpMock.expectOne('/api/v1/roadmaps').flush([]);

    store.setActiveTab('overdue').subscribe();
    const req = httpMock.expectOne('/api/v1/tasks?overdue_only=true');
    req.flush([tOverdue], { headers: new HttpHeaders({ 'X-Total-Count': '1' }) });

    expect(store.activeTab()).toBe('overdue');
    expect(store.displayedTasks()).toHaveLength(1);
    expect(store.displayedTasks()[0].id).toBe('t-over');
    expect(store.totalCount()).toBe(1);
    expect(store.tabCounts().all).toBe(2);
  });

  it('resolvedPredecessorsForSelected và predecessorCandidatesForSelected lọc bỏ chính nó & tiền đề đã gắn', () => {
    const t1 = makeTask({ id: 't-1', title: 'Task tiền đề 1', status: 'COMPLETED' });
    const t2 = makeTask({
      id: 't-2',
      title: 'Task đang xem',
      is_blocked: false,
      predecessor_ids: ['t-1'],
    });
    const t3 = makeTask({ id: 't-3', title: 'Task ứng viên cùng lộ trình' });
    const tOtherRm = makeTask({ id: 't-4', roadmap_id: 'rm-other', title: 'Task lộ trình khác' });

    store.initialize().subscribe();
    httpMock.expectOne('/api/v1/tasks').flush([t1, t2, t3, tOtherRm]);
    httpMock.expectOne('/api/v1/tasks/backlog').flush([]);
    httpMock.expectOne('/api/v1/roadmaps').flush([]);

    store.selectTask('t-2');
    const resolved = store.resolvedPredecessorsForSelected();
    expect(resolved).toHaveLength(1);
    expect(resolved[0].title).toBe('Task tiền đề 1');
    expect(resolved[0].isCompleted).toBe(true);

    const candidates = store.predecessorCandidatesForSelected();
    expect(candidates.map((c) => c.id)).toEqual(['t-3']);
  });

  it('addDependency() lưu dependencyError rõ ràng khi backend báo DEPENDENCY_CYCLE_DETECTED', () => {
    const t1 = makeTask({ id: 't-1' });
    const t2 = makeTask({ id: 't-2' });

    store.initialize().subscribe();
    httpMock.expectOne('/api/v1/tasks').flush([t1, t2]);
    httpMock.expectOne('/api/v1/tasks/backlog').flush([]);
    httpMock.expectOne('/api/v1/roadmaps').flush([]);

    let failed = false;
    store.addDependency('t-1', { predecessor_id: 't-2', is_mandatory: true }).subscribe({
      error: () => {
        failed = true;
      },
    });

    const req = httpMock.expectOne('/api/v1/tasks/t-1/dependencies');
    req.flush(
      {
        code: 'DEPENDENCY_CYCLE_DETECTED',
        message: 'Phát hiện vòng lặp phụ thuộc trong DAG.',
      },
      { status: 400, statusText: 'Bad Request' }
    );

    expect(failed).toBe(true);
    expect(store.dependencyError()?.code).toBe('DEPENDENCY_CYCLE_DETECTED');
  });
});
