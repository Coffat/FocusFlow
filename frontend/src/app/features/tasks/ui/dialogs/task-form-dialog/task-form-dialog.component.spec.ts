import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideNoopAnimations } from '@angular/platform-browser/animations';
import { provideRouter } from '@angular/router';
import { vi } from 'vitest';
import { AppConfirmService } from '@core/services/app-confirm.service';
import { TaskFormDialogComponent } from './task-form-dialog.component';
import { MilestoneResponse, RoadmapResponse, TaskResponse } from '../../../models/task.model';

const roadmaps: RoadmapResponse[] = [
  {
    id: 'rm-1',
    user_id: 'u-1',
    goal_id: 'g-1',
    title: 'Angular 21 Chuyên Sâu',
    status: 'ACTIVE',
    weekly_reschedule_budget: 3,
    weekly_reschedule_used: 0,
    weekly_reschedule_remaining: 3,
    is_dormant: false,
    idle_days: 0,
    reset_ritual_count: 0,
    created_at: '2026-11-01T00:00:00Z',
    updated_at: '2026-11-01T00:00:00Z',
  },
];

const milestonesByRoadmap: Record<string, MilestoneResponse[]> = {
  'rm-1': [
    {
      id: 'ms-1',
      roadmap_id: 'rm-1',
      title: 'Zoneless Signals',
      sequence_order: 1,
      estimated_effort_minutes: 180,
      status: 'IN_PROGRESS',
      created_at: '2026-11-01T00:00:00Z',
      updated_at: '2026-11-01T00:00:00Z',
    },
  ],
};

const existingTask: TaskResponse = {
  id: 'task-edit-1',
  roadmap_id: 'rm-1',
  milestone_id: 'ms-1',
  title: 'Tối ưu Change Detection',
  description: 'Áp dụng OnPush và Signal inputs',
  estimated_minutes: 50,
  learning_resources: [],
  scheduled_date: '2026-11-25',
  status: 'TODO',
  reschedule_count: 0,
  is_overdue: false,
  is_blocked: false,
  is_stalled: false,
  predecessor_ids: [],
  roadmap_title: 'Angular 21 Chuyên Sâu',
  milestone_title: 'Zoneless Signals',
  created_at: '2026-11-01T00:00:00Z',
  updated_at: '2026-11-01T00:00:00Z',
};

describe('TaskFormDialogComponent', () => {
  let fixture: ComponentFixture<TaskFormDialogComponent>;
  let component: TaskFormDialogComponent;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [TaskFormDialogComponent],
      providers: [provideNoopAnimations(), provideRouter([])],
    }).compileComponents();

    fixture = TestBed.createComponent(TaskFormDialogComponent);
    component = fixture.componentInstance;
    fixture.componentRef.setInput('roadmaps', roadmaps);
    fixture.componentRef.setInput('milestonesByRoadmap', milestonesByRoadmap);
  });

  it('chế độ Tạo mới kiểm tra thời lượng 15–240 phút và phát submitCreate chuẩn schema', () => {
    const createSpy = vi.fn();
    component.submitCreate.subscribe(createSpy);

    fixture.componentRef.setInput('visible', true);
    fixture.componentRef.setInput('editingTask', null);
    fixture.detectChanges();

    const titleInput = document.querySelector(
      '[data-testid="task-form-title-input"]'
    ) as HTMLInputElement;
    const minutesInput = document.querySelector(
      '[data-testid="task-form-minutes-input"]'
    ) as HTMLInputElement;
    const submitBtn = document.querySelector(
      '[data-testid="submit-task-form-btn"]'
    ) as HTMLButtonElement;

    titleInput.value = 'Luyện tập RxJS switchMap';
    titleInput.dispatchEvent(new Event('input'));
    minutesInput.value = '10';
    minutesInput.dispatchEvent(new Event('input'));
    fixture.detectChanges();

    expect(submitBtn.disabled).toBe(true);

    minutesInput.value = '60';
    minutesInput.dispatchEvent(new Event('input'));
    fixture.detectChanges();

    expect(submitBtn.disabled).toBe(false);
    submitBtn.click();

    expect(createSpy).toHaveBeenCalledWith(
      expect.objectContaining({
        roadmap_id: 'rm-1',
        milestone_id: 'ms-1',
        title: 'Luyện tập RxJS switchMap',
        estimated_minutes: 60,
        confirm_soft_overflow: false,
      })
    );
  });

  it('chế độ Chỉnh sửa nạp sẵn dữ liệu và phát submitUpdate với UpdateTaskRequest', () => {
    const updateSpy = vi.fn();
    component.submitUpdate.subscribe(updateSpy);

    fixture.componentRef.setInput('editingTask', existingTask);
    fixture.componentRef.setInput('visible', true);
    fixture.detectChanges();

    const titleInput = document.querySelector(
      '[data-testid="task-form-title-input"]'
    ) as HTMLInputElement;
    const minutesInput = document.querySelector(
      '[data-testid="task-form-minutes-input"]'
    ) as HTMLInputElement;
    const submitBtn = document.querySelector(
      '[data-testid="submit-task-form-btn"]'
    ) as HTMLButtonElement;

    expect(titleInput.value).toBe('Tối ưu Change Detection');

    titleInput.value = 'Tối ưu Zoneless Change Detection';
    titleInput.dispatchEvent(new Event('input'));
    minutesInput.value = '75';
    minutesInput.dispatchEvent(new Event('input'));
    fixture.detectChanges();

    submitBtn.click();

    expect(updateSpy).toHaveBeenCalledWith({
      taskId: 'task-edit-1',
      payload: {
        title: 'Tối ưu Zoneless Change Detection',
        description: 'Áp dụng OnPush và Signal inputs',
        estimated_minutes: 75,
      },
    });
  });

  it('hiển thị lỗi inline khi giờ kết thúc <= giờ bắt đầu hoặc thiếu milestoneId, và hỏi xác nhận khi đóng form dirty', async () => {
    const appConfirm = TestBed.inject(AppConfirmService);
    const confirmSpy = vi.spyOn(appConfirm, 'confirmDiscardUnsaved');
    const visibleSpy = vi.fn();
    component.visibleChange.subscribe(visibleSpy);

    fixture.componentRef.setInput('milestonesByRoadmap', {});
    fixture.componentRef.setInput('visible', true);
    fixture.componentRef.setInput('editingTask', null);
    fixture.detectChanges();

    // Missing milestoneId inline error after submit attempt
    const submitBtn = document.querySelector(
      '[data-testid="submit-task-form-btn"]'
    ) as HTMLButtonElement;
    expect(submitBtn.disabled).toBe(true);
    (component as unknown as { onSubmit: () => void }).onSubmit();
    fixture.detectChanges();
    expect(document.querySelector('[data-testid="task-form-milestone-error"]')).toBeTruthy();

    // Closing pristine form emits directly without confirm
    await (component as unknown as { onDialogVisibleChange: (v: boolean) => Promise<void> }).onDialogVisibleChange(false);
    expect(confirmSpy).not.toHaveBeenCalled();
    expect(visibleSpy).toHaveBeenCalledWith(false);

    // Invalid time range shows inline message
    const dateInput = document.querySelector('#task-form-date') as HTMLInputElement;
    dateInput.value = '2026-11-26';
    dateInput.dispatchEvent(new Event('input'));
    fixture.detectChanges();

    const startInput = document.querySelector('#task-form-start') as HTMLInputElement;
    const endInput = document.querySelector('#task-form-end') as HTMLInputElement;
    startInput.value = '20:00';
    startInput.dispatchEvent(new Event('input'));
    endInput.value = '19:30';
    endInput.dispatchEvent(new Event('input'));
    fixture.detectChanges();

    const timeErr = document.querySelector('[data-testid="task-form-time-error"]');
    expect(timeErr?.textContent).toContain('Giờ kết thúc phải sau giờ bắt đầu.');

    // Dirty close prompts confirmation
    confirmSpy.mockResolvedValueOnce(false);
    await (component as unknown as { onDialogVisibleChange: (v: boolean) => Promise<void> }).onDialogVisibleChange(false);
    expect(confirmSpy).toHaveBeenCalledTimes(1);
    expect(visibleSpy).toHaveBeenCalledTimes(1);
  });

  it('cho phép thêm và xóa tài liệu học tập trong chế độ Chỉnh sửa và gửi learning_resources qua UpdateTaskRequest', () => {
    const updateSpy = vi.fn();
    component.submitUpdate.subscribe(updateSpy);

    fixture.componentRef.setInput('editingTask', {
      ...existingTask,
      learning_resources: [
        {
          title: 'Angular Signals Docs',
          url: 'https://angular.dev/guide/signals',
          type: 'DOCS',
          description: null,
        },
      ],
    });
    fixture.componentRef.setInput('visible', true);
    fixture.detectChanges();

    const resourcesSection = document.querySelector('[data-testid="task-form-resources"]');
    expect(resourcesSection?.textContent).toContain('Angular Signals Docs');

    // Add a second resource
    const toggleAddBtn = resourcesSection?.querySelector(
      '[data-testid="toggle-add-resource-btn"]'
    ) as HTMLButtonElement;
    toggleAddBtn.click();
    fixture.detectChanges();

    const titleResInput = resourcesSection?.querySelector(
      '[data-testid="resource-title-input"]'
    ) as HTMLInputElement;
    const urlResInput = resourcesSection?.querySelector(
      '[data-testid="resource-url-input"]'
    ) as HTMLInputElement;
    titleResInput.value = 'RxJS Guide';
    titleResInput.dispatchEvent(new Event('input'));
    urlResInput.value = 'https://rxjs.dev/guide/overview';
    urlResInput.dispatchEvent(new Event('input'));
    fixture.detectChanges();

    const saveResBtn = resourcesSection?.querySelector(
      '[data-testid="submit-add-resource-btn"]'
    ) as HTMLButtonElement;
    saveResBtn.click();
    fixture.detectChanges();

    // Remove the first resource
    const removeFirstBtn = resourcesSection?.querySelector(
      '[data-testid="remove-resource-btn-0"]'
    ) as HTMLButtonElement;
    removeFirstBtn.click();
    fixture.detectChanges();

    const submitBtn = document.querySelector(
      '[data-testid="submit-task-form-btn"]'
    ) as HTMLButtonElement;
    submitBtn.click();

    expect(updateSpy).toHaveBeenCalledWith({
      taskId: 'task-edit-1',
      payload: {
        title: 'Tối ưu Change Detection',
        description: 'Áp dụng OnPush và Signal inputs',
        estimated_minutes: 50,
        learning_resources: [
          {
            title: 'RxJS Guide',
            url: 'https://rxjs.dev/guide/overview',
            type: 'DOCS',
            description: null,
          },
        ],
      },
    });
  });
});
