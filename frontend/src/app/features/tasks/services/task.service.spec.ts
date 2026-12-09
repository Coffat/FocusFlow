import { TestBed } from '@angular/core/testing';
import { HttpErrorResponse, HttpHeaders, provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TaskService, parseTaskApiError } from './task.service';
import { TaskResponse } from '../models/task.model';
import { EntityInvalidationService } from '../../../core/services/entity-invalidation.service';
import { WorkspaceSessionService } from '../../../core/services/workspace-session.service';

const makeTask = (overrides: Partial<TaskResponse> = {}): TaskResponse => ({
  id: 'task-1',
  roadmap_id: 'rm-1',
  milestone_id: 'ms-1',
  title: 'Học FastAPI Async',
  description: 'Xây dựng router và dependency injection',
  estimated_minutes: 45,
  learning_resources: [],
  scheduled_date: '2026-11-18',
  status: 'TODO',
  reschedule_count: 0,
  is_overdue: false,
  is_blocked: false,
  is_stalled: false,
  predecessor_ids: [],
  created_at: '2026-11-18T00:00:00Z',
  updated_at: '2026-11-18T00:00:00Z',
  ...overrides,
});

describe('TaskService', () => {
  let service: TaskService;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [TaskService, provideHttpClient(), provideHttpClientTesting()],
    });
    service = TestBed.inject(TaskService);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify();
  });

  it('listTasks() gửi đầy đủ query params và đọc header X-Total-Count', () => {
    const task = makeTask({ is_overdue: true, is_stalled: true, is_blocked: true });
    let capturedTotal = 0;

    service
      .listTasks({
        roadmap_id: 'rm-1',
        milestone_id: 'ms-1',
        status: 'TODO',
        overdue_only: true,
        stalled_only: true,
        blocked_only: true,
        search: 'FastAPI',
      })
      .subscribe((res) => {
        capturedTotal = res.totalCount;
      });

    const req = httpMock.expectOne(
      (r) =>
        r.url === '/api/v1/tasks' &&
        r.params.get('roadmap_id') === 'rm-1' &&
        r.params.get('milestone_id') === 'ms-1' &&
        r.params.get('status') === 'TODO' &&
        r.params.get('overdue_only') === 'true' &&
        r.params.get('stalled_only') === 'true' &&
        r.params.get('blocked_only') === 'true' &&
        r.params.get('search') === 'FastAPI'
    );
    expect(req.request.method).toBe('GET');
    expect(req.request.withCredentials).toBe(true);
    req.flush([task], { headers: new HttpHeaders({ 'X-Total-Count': '42' }) });

    expect(capturedTotal).toBe(42);
  });

  it('loadTasks() và loadBacklogTasks() gọi API với withCredentials: true và cập nhật totalCount', () => {
    const task = makeTask();
    const backlog = makeTask({ id: 'task-2', scheduled_date: null, priority_rank: 1 });

    service.loadTasks('rm-1').subscribe();
    const listReq = httpMock.expectOne('/api/v1/tasks?roadmap_id=rm-1');
    expect(listReq.request.method).toBe('GET');
    expect(listReq.request.withCredentials).toBe(true);
    listReq.flush([task], { headers: new HttpHeaders({ 'X-Total-Count': '10' }) });

    service.loadBacklogTasks().subscribe();
    const backlogReq = httpMock.expectOne('/api/v1/tasks/backlog');
    expect(backlogReq.request.method).toBe('GET');
    expect(backlogReq.request.withCredentials).toBe(true);
    backlogReq.flush([backlog]);

    expect(service.tasks()).toHaveLength(1);
    expect(service.totalCount()).toBe(10);
    expect(service.backlogTasks()).toHaveLength(1);
  });

  it('createTask(), updateTask(), completeTask(), reopenTask(), rescheduleTask(), deleteTask() cập nhật state chuẩn xác', () => {
    const created = makeTask({ id: 'task-new', scheduled_date: null });
    service
      .createTask({
        roadmap_id: 'rm-1',
        milestone_id: 'ms-1',
        title: 'Học FastAPI Async',
        estimated_minutes: 45,
        confirm_soft_overflow: false,
      })
      .subscribe();
    const createReq = httpMock.expectOne('/api/v1/tasks');
    expect(createReq.request.method).toBe('POST');
    expect(createReq.request.withCredentials).toBe(true);
    createReq.flush(created);
    expect(service.tasks()[0].id).toBe('task-new');
    expect(service.backlogTasks()[0].id).toBe('task-new');

    const edited = { ...created, title: 'Học FastAPI Async Nâng Cao', estimated_minutes: 60 };
    service
      .updateTask('task-new', { title: 'Học FastAPI Async Nâng Cao', estimated_minutes: 60 })
      .subscribe();
    const patchReq = httpMock.expectOne('/api/v1/tasks/task-new');
    expect(patchReq.request.method).toBe('PATCH');
    patchReq.flush(edited);
    expect(service.tasks()[0].title).toBe('Học FastAPI Async Nâng Cao');
    expect(service.tasks()[0].estimated_minutes).toBe(60);

    const completed = { ...edited, status: 'COMPLETED' };
    service
      .completeTask('task-new', {
        takeaway: 'Nắm vững cơ chế dependency injection và async router trong FastAPI',
        self_confidence: 4,
      })
      .subscribe();
    const compReq = httpMock.expectOne('/api/v1/tasks/task-new/complete');
    expect(compReq.request.method).toBe('POST');
    compReq.flush(completed);
    expect(service.tasks()[0].status).toBe('COMPLETED');
    expect(service.backlogTasks()).toHaveLength(0);

    const reopened = { ...edited, status: 'TODO' };
    service.reopenTask('task-new').subscribe();
    const reopenReq = httpMock.expectOne('/api/v1/tasks/task-new/reopen');
    expect(reopenReq.request.method).toBe('POST');
    reopenReq.flush(reopened);
    expect(service.tasks()[0].status).toBe('TODO');

    const rescheduled = { ...reopened, scheduled_date: '2026-11-20', reschedule_count: 1 };
    service
      .rescheduleTask('task-new', {
        scheduled_date: '2026-11-20',
        allow_stalled_commitment: false,
        confirm_soft_overflow: false,
      })
      .subscribe();
    const reschedReq = httpMock.expectOne('/api/v1/tasks/task-new/reschedule');
    expect(reschedReq.request.method).toBe('POST');
    reschedReq.flush(rescheduled);
    expect(service.tasks()[0].scheduled_date).toBe('2026-11-20');

    const cancelled = { ...rescheduled, status: 'CANCELLED' };
    service.deleteTask('task-new').subscribe();
    const delReq = httpMock.expectOne('/api/v1/tasks/task-new');
    expect(delReq.request.method).toBe('DELETE');
    delReq.flush(cancelled);
    expect(service.tasks()[0].status).toBe('CANCELLED');
  });

  it('addDependency(), removeDependency(), triggerOverdueRecovery(), startMvsSession() gửi đúng endpoint và payload', () => {
    service
      .addDependency('task-2', { predecessor_id: 'task-1', is_mandatory: true })
      .subscribe();
    const addDepReq = httpMock.expectOne('/api/v1/tasks/task-2/dependencies');
    expect(addDepReq.request.method).toBe('POST');
    expect(addDepReq.request.body).toEqual({ predecessor_id: 'task-1', is_mandatory: true });
    addDepReq.flush({
      id: 'dep-1',
      predecessor_id: 'task-1',
      successor_id: 'task-2',
      roadmap_id: 'rm-1',
      is_mandatory: true,
      created_at: '2026-11-18T00:00:00Z',
    });

    service.removeDependency('task-2', 'task-1').subscribe();
    const delDepReq = httpMock.expectOne('/api/v1/tasks/task-2/dependencies/task-1');
    expect(delDepReq.request.method).toBe('DELETE');
    delDepReq.flush(null);

    service.triggerOverdueRecovery('rm-1').subscribe();
    const recoveryReq = httpMock.expectOne('/api/v1/roadmaps/rm-1/overdue-revise-jobs');
    expect(recoveryReq.request.method).toBe('POST');
    recoveryReq.flush({
      job_id: 'job-1',
      reservation_id: 'res-1',
      roadmap_id: 'rm-1',
      job_type: 'OVERDUE_RECOVERY',
      status: 'PENDING',
      stream_url: '/api/v1/roadmaps/jobs/job-1/stream',
      jobId: 'job-1',
      reservationId: 'res-1',
      streamUrl: '/api/v1/roadmaps/jobs/job-1/stream',
    });

    service.startMvsSession('task-1', 15).subscribe();
    const mvsReq = httpMock.expectOne('/api/v1/sessions/start');
    expect(mvsReq.request.method).toBe('POST');
    expect(mvsReq.request.body).toEqual({
      task_ids: ['task-1'],
      session_mode: 'MVS',
      planned_minutes: 15,
    });
    mvsReq.flush({ id: 'sess-1' });
  });

  it('bỏ qua phản hồi loadTasks() cũ đến sau khi đổi bộ lọc nhanh (stale-response protection)', () => {
    const staleTask = makeTask({ id: 'task-stale', title: 'Filter cũ' });
    const freshTask = makeTask({ id: 'task-fresh', title: 'Filter mới' });

    service.loadTasks('rm-old').subscribe();
    service.loadTasks('rm-new').subscribe();

    const oldReq = httpMock.expectOne('/api/v1/tasks?roadmap_id=rm-old');
    const newReq = httpMock.expectOne('/api/v1/tasks?roadmap_id=rm-new');

    newReq.flush([freshTask]);
    expect(service.tasks()).toEqual([freshTask]);

    oldReq.flush([staleTask]);
    expect(service.tasks()).toEqual([freshTask]);
  });

  it('tự động đồng bộ TaskService.tasks và backlogTasks khi hoàn thành task từ WorkspaceSessionService', () => {
    const invalidation = TestBed.inject(EntityInvalidationService);
    const workspaceService = TestBed.inject(WorkspaceSessionService);
    invalidation.resetForTests();

    const initialTask = makeTask({ id: 'task-sync-1', status: 'TODO', scheduled_date: null });
    service.tasks.set([initialTask]);
    service.backlogTasks.set([initialTask]);

    workspaceService.toggleTaskCompletion(initialTask).subscribe();
    const req = httpMock.expectOne('/api/v1/tasks/task-sync-1/complete');
    req.flush({ ...initialTask, status: 'COMPLETED', completed_at: '2026-11-21T08:00:00Z' });

    TestBed.tick();

    expect(service.tasks()[0].status).toBe('COMPLETED');
    expect(service.backlogTasks()).toHaveLength(0);
    expect(invalidation.versionFor('tasks')()).toBe(1);
    expect(invalidation.versionFor('schedule')()).toBe(1);
    expect(invalidation.versionFor('dashboard')()).toBe(1);
    expect(invalidation.versionFor('analytics')()).toBe(1);
  });

  it('parseTaskApiError() trả về thông điệp rõ ràng cho lỗi không xác định', () => {
    const parsed = parseTaskApiError(new Error('unknown'), 'Lỗi mặc định');
    expect(parsed.message).toBe('Lỗi mặc định');
    expect(parsed.isOffline).toBe(false);
  });

  it('parseTaskApiError() ưu tiên KNOWN_ERROR_MESSAGES khi body không có message, đọc X-Correlation-ID header và xử lý TimeoutError', () => {
    const cycleErr = new HttpErrorResponse({
      status: 400,
      url: '/api/v1/tasks/t-1/dependencies',
      headers: new HttpHeaders({ 'X-Correlation-ID': 'cid-task-cycle' }),
      error: { code: 'DEPENDENCY_CYCLE_DETECTED' },
    });

    const parsedCycle = parseTaskApiError(cycleErr);
    expect(parsedCycle.code).toBe('DEPENDENCY_CYCLE_DETECTED');
    expect(parsedCycle.correlationId).toBe('cid-task-cycle');
    expect(parsedCycle.message).toContain('vòng lặp thứ tự học trước–sau');

    const timeoutErr = new Error('Timeout has occurred');
    timeoutErr.name = 'TimeoutError';
    const parsedTimeout = parseTaskApiError(timeoutErr);
    expect(parsedTimeout.status).toBe(504);
    expect(parsedTimeout.code).toBe('REQUEST_TIMEOUT');
    expect(parsedTimeout.isTimeout).toBe(true);
    expect(parsedTimeout.isOffline).toBe(false);
  });
});
