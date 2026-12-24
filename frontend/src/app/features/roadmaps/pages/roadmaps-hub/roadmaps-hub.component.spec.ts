import { describe, it, expect, beforeEach, vi, type Mock } from 'vitest';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { By } from '@angular/platform-browser';
import { HttpErrorResponse, provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { provideRouter, Router, ActivatedRoute } from '@angular/router';
import { provideNoopAnimations } from '@angular/platform-browser/animations';
import { signal } from '@angular/core';
import { of, throwError } from 'rxjs';
import { ConfirmationService, MessageService } from 'primeng/api';
import { RoadmapsHubComponent } from './roadmaps-hub.component';
import { RoadmapService, RoadmapTaskProgress } from '../../data/roadmap.service';
import { AuthService } from '@core/services/auth.service';
import { AvailabilityService } from '@core/services/availability.service';
import { CalendarIntegrationService } from '@core/services/calendar-integration.service';
import { RoadmapResponse } from '../../models/roadmap.model';
import { RoadmapWizardHostComponent } from '../../ui/dialogs/roadmap-wizard-host/roadmap-wizard-host.component';

describe('RoadmapsHubComponent', () => {
  let component: RoadmapsHubComponent;
  let fixture: ComponentFixture<RoadmapsHubComponent>;
  let mockCalendarService: {
    connection: ReturnType<typeof signal<any>>;
    isConnected: ReturnType<typeof signal<boolean>>;
    isLoading: ReturnType<typeof signal<boolean>>;
    loadStatus: Mock<() => any>;
  };
  let mockAvailabilityService: {
    profile: ReturnType<typeof signal<any>>;
    hasConfiguredAvailability: Mock<() => boolean>;
    loadMyAvailability: Mock<(cb?: any) => void>;
    checkPrerequisites: Mock<(cb: (ready: boolean) => void) => void>;
  };
  let mockRoadmapService: {
    roadmaps: ReturnType<typeof signal<RoadmapResponse[]>>;
    loading: ReturnType<typeof signal<boolean>>;
    loadRoadmaps: ReturnType<typeof vi.fn>;
    taskProgress: ReturnType<typeof signal<ReadonlyMap<string, RoadmapTaskProgress> | null>>;
    loadTaskProgress: ReturnType<typeof vi.fn>;
    pauseRoadmap: ReturnType<typeof vi.fn>;
    resumeRoadmap: ReturnType<typeof vi.fn>;
    archiveRoadmap: ReturnType<typeof vi.fn>;
  };

  const mockRoadmaps: RoadmapResponse[] = [
    {
      id: 'rm-1',
      user_id: 'usr-1',
      goal_id: 'goal-1',
      title: 'Master FastAPI & Hexagonal Architecture',
      description: 'Chinh phục kiến trúc phân lớp Ports & Adapters.',
      status: 'ACTIVE',
      start_date: '2026-10-01',
      target_date: '2026-12-31',
      weekly_reschedule_budget: 3,
      weekly_reschedule_used: 0,
      weekly_reschedule_remaining: 3,
      is_dormant: false,
      idle_days: 0,
      reset_ritual_count: 0,
      created_at: '2026-10-01T00:00:00Z',
      updated_at: '2026-10-15T00:00:00Z',
    },
    {
      id: 'rm-2',
      user_id: 'usr-1',
      goal_id: 'goal-2',
      title: 'AWS Certified Solutions Architect',
      description: 'Nắm vững VPC, IAM, EC2, S3, RDS.',
      status: 'PAUSED',
      start_date: '2026-08-01',
      target_date: '2026-11-30',
      weekly_reschedule_budget: 3,
      weekly_reschedule_used: 0,
      weekly_reschedule_remaining: 3,
      is_dormant: false,
      idle_days: 0,
      reset_ritual_count: 0,
      created_at: '2026-08-01T00:00:00Z',
      updated_at: '2026-09-01T00:00:00Z',
    },
    {
      id: 'rm-3',
      user_id: 'usr-1',
      goal_id: 'goal-3',
      title: 'Frontend Modernization với Angular 19',
      description: 'Xây dựng Single Page App với Standalone.',
      status: 'COMPLETED',
      start_date: '2026-06-01',
      target_date: '2026-09-10',
      weekly_reschedule_budget: 3,
      weekly_reschedule_used: 0,
      weekly_reschedule_remaining: 3,
      is_dormant: false,
      idle_days: 0,
      reset_ritual_count: 0,
      created_at: '2026-06-01T00:00:00Z',
      updated_at: '2026-09-10T00:00:00Z',
    },
  ];

  let roadmapsSignal: ReturnType<typeof signal<RoadmapResponse[]>>;
  let loadingSignal: ReturnType<typeof signal<boolean>>;

  it('xếp lộ trình đang học đầu danh sách và hiển thị các lối tạo nhanh', () => {
    roadmapsSignal.set([mockRoadmaps[1], mockRoadmaps[0], mockRoadmaps[2]]);
    fixture.detectChanges();

    expect(component.filteredRoadmaps().map(roadmap => roadmap.id)).toEqual(['rm-1', 'rm-2', 'rm-3']);
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelectorAll('[data-testid^="hub-starter-template-btn-"]'))
      .toHaveLength(component.starterTemplates.length);
    expect(el.querySelector('[data-testid="hub-dashed-create-card"]')).toBeNull();
  });

  beforeEach(async () => {
    roadmapsSignal = signal<RoadmapResponse[]>(mockRoadmaps);
    loadingSignal = signal<boolean>(false);

    mockRoadmapService = {
      roadmaps: roadmapsSignal,
      loading: loadingSignal,
      loadRoadmaps: vi.fn(),
      taskProgress: signal<ReadonlyMap<string, RoadmapTaskProgress> | null>(null),
      loadTaskProgress: vi.fn(),
      pauseRoadmap: vi.fn().mockReturnValue(of({ id: 'rm-1', status: 'PAUSED' })),
      resumeRoadmap: vi.fn().mockReturnValue(of({ id: 'rm-2', status: 'ACTIVE' })),
      archiveRoadmap: vi.fn(),
    };

    mockCalendarService = {
      connection: signal({ connected: false, provider: 'GOOGLE', sync_status: 'IDLE' }),
      isConnected: signal(false),
      isLoading: signal(false),
      loadStatus: vi.fn().mockReturnValue(of({ connected: false, provider: 'GOOGLE', sync_status: 'IDLE' })),
    };

    mockAvailabilityService = {
      profile: signal({ id: 'avail-1', user_id: 'usr-1' }),
      hasConfiguredAvailability: vi.fn().mockReturnValue(true),
      loadMyAvailability: vi.fn((cb) => cb?.({ id: 'avail-1' })),
      checkPrerequisites: vi.fn((cb: (ready: boolean) => void) => {
        if (!mockAvailabilityService.profile()) {
          mockAvailabilityService.loadMyAvailability();
        }
        const ready = mockCalendarService.isConnected() || mockAvailabilityService.hasConfiguredAvailability();
        cb(ready);
      }),
    };

    const mockAuthService = {
      currentUser: signal({
        id: 'usr-1',
        email: 'hoang@focusflow.ai',
        fullName: 'Minh Hoàng',
        role: 'Sinh viên SE',
        tier: 'PRO',
        createdAt: '2026-01-01',
      }),
    };

    await TestBed.configureTestingModule({
      imports: [RoadmapsHubComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        provideRouter([]),
        provideNoopAnimations(),
        ConfirmationService,
        MessageService,
        { provide: RoadmapService, useValue: mockRoadmapService },
        { provide: AuthService, useValue: mockAuthService },
        { provide: AvailabilityService, useValue: mockAvailabilityService },
        { provide: CalendarIntegrationService, useValue: mockCalendarService },
      ],
    }).compileComponents();

    fixture = TestBed.createComponent(RoadmapsHubComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('nên khởi tạo thành công component', () => {
    expect(component).toBeTruthy();
    expect(component.totalCount()).toBe(3);
    expect(component.activeCount()).toBe(1);
    expect(component.pausedCount()).toBe(1);
    expect(component.completedCount()).toBe(1);
  });

  it('hiển thị tiến độ task thật trên thẻ, giống số liệu ở dashboard', () => {
    expect(mockRoadmapService.loadTaskProgress).toHaveBeenCalled();
    mockRoadmapService.taskProgress.set(new Map([['rm-1', { completedTasks: 3, totalTasks: 9 }]]));
    fixture.detectChanges();

    const cards = (fixture.nativeElement as HTMLElement).querySelectorAll('app-roadmap-card');
    expect(cards[0].textContent).toContain('33.3%');
    expect(cards[0].textContent).toContain('(3/9 Tasks)');
    // Đã tải xong nhưng lộ trình chưa có task nào
    expect(cards[1].textContent).toContain('(0/0 Tasks)');
  });

  it('không hiện 0% (0/0 Tasks) khi chưa có số liệu tiến độ', () => {
    const card = (fixture.nativeElement as HTMLElement).querySelector('app-roadmap-card');
    expect(card?.textContent).not.toContain('0/0 Tasks');
    expect(card?.textContent).toContain('Chưa có số liệu');
  });

  it('nên tính toán chữ cái đầu của người dùng chính xác', () => {
    expect(component.userInitials()).toBe('MH');
  });

  it('nên lọc lộ trình theo trạng thái đúng', () => {
    component.setFilter('ACTIVE');
    fixture.detectChanges();
    expect(component.filteredRoadmaps().length).toBe(1);
    expect(component.filteredRoadmaps()[0].id).toBe('rm-1');

    component.setFilter('PAUSED');
    fixture.detectChanges();
    expect(component.filteredRoadmaps().length).toBe(1);
    expect(component.filteredRoadmaps()[0].id).toBe('rm-2');

    component.setFilter('COMPLETED');
    fixture.detectChanges();
    expect(component.filteredRoadmaps().length).toBe(1);
    expect(component.filteredRoadmaps()[0].id).toBe('rm-3');

    component.setFilter('ALL');
    fixture.detectChanges();
    expect(component.filteredRoadmaps().length).toBe(3);
  });

  it('nên lọc theo từ khóa tìm kiếm chính xác', () => {
    component.onSearchChange('FastAPI');
    fixture.detectChanges();
    expect(component.filteredRoadmaps().length).toBe(1);
    expect(component.filteredRoadmaps()[0].title).toContain('FastAPI');

    component.onSearchChange('Không tồn tại');
    fixture.detectChanges();
    expect(component.filteredRoadmaps().length).toBe(0);
  });

  it('nên chuyển đổi giữa dạng Grid và List', () => {
    expect(component.viewMode()).toBe('grid');
    component.setViewMode('list');
    expect(component.viewMode()).toBe('list');
  });

  it('nên hiển thị Empty State cùng 3 starter templates khi không có lộ trình nào', () => {
    roadmapsSignal.set([]);
    fixture.detectChanges();

    expect(component.totalCount()).toBe(0);
    const compiled = fixture.nativeElement as HTMLElement;
    expect(compiled.textContent).toContain('Chưa có lộ trình học tập nào');
    expect(compiled.textContent).toContain('FastAPI & Microservices');
    expect(compiled.textContent).toContain('AWS Solutions Architect');
    expect(compiled.textContent).toContain('IELTS Academic Band 7.5');
  });

  it('nên mở RoadmapWizardHostComponent ở Bước 1 khi bấm nút Khởi tạo Lộ trình Mới với AI', () => {
    expect(component.wizardOpen()).toBe(false);
    component.openCreateWizard(1);
    expect(component.wizardOpen()).toBe(true);
    expect(component.wizardStep()).toBe(1);
  });

  it('nên mở RoadmapWizardHostComponent điền sẵn dữ liệu khi chọn Starter Template', () => {
    component.onSelectTemplate({
      id: 'aws-solutions-architect',
      title: 'AWS Solutions Architect',
      subtitle: 'Cloud',
      categoryTag: 'Cloud Arch',
      weeksCount: 8,
      tasksCount: 56,
      knowledgeLevel: 'BEGINNER',
      hoursPerWeek: 8,
      tags: ['AWS'],
    });

    expect(component.wizardOpen()).toBe(true);
    expect(component.wizardInitialTitle()).toBe('AWS Solutions Architect');
    expect(component.wizardInitialLevel()).toBe('BEGINNER');
    expect(component.wizardInitialWeeklyHours()).toBe(8);
  });

  it('nên trích xuất tags phù hợp từ tiêu đề lộ trình', () => {
    const tags = component.getTags(mockRoadmaps[0]);
    expect(tags).toContain('Backend');
    expect(tags).toContain('Python');
  });

  it('nên mở PrimeNG Pause Dialog với ngày mặc định khi bấm tạm dừng lộ trình', () => {
    expect(component.lifecycleDialogs().pauseDialogOpen()).toBe(false);
    component.onPauseRoadmap('rm-1');
    fixture.detectChanges();

    expect(component.lifecycleDialogs().pauseDialogOpen()).toBe(true);
    expect(component.lifecycleDialogs().pauseRoadmapId()).toBe('rm-1');
    expect(component.lifecycleDialogs().pauseRoadmapTitle()).toBe('Master FastAPI & Hexagonal Architecture');
    expect(component.lifecycleDialogs().pauseDateValidationError()).toBeNull();
  });

  it('hỗ trợ xác nhận 2 bước Soft Overflow khi tạm dừng lộ trình từ Pause Dialog', () => {
    const messageService = TestBed.inject(MessageService);
    const addSpy = vi.spyOn(messageService, 'add');

    mockRoadmapService.pauseRoadmap
      .mockReturnValueOnce(
        throwError(
          () =>
            new HttpErrorResponse({
              status: 409,
              error: {
                code: 'SOFT_OVERFLOW_CONFIRMATION_REQUIRED',
                overflow_minutes: 15,
                soft_overflow_warnings: [
                  {
                    task_index: 0,
                    task_title: 'Lab Docker Compose',
                    scheduled_date: '2026-12-05',
                    overflow_minutes: 15,
                    message: 'Tràn 15 phút',
                  },
                ],
              },
            })
        )
      )
      .mockReturnValueOnce(
        of({
          id: 'rm-1',
          title: 'Master FastAPI & Hexagonal Architecture',
          status: 'PAUSED',
          target_date: '2026-12-31',
          domino_shift_summary: {
            mode: 'PAUSE',
            affected_tasks_count: 5,
            affected_blocks_count: 5,
            available_days_shifted: 7,
            total_shifted_minutes: 300,
            projected_end_date: '2027-01-06',
            deadline_exceeded: true,
            protected_blocks_shifted_count: 1,
            soft_overflow_applied: true,
          },
        })
      );

    component.onPauseRoadmap('rm-1');
    component.lifecycleDialogs().onConfirmPause();

    expect(component.lifecycleDialogs().pauseDialogOpen()).toBe(true);
    expect(component.lifecycleDialogs().pauseSoftOverflowWarnings()).toHaveLength(1);
    expect(component.lifecycleDialogs().isPauseSubmitDisabled()).toBe(true);

    component.lifecycleDialogs().pauseSoftOverflowConfirmed.set(true);
    expect(component.lifecycleDialogs().isPauseSubmitDisabled()).toBe(false);

    component.lifecycleDialogs().onConfirmPause();
    expect(mockRoadmapService.pauseRoadmap).toHaveBeenLastCalledWith(
      'rm-1',
      expect.objectContaining({ confirm_soft_overflow: true })
    );
    expect(component.lifecycleDialogs().pauseDialogOpen()).toBe(false);
    expect(component.dominoOverrun()).not.toBeNull();
    expect(addSpy).not.toHaveBeenCalled();
  });

  it('nên mở AdaptationModalDialogComponent (SCR-08) khi bấm kích hoạt lại / tái cân bằng Domino Shift', () => {
    expect(component.lifecycleDialogs().adaptationModalOpen()).toBe(false);
    component.onResumeRoadmap('rm-2');
    expect(component.lifecycleDialogs().adaptationModalOpen()).toBe(true);
    expect(component.lifecycleDialogs().adaptationRoadmapId()).toBe('rm-2');
    expect(component.lifecycleDialogs().adaptationRoadmapTitle()).toBe('AWS Certified Solutions Architect');
  });

  it('không hiển thị nút header Mở lại & dời lịch và không fallback sang lộ trình ACTIVE khi kích hoạt lại', () => {
    roadmapsSignal.set([mockRoadmaps[0], mockRoadmaps[2]]);
    fixture.detectChanges();

    expect(component.pausedCount()).toBe(0);
    const compiled = fixture.nativeElement as HTMLElement;
    const headerBtn = compiled.querySelector('[data-testid="hub-open-adaptation-btn"]');
    expect(headerBtn).toBeNull();

    component.onResumeRoadmap('khong-ton-tai');
    expect(component.lifecycleDialogs().adaptationModalOpen()).toBe(false);
    expect(component.lifecycleDialogs().adaptationRoadmapId()).toBeNull();

    component.onResumeRoadmap('rm-1');
    expect(component.lifecycleDialogs().adaptationModalOpen()).toBe(false);
    expect(component.lifecycleDialogs().adaptationRoadmapId()).toBeNull();
  });

  it('409 SOFT_OVERFLOW_CONFIRMATION_REQUIRED với soft_overflow_warnings rỗng vẫn hiển thị checkbox xác nhận cho Pause và Resume', () => {
    mockRoadmapService.pauseRoadmap
      .mockReturnValueOnce(
        throwError(
          () =>
            new HttpErrorResponse({
              status: 409,
              error: {
                code: 'SOFT_OVERFLOW_CONFIRMATION_REQUIRED',
                soft_overflow_warnings: [],
              },
            })
        )
      )
      .mockReturnValueOnce(
        of({
          id: 'rm-1',
          title: 'Master FastAPI & Hexagonal Architecture',
          status: 'PAUSED',
        })
      );

    component.onPauseRoadmap('rm-1');
    fixture.detectChanges();
    component.lifecycleDialogs().onConfirmPause();
    fixture.detectChanges();

    expect(component.lifecycleDialogs().pauseSoftOverflowRequired()).toBe(true);
    expect(component.lifecycleDialogs().pauseSoftOverflowWarnings()).toHaveLength(0);
    expect(component.lifecycleDialogs().isPauseSubmitDisabled()).toBe(true);

    const pauseCheckbox = document.querySelector(
      '[data-testid="hub-pause-soft-overflow-checkbox"]'
    ) as HTMLInputElement | null;
    expect(document.querySelector('[data-testid="hub-pause-soft-overflow-panel"]')).toBeTruthy();
    expect(pauseCheckbox).toBeTruthy();

    pauseCheckbox!.click();
    fixture.detectChanges();

    expect(component.lifecycleDialogs().pauseSoftOverflowConfirmed()).toBe(true);
    expect(component.lifecycleDialogs().isPauseSubmitDisabled()).toBe(false);

    component.lifecycleDialogs().onConfirmPause();
    expect(mockRoadmapService.pauseRoadmap).toHaveBeenLastCalledWith(
      'rm-1',
      expect.objectContaining({ confirm_soft_overflow: true })
    );
    expect(component.lifecycleDialogs().pauseSoftOverflowRequired()).toBe(false);

    // Resume flow with empty soft_overflow_warnings
    mockRoadmapService.resumeRoadmap.mockReturnValueOnce(
      throwError(
        () =>
          new HttpErrorResponse({
            status: 409,
            error: {
              code: 'SOFT_OVERFLOW_CONFIRMATION_REQUIRED',
              soft_overflow_warnings: [],
            },
          })
      )
    );

    component.onResumeRoadmap('rm-2');
    fixture.detectChanges();
    component.lifecycleDialogs().onConfirmAdaptation({
      roadmapId: 'rm-2',
      strategy: 'DOMINO_SHIFT',
      confirmSoftOverflow: false,
    });
    fixture.detectChanges();

    expect(component.lifecycleDialogs().adaptationSoftOverflowRequired()).toBe(true);
    expect(component.lifecycleDialogs().adaptationSoftOverflowWarnings()).toHaveLength(0);
    expect(document.querySelector('[data-testid="adaptation-soft-overflow-panel"]')).toBeTruthy();
    expect(document.querySelector('[data-testid="adaptation-soft-overflow-checkbox"]')).toBeTruthy();
  });

  it('nên kích hoạt ConfirmationService khi lưu trữ lộ trình', () => {
    const confirmationService = TestBed.inject(ConfirmationService);
    const confirmSpy = vi.spyOn(confirmationService, 'confirm');
    component.onArchiveRoadmap('rm-1');
    expect(confirmSpy).toHaveBeenCalled();
  });

  describe('Kiểm tra tiền điều kiện Thời gian rảnh & Auto-open', () => {
    it('bật PrerequisiteAvailabilityDialogComponent khi chưa có thời gian rảnh và bấm Tạo lộ trình mới', () => {
      mockAvailabilityService.hasConfiguredAvailability.mockReturnValue(false);

      component.openCreateWizard(1);
      fixture.detectChanges();

      expect(component.prerequisiteDialogOpen()).toBe(true);
      expect(component.wizardOpen()).toBe(false);
    });

    it('bật PrerequisiteAvailabilityDialogComponent khi chưa có thời gian rảnh và chọn Starter Template', () => {
      mockAvailabilityService.hasConfiguredAvailability.mockReturnValue(false);

      component.onSelectTemplate({
        id: 'tpl-1',
        title: 'Python Core',
        subtitle: 'From zero to hero',
        categoryTag: 'Backend',
        weeksCount: 8,
        tasksCount: 20,
        tags: ['Python'],
        hoursPerWeek: 10,
        knowledgeLevel: 'BEGINNER',
      });
      fixture.detectChanges();

      expect(component.prerequisiteDialogOpen()).toBe(true);
      expect(component.wizardOpen()).toBe(false);
    });

    it('gọi loadMyAvailability nếu profile() là null trước khi kiểm tra tiền điều kiện', () => {
      mockAvailabilityService.profile.set(null);
      mockAvailabilityService.hasConfiguredAvailability.mockReturnValue(false);

      component.openCreateWizard(1);

      expect(mockAvailabilityService.loadMyAvailability).toHaveBeenCalled();
      expect(component.prerequisiteDialogOpen()).toBe(true);
      expect(component.wizardOpen()).toBe(false);
    });

    it('mở Wizard trực tiếp khi đã cấu hình thời gian rảnh hợp lệ', () => {
      mockAvailabilityService.profile.set({ id: 'avail-1' });
      mockAvailabilityService.hasConfiguredAvailability.mockReturnValue(true);

      component.openCreateWizard(1);

      expect(component.prerequisiteDialogOpen()).toBe(false);
      expect(component.wizardOpen()).toBe(true);
      expect(component.wizardStep()).toBe(1);
    });

    it('tự động mở Wizard và dọn query param khi queryParam có autoOpen=true', () => {
      const route = TestBed.inject(ActivatedRoute);
      const router = TestBed.inject(Router);
      const navigateSpy = vi.spyOn(router, 'navigate').mockResolvedValue(true);

      vi.spyOn(route.snapshot.queryParamMap, 'get').mockImplementation((k: string) => {
        if (k === 'autoOpen') return 'true';
        return null;
      });
      route.snapshot.queryParams = { autoOpen: 'true' };

      mockAvailabilityService.hasConfiguredAvailability.mockReturnValue(true);

      component.ngOnInit();

      expect(component.wizardOpen()).toBe(true);
      expect(navigateSpy).toHaveBeenCalledWith([], {
        relativeTo: route,
        queryParams: {},
        replaceUrl: true,
      });
    });

    it('khi Google Calendar isConnected === true (dù chưa có profile lịch rảnh), checkPrerequisites trả về true và mở thẳng Wizard tạo lộ trình', () => {
      mockAvailabilityService.profile.set(null);
      mockCalendarService.isConnected.set(true);
      mockAvailabilityService.hasConfiguredAvailability.mockReturnValue(false);

      component.openCreateWizard(1);
      fixture.detectChanges();

      expect(component.prerequisiteDialogOpen()).toBe(false);
      expect(component.wizardOpen()).toBe(true);
      expect(component.wizardStep()).toBe(1);
    });
  });

  describe('FE-API-03: Xử lý lỗi HTTP trung thực cho Resume, Pause và Archive', () => {
    it('executeResume gặp lỗi HTTP -> giữ modal mở, giữ nguyên trạng thái PAUSED, chỉ hiện thông báo trong modal (không toast trùng)', () => {
      const messageService = TestBed.inject(MessageService);
      const addSpy = vi.spyOn(messageService, 'add');

      mockRoadmapService.resumeRoadmap.mockReturnValue(
        throwError(
          () =>
            new HttpErrorResponse({
              status: 500,
              statusText: 'Internal Server Error',
              error: { message: 'Lỗi máy chủ khi kích hoạt lại lộ trình.' },
            })
        )
      );

      component.onResumeRoadmap('rm-2');
      component.lifecycleDialogs().onConfirmAdaptation({
        roadmapId: 'rm-2',
        strategy: 'DOMINO_SHIFT',
        confirmSoftOverflow: false,
      });

      const target = roadmapsSignal().find(r => r.id === 'rm-2');
      expect(target?.status).toBe('PAUSED');
      expect(component.lifecycleDialogs().adaptationModalOpen()).toBe(true);
      expect(component.lifecycleDialogs().adaptationError()).toBe('Lỗi máy chủ khi kích hoạt lại lộ trình.');
      expect(addSpy).not.toHaveBeenCalled();
    });

    it('executeResume gặp 409 SOFT_OVERFLOW_CONFIRMATION_REQUIRED -> giữ modal mở và nạp softOverflowWarnings để xác nhận bước 2', () => {
      mockRoadmapService.resumeRoadmap
        .mockReturnValueOnce(
          throwError(
            () =>
              new HttpErrorResponse({
                status: 409,
                error: {
                  code: 'SOFT_OVERFLOW_CONFIRMATION_REQUIRED',
                  soft_overflow_warnings: [
                    {
                      task_index: 0,
                      task_title: 'Ôn tập VPC',
                      scheduled_date: '2026-12-01',
                      overflow_minutes: 10,
                      message: 'Tràn 10 phút',
                    },
                  ],
                },
              })
          )
        )
        .mockReturnValueOnce(
          of({
            id: 'rm-2',
            title: 'AWS Certified Solutions Architect',
            status: 'ACTIVE',
            domino_shift_summary: {
              mode: 'EARLY_RESUME',
              affected_tasks_count: 2,
              affected_blocks_count: 2,
              available_days_shifted: 1,
              total_shifted_minutes: 90,
              projected_end_date: '2026-11-29',
              deadline_exceeded: false,
              protected_blocks_shifted_count: 0,
              soft_overflow_applied: true,
            },
          })
        );

      component.onResumeRoadmap('rm-2');
      component.lifecycleDialogs().onConfirmAdaptation({
        roadmapId: 'rm-2',
        strategy: 'DOMINO_SHIFT',
        confirmSoftOverflow: false,
      });

      expect(component.lifecycleDialogs().adaptationModalOpen()).toBe(true);
      expect(component.lifecycleDialogs().adaptationSoftOverflowWarnings()).toHaveLength(1);

      component.lifecycleDialogs().onConfirmAdaptation({
        roadmapId: 'rm-2',
        strategy: 'DOMINO_SHIFT',
        confirmSoftOverflow: true,
      });

      expect(mockRoadmapService.resumeRoadmap).toHaveBeenLastCalledWith('rm-2', {
        confirm_soft_overflow: true,
      });
      expect(component.lifecycleDialogs().adaptationModalOpen()).toBe(false);
    });

    it('executePause gặp lỗi HTTP -> giữ dialog mở, giữ nguyên trạng thái ACTIVE, chỉ hiện thông báo trong dialog (không toast trùng)', () => {
      const messageService = TestBed.inject(MessageService);
      const addSpy = vi.spyOn(messageService, 'add');

      mockRoadmapService.pauseRoadmap.mockReturnValue(
        throwError(
          () =>
            new HttpErrorResponse({
              status: 409,
              statusText: 'Conflict',
              error: { detail: 'Không thể tạm dừng lộ trình lúc này.' },
            })
        )
      );

      component.onPauseRoadmap('rm-1');
      component.lifecycleDialogs().onConfirmPause();

      const target = roadmapsSignal().find(r => r.id === 'rm-1');
      expect(target?.status).toBe('ACTIVE');
      expect(component.lifecycleDialogs().pauseDialogOpen()).toBe(true);
      expect(component.lifecycleDialogs().pauseError()).toBe('Không thể tạm dừng lộ trình lúc này.');
      expect(addSpy).not.toHaveBeenCalled();
    });

    it('onArchiveRoadmap gặp lỗi HTTP -> giữ nguyên trạng thái, hiện toast lỗi và không hiện toast Đã lưu trữ', () => {
      const confirmationService = TestBed.inject(ConfirmationService);
      const messageService = TestBed.inject(MessageService);
      const addSpy = vi.spyOn(messageService, 'add');

      vi.spyOn(confirmationService, 'confirm').mockImplementation(cfg => {
        cfg.accept?.();
        return confirmationService;
      });
      mockRoadmapService.archiveRoadmap.mockImplementation(
        (
          _id: string,
          callbacks?: {
            onSuccess?: (archived: RoadmapResponse) => void;
            onError?: (msg: string) => void;
          }
        ) => {
          callbacks?.onError?.('Không thể lưu trữ lộ trình học tập.');
        }
      );

      component.onArchiveRoadmap('rm-1');

      const target = roadmapsSignal().find(r => r.id === 'rm-1');
      expect(target?.status).toBe('ACTIVE');
      expect(addSpy).toHaveBeenCalledTimes(1);
      expect(addSpy).toHaveBeenCalledWith(
        expect.objectContaining({
          severity: 'error',
          summary: 'Lưu trữ thất bại',
          detail: 'Không thể lưu trữ lộ trình học tập.',
        })
      );
      expect(addSpy).not.toHaveBeenCalledWith(
        expect.objectContaining({ summary: 'Đã lưu trữ' })
      );
    });
  });

  describe('FE-SYNC-02: Đồng bộ RoadmapsHub sau khi áp dụng lộ trình từ Wizard', () => {
    it('phát roadmapApplied đóng wizard, đặt lại bộ lọc về ALL, hiện toast thành công và KHÔNG gọi trùng loadRoadmaps() khi loading() === true', () => {
      const messageService = TestBed.inject(MessageService);
      const addSpy = vi.spyOn(messageService, 'add');

      component.setFilter('PAUSED');
      component.wizardOpen.set(true);
      loadingSignal.set(true);
      mockRoadmapService.loadRoadmaps.mockClear();
      fixture.detectChanges();

      const wizardDebugEl = fixture.debugElement.query(By.directive(RoadmapWizardHostComponent));
      expect(wizardDebugEl).toBeTruthy();
      const wizardHost = wizardDebugEl.componentInstance as RoadmapWizardHostComponent;

      wizardHost.roadmapApplied.emit('rm-new-1');
      fixture.detectChanges();

      expect(component.wizardOpen()).toBe(false);
      expect(component.activeFilter()).toBe('ALL');
      expect(addSpy).toHaveBeenCalledWith(
        expect.objectContaining({
          severity: 'success',
        })
      );
      expect(mockRoadmapService.loadRoadmaps).not.toHaveBeenCalled();
    });

    it('phát roadmapApplied gọi loadRoadmaps() khi loading() === false', () => {
      component.wizardOpen.set(true);
      loadingSignal.set(false);
      mockRoadmapService.loadRoadmaps.mockClear();
      fixture.detectChanges();

      const wizardDebugEl = fixture.debugElement.query(By.directive(RoadmapWizardHostComponent));
      const wizardHost = wizardDebugEl.componentInstance as RoadmapWizardHostComponent;

      wizardHost.roadmapApplied.emit('rm-new-2');
      fixture.detectChanges();

      expect(component.wizardOpen()).toBe(false);
      expect(mockRoadmapService.loadRoadmaps).toHaveBeenCalledTimes(1);
    });
  });

  it('hiển thị nút x khi có từ khóa tìm kiếm và xóa từ khóa khi bấm', () => {
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('[data-testid="hub-clear-search-btn"]')).toBeNull();

    component.onSearchChange('AWS');
    fixture.detectChanges();

    const clearBtn = el.querySelector('[data-testid="hub-clear-search-btn"]') as HTMLButtonElement;
    expect(clearBtn).toBeTruthy();

    clearBtn.click();
    fixture.detectChanges();

    expect(component.searchQuery()).toBe('');
    expect(el.querySelector('[data-testid="hub-clear-search-btn"]')).toBeNull();
  });

  it('tính ngày bắt đầu tạm dừng theo múi giờ hồ sơ Asia/Ho_Chi_Minh thay vì UTC (2026-12-19T19:30:00Z -> 2026-12-20)', () => {
    vi.useFakeTimers();
    try {
      vi.setSystemTime(new Date('2026-12-19T19:30:00Z'));

      component.onPauseRoadmap('rm-1');
      fixture.detectChanges();

      expect(component.lifecycleDialogs().todayIso()).toBe('2026-12-20');
      expect(component.lifecycleDialogs().pauseStartDate()).toBe('2026-12-20');
      expect(component.lifecycleDialogs().pauseEndDate()).toBe('2026-12-27');
      expect(component.lifecycleDialogs().pauseDateValidationError()).toBeNull();

      component.lifecycleDialogs().onConfirmPause();

      expect(mockRoadmapService.pauseRoadmap).toHaveBeenCalledWith('rm-1', {
        pause_start_date: '2026-12-20',
        pause_end_date: '2026-12-27',
        reason: null,
        confirm_soft_overflow: false,
      });
    } finally {
      vi.useRealTimers();
    }
  });
});
