import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideNoopAnimations } from '@angular/platform-browser/animations';
import { vi } from 'vitest';
import { TaskResponse, canSplitTask } from '../../../models/task.model';
import { TaskMicroStepsDialogComponent } from './task-micro-steps-dialog.component';

const task = (overrides: Partial<TaskResponse> = {}) =>
  ({
    id: 't-1', title: 'Viết Dockerfile', status: 'TODO', estimated_minutes: 60,
    reschedule_count: 0, is_stalled: false, ...overrides,
  }) as TaskResponse;

describe('TaskMicroStepsDialogComponent', () => {
  let fixture: ComponentFixture<TaskMicroStepsDialogComponent>;
  const el = <T extends HTMLElement>(id: string) =>
    document.querySelector<T>(`[data-testid="${id}"]`)!;
  const type = async (selector: string, value: string) => {
    const input = document.querySelector<HTMLInputElement>(selector)!;
    input.value = value;
    input.dispatchEvent(new Event('input'));
    await fixture.whenStable();
  };

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [TaskMicroStepsDialogComponent],
      providers: [provideNoopAnimations()],
    }).compileComponents();
    fixture = TestBed.createComponent(TaskMicroStepsDialogComponent);
    fixture.componentRef.setInput('task', task());
    fixture.componentRef.setInput('visible', true);
    await fixture.whenStable();
  });

  afterEach(() => fixture.destroy());

  it('dùng gợi ý AI làm bản có thể sửa và chỉ gửi khi người học xác nhận', async () => {
    const submitted = vi.fn();
    fixture.componentInstance.submitSteps.subscribe(submitted);
    fixture.componentRef.setInput('suggestion', {
      steps: [
        { title: 'Đọc ví dụ', description: 'Mở tài liệu', estimated_minutes: 15 },
        { title: 'Viết thử', description: null, estimated_minutes: 25 },
      ],
      rationale: 'Bắt đầu bằng phần dễ.',
      remaining_minutes: 20,
    });
    await fixture.whenStable();
    expect(el('micro-steps-rationale').textContent).toContain('Bắt đầu bằng phần dễ');
    expect(el('micro-steps-summary').textContent).toContain('Còn 20 phút');
    expect(submitted).not.toHaveBeenCalled();

    await type('#micro-step-title-1', 'Viết bản đầu');
    el('micro-steps-submit').click();
    expect(submitted).toHaveBeenCalledExactlyOnceWith({
      taskId: 't-1',
      steps: [
        { title: 'Đọc ví dụ', description: 'Mở tài liệu', estimated_minutes: 15 },
        { title: 'Viết bản đầu', description: null, estimated_minutes: 25 },
      ],
    });
  });

  it('cho tự nhập khi AI lỗi, và chặn số phút ngoài 15–30', async () => {
    fixture.componentRef.setInput('apiError', { code: 'AI_UNAVAILABLE', message: 'AI đang bận', isOffline: false });
    await fixture.whenStable();
    const submit = () => el<HTMLButtonElement>('micro-steps-submit');
    expect(el('micro-steps-error').textContent).toContain('AI đang bận');
    expect(submit().disabled).toBe(true);
    await type('#micro-step-title-0', 'Bước đầu');
    await type('#micro-step-title-1', 'Bước sau');
    expect(submit().disabled).toBe(false);
    await type('#micro-step-minutes-1', '45');
    expect(submit().disabled).toBe(true);
  });

  it('chặn khi tổng các bước dài hơn nhiệm vụ', async () => {
    fixture.componentRef.setInput('task', task({ estimated_minutes: 30, is_stalled: true }));
    await fixture.whenStable();
    await type('#micro-step-title-0', 'A');
    await type('#micro-step-title-1', 'B');
    await type('#micro-step-minutes-1', '30');
    expect(el('micro-steps-summary').textContent).toContain('dài hơn nhiệm vụ 15 phút');
    expect(el<HTMLButtonElement>('micro-steps-submit').disabled).toBe(true);
  });

  it('chỉ mời chia nhỏ khi nhiệm vụ đủ dài hoặc đã bị dời nhiều lần', () => {
    expect(canSplitTask(task())).toBe(true);
    expect(canSplitTask(task({ estimated_minutes: 45 }))).toBe(false);
    expect(canSplitTask(task({ estimated_minutes: 45, reschedule_count: 3 }))).toBe(true);
    expect(canSplitTask(task({ status: 'COMPLETED' }))).toBe(false);
  });
});
