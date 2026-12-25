import { ComponentFixture, TestBed } from '@angular/core/testing';
import { HttpHeaders, provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { provideNoopAnimations } from '@angular/platform-browser/animations';
import { Router, provideRouter } from '@angular/router';
import { ConfirmationService, MessageService } from 'primeng/api';
import { vi } from 'vitest';
import { AppToastService } from '@core/services/app-toast.service';
import { AuthService } from '@core/services/auth.service';
import { TasksPageComponent } from './tasks-page.component';
import { RoadmapResponse, TaskResponse } from '../../models/task.model';

const makeTask = (overrides: Partial<TaskResponse> = {}): TaskResponse => ({
  id: 'tsk-01',
  roadmap_id: 'rd-01',
  milestone_id: 'ms-01',
  title: 'Nhiệm vụ kiểm thử Vitest',
  description: 'Mô tả nhiệm vụ học tập chuyên sâu',
  estimated_minutes: 60,
  learning_resources: [{ title: 'Tài liệu Clean Arch', url: 'https://example.com' }],
  learning_outcomes: ['Nắm rõ nguyên lý Dependency Inversion'],
  completion_criteria: 'Hoàn thành bài tập kiến trúc',
  scheduled_date: '2026-11-18',
  status: 'IN_PROGRESS',
  reschedule_count: 0,
  out_degree: 1,
  is_overdue: false,
  is_blocked: false,
  is_stalled: false,
  predecessor_ids: [],
  roadmap_title: 'Kiến trúc phần mềm',
  milestone_title: 'Hexagonal',
  created_at: '2026-11-18T00:00:00Z',
  updated_at: '2026-11-18T00:00:00Z',
  ...overrides,
});

const makeRoadmap = (overrides: Partial<RoadmapResponse> = {}): RoadmapResponse => ({
  id: 'rd-01',
  user_id: 'user-01',
  goal_id: 'goal-01',
  title: 'Kiến trúc phần mềm',
  status: 'ACTIVE',
  weekly_reschedule_budget: 3,
  weekly_reschedule_used: 1,
  weekly_reschedule_remaining: 2,
  is_dormant: false,
  idle_days: 0,
  reset_ritual_count: 0,
  created_at: '2026-11-01T00:00:00Z',
  updated_at: '2026-11-18T00:00:00Z',
  ...overrides,
});

describe('TasksPageComponent', () => {
  let component: TasksPageComponent;
  let fixture: ComponentFixture<TasksPageComponent>;
  let httpMock: HttpTestingController;
  let router: Router;
  let mockConfirmationService: { confirm: ReturnType<typeof vi.fn> };
  let mockMessageService: { add: ReturnType<typeof vi.fn> };

  beforeEach(async () => {
    mockConfirmationService = { confirm: vi.fn() };
    mockMessageService = { add: vi.fn() };

    await TestBed.configureTestingModule({
      imports: [TasksPageComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        provideNoopAnimations(),
        provideRouter([]),
        { provide: AuthService, useValue: { userTimezone: () => 'Asia/Ho_Chi_Minh' } },
        { provide: ConfirmationService, useValue: mockConfirmationService },
        { provide: MessageService, useValue: mockMessageService },
      ],
    }).compileComponents();

    fixture = TestBed.createComponent(TasksPageComponent);
    component = fixture.componentInstance;
    httpMock = TestBed.inject(HttpTestingController);
    router = TestBed.inject(Router);
  });

  afterEach(() => {
    httpMock.verify();
  });

  function flushInitial(
    tasks: TaskResponse[] = [],
    backlog: TaskResponse[] = [],
    roadmaps: RoadmapResponse[] = []
  ) {
    fixture.detectChanges();
    httpMock.expectOne('/api/v1/tasks').flush(tasks, {
      headers: new HttpHeaders({ 'X-Total-Count': String(tasks.length) }),
    });
    httpMock.expectOne('/api/v1/tasks/backlog').flush(backlog);
    httpMock.expectOne('/api/v1/roadmaps').flush(roadmaps);
    fixture.detectChanges();
  }

  it('giữ hộp chia nhỏ mở khi AI lỗi, rồi lưu các bước tự nhập và tải lại danh sách', () => {
    const long = makeTask({ id: 'long', estimated_minutes: 60, status: 'TODO' });
    flushInitial([long]);
    component.openMicroStepsDialog(long);
    component.onSuggestMicroSteps(long);
    httpMock
      .expectOne('/api/v1/tasks/long/micro-step-suggestions')
      .flush({ code: 'AI_UNAVAILABLE', message: 'AI đang bận' }, { status: 503, statusText: 'x' });
    expect(component.splittingTask()).toBe(long);
    expect(component.dialogError()?.message).toBe('AI đang bận');
    expect(component.suggestingMicroSteps()).toBe(false);

    const steps = [
      { title: 'A', description: null, estimated_minutes: 15 },
      { title: 'B', description: null, estimated_minutes: 20 },
    ];
    component.onSubmitMicroSteps({ taskId: 'long', steps });
    const split = httpMock.expectOne('/api/v1/tasks/long/micro-steps');
    expect(split.request.body).toEqual({ steps });
    split.flush({ steps: [makeTask({ id: 's1' }), makeTask({ id: 's2' })], original_task: long });
    httpMock.expectOne('/api/v1/tasks').flush([]);
    httpMock.expectOne('/api/v1/tasks/backlog').flush([]);
    expect(component.splittingTask()).toBeNull();
    expect(mockMessageService.add).toHaveBeenCalled();
  });

  it('xóa từ khóa và lượt tìm đang chờ mà giữ nguyên tab đã chọn', () => {
    flushInitial();
    vi.useFakeTimers();
    try {
      const el = fixture.nativeElement as HTMLElement;
      const tab = el.querySelector<HTMLButtonElement>('[data-testid="tab-scheduled"]')!;
      const input = el.querySelector<HTMLInputElement>('[data-testid="task-search-input"]')!;
      tab.click();
      input.value = 'Angular';
      input.dispatchEvent(new Event('input', { bubbles: true }));
      fixture.detectChanges();

      expect(el.querySelector('[data-testid="clear-filters-btn"]')).toBeNull();
      el.querySelector<HTMLButtonElement>('[data-testid="clear-search-btn"]')!.click();
      httpMock.expectOne('/api/v1/tasks').flush([]);
      vi.advanceTimersByTime(250);
      httpMock.expectNone((request) => request.params.has('search'));
      fixture.detectChanges();

      expect(input.value).toBe('');
      expect(el.querySelector('[data-testid="clear-search-btn"]')).toBeNull();
      expect(tab.getAttribute('aria-selected')).toBe('true');
    } finally {
      vi.useRealTimers();
    }
  });

  it('khởi tạo danh sách với dialog chi tiết đóng', () => {
    flushInitial();
    expect(component).toBeTruthy();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('Danh sách nhiệm vụ');
    expect(el.querySelector('[data-testid="task-attention-card"]')).toBeTruthy();
    expect(
      el.querySelectorAll(
        '[data-testid="tab-overdue"], [data-testid="tab-stalled"], [data-testid="tab-blocked"]'
      )
    ).toHaveLength(3);
    expect(el.querySelector('[data-testid="task-attention-card"] button')).toBeNull();
    expect(el.querySelector('[role="dialog"]')).toBeNull();
  });

  it('mở dialog khi chọn nhiệm vụ và trả focus về dòng khi đóng', () => {
    flushInitial([makeTask()]);
    const el = fixture.nativeElement as HTMLElement;
    const taskRow = el.querySelector<HTMLButtonElement>('[data-testid="task-row-select-btn"]')!;
    taskRow.click();
    fixture.detectChanges();

    const inspector = el.querySelector<HTMLElement>('[data-testid="task-inspector-dialog"] [role="dialog"]');
    expect(inspector?.textContent).toContain('Nhiệm vụ kiểm thử Vitest');
    expect(inspector?.querySelector('.p-dialog-footer a')?.getAttribute('href')).toBe('/workspace?taskId=tsk-01');
    expect(inspector?.querySelector('.p-dialog-footer [data-testid="inspector-reschedule-btn"]')).toBeTruthy();
    const close = inspector?.querySelector<HTMLButtonElement>('[aria-label="Đóng chi tiết nhiệm vụ"]');
    expect(close).toBeTruthy();
    const focus = vi.spyOn(taskRow, 'focus');
    close?.click();
    fixture.detectChanges();
    expect(component.inspectorOpen()).toBe(false);

    component.onInspectorHide();
    fixture.detectChanges();
    expect(el.querySelector('aside ff-task-inspector-panel')).toBeNull();
    expect(taskRow.getAttribute('aria-expanded')).toBe('false');
    expect(focus).toHaveBeenCalledOnce();
  });

  it('hiển thị 20 nhiệm vụ mỗi trang và về trang đầu khi đổi bộ lọc', () => {
    const tasks = Array.from({ length: 21 }, (_, index) => makeTask({ id: 'task-' + index, title: 'Bài học ' + (index + 1) }));
    flushInitial(tasks);
    const el = fixture.nativeElement as HTMLElement;
    const rows = () => el.querySelectorAll('[data-testid="task-queue-row"]');
    expect(rows()).toHaveLength(20);
    el.querySelector<HTMLButtonElement>('[data-testid="tasks-next-page"]')?.click();
    fixture.detectChanges();
    expect(rows()).toHaveLength(1);
    expect(rows()[0].textContent).toContain('Bài học 21');

    component.onTabChange('scheduled');
    fixture.detectChanges();
    expect(rows()).toHaveLength(20);
    expect(rows()[0].textContent).toContain('Bài học 1');
  });

  it('hiển thị empty state khi danh sách nhiệm vụ rỗng', () => {
    flushInitial();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('Hàng đợi nhiệm vụ đang trống');
    expect(el.querySelector('[data-testid="tasks-empty-state"]')?.querySelectorAll('button, a'))
      .toHaveLength(0);
  });

  it.each([
    ['backlog', 'Hàng chờ ưu tiên đang trống', 'backlog'],
    ['blocked', 'Không có nhiệm vụ bị chặn', 'blocked_only'],
    ['stalled', 'Không có nhiệm vụ đình trệ', 'stalled_only'],
    ['overdue', 'Không có nhiệm vụ quá hạn', 'overdue_only'],
    ['completed', 'Chưa có nhiệm vụ hoàn thành', 'status'],
    ['scheduled', 'Chưa có nhiệm vụ đã lên lịch', null],
  ] as const)(
    'hiển thị trạng thái trống của tab %s và giữ nút thêm ở đầu trang',
    (tab, title, requestFilter) => {
      flushInitial();
      component.onTabChange(tab);
      if (requestFilter === 'backlog') {
        httpMock.expectOne('/api/v1/tasks/backlog').flush([]);
      } else if (requestFilter) {
        const filterValue = requestFilter === 'status' ? 'COMPLETED' : 'true';
        httpMock.expectOne((request) =>
          request.url === '/api/v1/tasks' && request.params.get(requestFilter) === filterValue
        ).flush([]);
      }
      fixture.detectChanges();

      const el = fixture.nativeElement as HTMLElement;
      const empty = el.querySelector('[data-testid="tasks-empty-state"]');
      expect(empty?.textContent).toContain(title);
      expect(empty?.querySelectorAll('button, a')).toHaveLength(0);
      expect(el.querySelector('[data-testid="open-create-task-btn"]')).toBeTruthy();
    }
  );

  it('hiển thị hàng đợi nhiệm vụ, badge suy diễn OVERDUE/STALLED/BLOCKED và ngân sách tuần', () => {
    const task = makeTask({
      is_overdue: true,
      is_blocked: true,
      is_stalled: true,
      reschedule_count: 3,
      predecessor_ids: ['pred-1'],
    });
    flushInitial([task], [], [makeRoadmap()]);

    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('Nhiệm vụ kiểm thử Vitest');
    expect(el.textContent).toContain('Đang học');
    expect(el.textContent).toContain('60 phút');
    expect(el.textContent).toContain('Quá hạn');
    expect(el.textContent).toContain('Bị chặn (1)');
    expect(el.textContent).toContain('Đình trệ (3)');
    expect(el.textContent).toContain('1/3');
    expect(el.textContent).not.toContain('Dời lịch hợp lý bằng AI');
    expect(
      el.querySelector('[data-testid="tab-overdue"] span:last-child')?.textContent?.trim()
    ).toBe('1');
  });

  it('chuyển tab Backlog ưu tiên hiển thị hạng #1 từ /api/v1/tasks/backlog', () => {
    const backlogTask = makeTask({
      id: 'tsk-bl',
      title: 'Nhiệm vụ Backlog ưu tiên cao',
      scheduled_date: null,
      status: 'TODO',
      priority_rank: 1,
    });
    flushInitial([], [backlogTask]);

    component.onTabChange('backlog');
    httpMock.expectOne('/api/v1/tasks/backlog').flush([backlogTask]);
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('Nhiệm vụ Backlog ưu tiên cao');
    expect(el.textContent).toContain('#1');
  });

  it('nhấn nút Hủy dùng PrimeNG ConfirmationService thay vì window.confirm', () => {
    const task = makeTask();
    flushInitial([task]);

    const cancelBtn = (fixture.nativeElement as HTMLElement).querySelector(
      '[data-testid="row-cancel-btn"]'
    ) as HTMLButtonElement;
    cancelBtn.click();

    expect(mockConfirmationService.confirm).toHaveBeenCalledWith(
      expect.objectContaining({
        header: 'Xác nhận hủy nhiệm vụ',
      })
    );
  });

  it('nhấn MVS 10–15p gọi POST /api/v1/sessions/start với session_mode: MVS và điều hướng tới /workspace', () => {
    const navigateSpy = vi.spyOn(router, 'navigate').mockResolvedValue(true);
    const task = makeTask();
    flushInitial([task]);

    const mvsBtn = (fixture.nativeElement as HTMLElement).querySelector(
      '[data-testid="row-mvs-btn"]'
    ) as HTMLButtonElement;
    mvsBtn.click();

    const req = httpMock.expectOne('/api/v1/sessions/start');
    expect(req.request.method).toBe('POST');
    expect(req.request.body).toEqual({
      task_ids: ['tsk-01'],
      session_mode: 'MVS',
      planned_minutes: 15,
    });
    req.flush({ id: 'sess-mvs-1' });

    expect(navigateSpy).toHaveBeenCalledWith(['/workspace'], {
      queryParams: { taskId: 'tsk-01', mode: 'MVS' },
    });
  });

  it('hỏi xác nhận ConfirmDialog trước khi onRemoveDependency và chỉ xóa khi accept', () => {
    const task = makeTask({ predecessor_ids: ['pred-1'] });
    flushInitial([task]);

    component.onRemoveDependency({ taskId: 'tsk-01', predecessorId: 'pred-1' });
    expect(mockConfirmationService.confirm).toHaveBeenCalledWith(
      expect.objectContaining({
        header: 'Gỡ điều kiện tiên quyết?',
        acceptButtonStyleClass: 'p-button-danger',
      })
    );
    httpMock.expectNone('/api/v1/tasks/tsk-01/dependencies/pred-1');

    const callArg = mockConfirmationService.confirm.mock.calls.at(-1)?.[0] as {
      accept?: () => void;
    };
    callArg.accept?.();

    const delReq = httpMock.expectOne('/api/v1/tasks/tsk-01/dependencies/pred-1');
    expect(delReq.request.method).toBe('DELETE');
    delReq.flush(null);

    httpMock.expectOne('/api/v1/tasks').flush([makeTask({ predecessor_ids: [] })], {
      headers: new HttpHeaders({ 'X-Total-Count': '1' }),
    });
    httpMock.expectOne('/api/v1/tasks/backlog').flush([]);
  });

  it('bắn AppToastService.error khi refreshAll() lỗi trong lúc danh sách đã có nhiệm vụ', () => {
    const toast = TestBed.inject(AppToastService);
    const errorSpy = vi.spyOn(toast, 'error');
    const task = makeTask();
    flushInitial([task]);

    component.refreshAll();

    httpMock
      .expectOne('/api/v1/tasks')
      .flush({ detail: 'Lỗi kết nối máy chủ' }, { status: 503, statusText: 'Service Unavailable' });
    httpMock.expectOne('/api/v1/tasks/backlog').flush([]);
    httpMock.expectOne('/api/v1/roadmaps').flush([]);

    expect(errorSpy).toHaveBeenCalledWith(
      'Không thể làm mới danh sách',
      expect.stringContaining('Lỗi kết nối máy chủ'),
      expect.any(Object)
    );
  });

  it('dùng cùng dialog chi tiết trên viewport nhỏ', () => {
    const originalDescriptor = Object.getOwnPropertyDescriptor(window, 'innerWidth');
    Object.defineProperty(window, 'innerWidth', {
      configurable: true,
      writable: true,
      value: 375,
    });

    try {
      const task = makeTask();
      flushInitial([task]);

      component.onSelectTask(task);
      fixture.detectChanges();

      const el = fixture.nativeElement as HTMLElement;
      expect(component.inspectorOpen()).toBe(true);
      expect(component.anyDialogOpen()).toBe(true);
      expect(el.querySelector('[data-testid="mobile-inspector-drawer"]')).toBeNull();

      const dialogHost = el.querySelector('[data-testid="task-inspector-dialog"]');
      expect(dialogHost).toBeTruthy();
      const roleDialog = dialogHost?.querySelector('[role="dialog"]');
      expect(roleDialog).toBeTruthy();
      expect(dialogHost?.textContent).toContain('Chi tiết nhiệm vụ');

      expect(el.querySelector('aside ff-task-inspector-panel')).toBeNull();

      component.inspectorOpen.set(false);
      fixture.detectChanges();
      expect(component.inspectorOpen()).toBe(false);
    } finally {
      if (originalDescriptor) {
        Object.defineProperty(window, 'innerWidth', originalDescriptor);
      }
    }
  });
});
