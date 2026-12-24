import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideZonelessChangeDetection } from '@angular/core';
import type { MilestoneResponse } from '../../../models/roadmap.model';
import {
  RoadmapTreeCanvasComponent,
  computeDefaultExpandedMilestoneIds,
} from './roadmap-tree-canvas.component';
import {
  RoadmapTreeMilestoneNode,
  RoadmapTreeTaskNode,
} from '../shared/roadmap-tree.models';

function createMilestoneNode(
  id: string,
  seq: number,
  status: string,
  taskCount: number,
  prereqs: string[] = [],
): RoadmapTreeMilestoneNode {
  const milestone: MilestoneResponse = {
    id,
    roadmap_id: 'rm-1',
    sequence_order: seq,
    phase_name: `Giai đoạn ${seq}`,
    title: `Cột mốc ${seq}`,
    description: `Mô tả chi tiết cột mốc ${seq}`,
    estimated_effort_minutes: 120,
    status,
    prerequisite_milestone_ids: prereqs,
    learning_outcomes: ['Nắm vững khái niệm cốt lõi'],
    completion_criteria: 'Hoàn thành bài tập thực hành',
    created_at: '2026-11-01T00:00:00Z',
    updated_at: '2026-11-01T00:00:00Z',
  };

  const tasks: RoadmapTreeTaskNode[] = Array.from({ length: taskCount }, (_, idx) => ({
    id: `${id}-t-${idx + 1}`,
    milestoneId: id,
    title: `Phiên học ${seq}.${idx + 1}`,
    description: `Nội dung phiên học ${seq}.${idx + 1}`,
    estimatedMinutes: 45,
    status: idx === 0 && status === 'COMPLETED' ? 'COMPLETED' : 'PENDING',
    statusLabel: idx === 0 && status === 'COMPLETED' ? 'Đã hoàn thành' : 'Chưa học',
    scheduledDate: '2026-11-05',
    learningResources: [],
    prerequisiteIds: [],
  }));

  return {
    id,
    milestone,
    tasks,
    completedTaskCount: tasks.filter(t => t.status === 'COMPLETED').length,
    totalTaskCount: tasks.length,
    statusLabel: status === 'COMPLETED' ? 'Đã hoàn thành' : status === 'IN_PROGRESS' ? 'Đang học' : 'Chờ duyệt',
  };
}

describe('RoadmapTreeCanvasComponent', () => {
  let fixture: ComponentFixture<RoadmapTreeCanvasComponent>;
  let component: RoadmapTreeCanvasComponent;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [RoadmapTreeCanvasComponent],
      providers: [provideZonelessChangeDetection()],
    }).compileComponents();

    fixture = TestBed.createComponent(RoadmapTreeCanvasComponent);
    component = fixture.componentInstance;
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it('hiển thị cột mốc gọn gàng theo mặc định ở chế độ official (2+ cột mốc thu gọn task) với dot-grid và trạng thái thẻ', () => {
    const data = [
      createMilestoneNode('m1', 1, 'COMPLETED', 2),
      createMilestoneNode('m2', 2, 'IN_PROGRESS', 2, ['m1']),
      createMilestoneNode('m3', 3, 'APPROVED', 1, ['m2']),
    ];
    fixture.componentRef.setInput('milestones', data);
    fixture.detectChanges();

    const host: HTMLElement = fixture.nativeElement;
    const viewport = host.querySelector<HTMLElement>('[data-testid="roadmap-tree-canvas"]')!;
    expect(viewport).toBeTruthy();
    expect(viewport.style.getPropertyValue('--dot-gap')).toBe('18px');
    expect(host.querySelector('[data-testid="roadmap-tree-svg"]')).toBeTruthy();
    expect(host.querySelector('[data-testid="milestone-node-m1"]')).toBeTruthy();
    expect(host.querySelector('[data-testid="milestone-node-m2"]')).toBeTruthy();
    expect(host.querySelector('[data-testid="milestone-node-m3"]')).toBeTruthy();

    // Official mode with 2+ milestones collapses tasks by default; toggle pill expands on demand
    expect(host.querySelector('[data-testid="task-node-m1-t-1"]')).toBeNull();
    expect(host.querySelector('[data-testid="task-node-m2-t-2"]')).toBeNull();
    const toggleM1 = host.querySelector<HTMLButtonElement>('[data-testid="milestone-toggle-m1"]')!;
    expect(toggleM1.getAttribute('aria-expanded')).toBe('false');
    expect(toggleM1.textContent?.trim()).toContain('2');

    // Visual card states: COMPLETED has mint check, IN_PROGRESS is filled green with active dot, locked has lock icon
    const cards = host.querySelectorAll<HTMLElement>('.milestone-card');
    expect(cards[0].classList.contains('milestone-card--completed')).toBe(true);
    expect(cards[0].querySelector('.node-state--done')).toBeTruthy();
    expect(cards[1].classList.contains('milestone-card--filled')).toBe(true);
    expect(cards[1].querySelector('.active-dot')).toBeTruthy();
    expect(cards[2].classList.contains('milestone-card--locked')).toBe(true);
    expect(cards[2].querySelector('.node-state--locked')).toBeTruthy();
    expect(cards[2].textContent).toContain('Chưa mở khóa');

    // Expand m1 on demand via bottom pill toggle
    toggleM1.click();
    fixture.detectChanges();
    expect(toggleM1.getAttribute('aria-expanded')).toBe('true');
    expect(host.querySelector('[data-testid="task-node-m1-t-1"]')).toBeTruthy();
  });

  it('tính toán mở rộng mặc định theo chế độ official (thu gọn khi >= 2 cột mốc) và draft (mở rộng khi ≤ 12 phiên)', () => {
    const twoMilestonesSmall = [
      createMilestoneNode('m1', 1, 'COMPLETED', 2),
      createMilestoneNode('m2', 2, 'IN_PROGRESS', 2, ['m1']),
    ];
    expect([...computeDefaultExpandedMilestoneIds(twoMilestonesSmall, 'official')]).toEqual([]);
    expect([...computeDefaultExpandedMilestoneIds(twoMilestonesSmall, 'draft')]).toEqual(['m1', 'm2']);

    const singleMilestone = [createMilestoneNode('m1', 1, 'IN_PROGRESS', 2)];
    expect([...computeDefaultExpandedMilestoneIds(singleMilestone, 'official')]).toEqual(['m1']);

    const largeDraft = [
      createMilestoneNode('m1', 1, 'APPROVED', 7),
      createMilestoneNode('m2', 2, 'APPROVED', 7, ['m1']),
    ];
    expect([...computeDefaultExpandedMilestoneIds(largeDraft, 'draft')]).toEqual(['m1']);
  });

  it('không hiển thị thông báo fallback tuần tự khi các cột mốc hợp lệ chưa có prerequisite', () => {
    const data = [
      createMilestoneNode('m1', 1, 'COMPLETED', 1),
      createMilestoneNode('m2', 2, 'IN_PROGRESS', 1),
    ];
    fixture.componentRef.setInput('milestones', data);
    fixture.detectChanges();

    const host: HTMLElement = fixture.nativeElement;
    expect(host.querySelector('.tree-notice')).toBeNull();
  });

  it('cho phép thu gọn/mở rộng nhiệm vụ từng cột mốc mà không kích hoạt milestoneClick', () => {
    const data = [createMilestoneNode('m1', 1, 'IN_PROGRESS', 2)];
    fixture.componentRef.setInput('milestones', data);
    fixture.detectChanges();

    const milestoneClicked = vi.fn();
    component.milestoneClick.subscribe(milestoneClicked);

    const host: HTMLElement = fixture.nativeElement;
    const toggleBtn = host.querySelector<HTMLButtonElement>('[data-testid="milestone-toggle-m1"]');
    expect(toggleBtn).toBeTruthy();
    expect(toggleBtn!.getAttribute('aria-expanded')).toBe('true');
    expect(host.querySelector('[data-testid="task-node-m1-t-1"]')).toBeTruthy();

    toggleBtn!.click();
    fixture.detectChanges();

    expect(milestoneClicked).not.toHaveBeenCalled();
    expect(toggleBtn!.getAttribute('aria-expanded')).toBe('false');
    expect(host.querySelector('[data-testid="task-node-m1-t-1"]')).toBeNull();
  });

  it('phát sự kiện milestoneClick và taskClick khi người dùng nhấp vào thẻ', () => {
    const data = [createMilestoneNode('m1', 1, 'IN_PROGRESS', 1)];
    fixture.componentRef.setInput('milestones', data);
    fixture.detectChanges();

    const milestoneSpy = vi.fn();
    const taskSpy = vi.fn();
    component.milestoneClick.subscribe(milestoneSpy);
    component.taskClick.subscribe(taskSpy);

    const host: HTMLElement = fixture.nativeElement;
    host.querySelector<HTMLButtonElement>('[data-testid="milestone-node-m1"]')!.click();
    expect(milestoneSpy).toHaveBeenCalledTimes(1);
    expect(milestoneSpy.mock.calls[0][0].id).toBe('m1');

    host.querySelector<HTMLButtonElement>('[data-testid="task-node-m1-t-1"]')!.click();
    expect(taskSpy).toHaveBeenCalledTimes(1);
    expect(taskSpy.mock.calls[0][0].task.id).toBe('m1-t-1');
    expect(taskSpy.mock.calls[0][0].milestone.id).toBe('m1');
  });

  it('hỗ trợ thanh công cụ HUD: phóng to, thu nhỏ, đặt lại 100%, thu gọn/mở rộng tất cả', () => {
    const data = [
      createMilestoneNode('m1', 1, 'COMPLETED', 1),
      createMilestoneNode('m2', 2, 'IN_PROGRESS', 1, ['m1']),
    ];
    fixture.componentRef.setInput('milestones', data);
    fixture.detectChanges();

    const host: HTMLElement = fixture.nativeElement;
    const zoomInBtn = host.querySelector<HTMLButtonElement>('[data-testid="tree-zoom-in"]')!;
    const zoomOutBtn = host.querySelector<HTMLButtonElement>('[data-testid="tree-zoom-out"]')!;
    const zoomResetBtn = host.querySelector<HTMLButtonElement>('[data-testid="tree-zoom-reset"]')!;
    const toggleAllBtn = host.querySelector<HTMLButtonElement>('[data-testid="tree-toggle-all-tasks"]')!;

    zoomResetBtn.click();
    fixture.detectChanges();
    expect(component.zoom()).toBe(1);
    const viewport = host.querySelector<HTMLElement>('[data-testid="roadmap-tree-canvas"]')!;
    expect(viewport.style.getPropertyValue('--dot-gap')).toBe('18px');

    zoomInBtn.click();
    fixture.detectChanges();
    expect(component.zoom()).toBeGreaterThan(1);
    expect(parseFloat(viewport.style.getPropertyValue('--dot-gap'))).toBeGreaterThan(18);

    zoomOutBtn.click();
    fixture.detectChanges();
    expect(component.zoom()).toBe(1);

    // Official mode with 2 milestones starts collapsed -> expand all then collapse all
    expect(host.querySelector('[data-testid="task-node-m1-t-1"]')).toBeNull();

    toggleAllBtn.click();
    fixture.detectChanges();
    expect(host.querySelector('[data-testid="task-node-m1-t-1"]')).toBeTruthy();

    toggleAllBtn.click();
    fixture.detectChanges();
    expect(host.querySelector('[data-testid="task-node-m1-t-1"]')).toBeNull();
  });

  it('hiển thị thẻ xem nhanh sau độ trễ hover 180ms và làm nổi bật nhánh liên quan ngay lập tức', () => {
    vi.useFakeTimers();

    const data = [
      createMilestoneNode('m1', 1, 'COMPLETED', 1),
      createMilestoneNode('m2', 2, 'IN_PROGRESS', 1, ['m1']),
    ];
    fixture.componentRef.setInput('milestones', data);
    fixture.detectChanges();

    const host: HTMLElement = fixture.nativeElement;
    const card = host.querySelector<HTMLElement>('.milestone-card')!;

    card.dispatchEvent(
      new PointerEvent('pointerenter', { bubbles: false, clientX: 200, clientY: 160 }),
    );
    fixture.detectChanges();

    // Immediately highlights connected edges, preview not yet visible before 180ms
    expect(host.querySelectorAll('.tree-edge.edge--related').length).toBeGreaterThan(0);
    expect(host.querySelector('[data-testid="roadmap-node-preview"]')).toBeNull();

    vi.advanceTimersByTime(190);
    fixture.detectChanges();
    expect(host.querySelector('[data-testid="roadmap-node-preview"]')).toBeTruthy();

    card.dispatchEvent(new PointerEvent('pointerleave', { bubbles: false }));
    fixture.detectChanges();
    expect(host.querySelector('[data-testid="roadmap-node-preview"]')).toBeNull();
  });

  it('hiển thị preview khi focus bằng bàn phím (:focus-visible), bỏ qua focus lập trình và ẩn khi blur', () => {
    const data = [createMilestoneNode('m1', 1, 'IN_PROGRESS', 1)];
    fixture.componentRef.setInput('milestones', data);
    fixture.detectChanges();

    const host: HTMLElement = fixture.nativeElement;
    const nodeBtn = host.querySelector<HTMLButtonElement>('[data-testid="milestone-node-m1"]')!;

    // Programmatic / restored focus (not :focus-visible) should NOT show preview
    const matchesSpy = vi.spyOn(nodeBtn, 'matches').mockReturnValue(false);
    nodeBtn.dispatchEvent(new FocusEvent('focus'));
    fixture.detectChanges();
    expect(host.querySelector('[data-testid="roadmap-node-preview"]')).toBeNull();

    // Keyboard focus (:focus-visible = true) shows preview and blur hides it
    matchesSpy.mockReturnValue(true);
    nodeBtn.dispatchEvent(new FocusEvent('focus'));
    fixture.detectChanges();
    expect(host.querySelector('[data-testid="roadmap-node-preview"]')).toBeTruthy();

    nodeBtn.dispatchEvent(new FocusEvent('blur'));
    fixture.detectChanges();
    expect(host.querySelector('[data-testid="roadmap-node-preview"]')).toBeNull();
  });

  it('bỏ qua hover preview cho chạm touch và ẩn ngay preview khi cuộn/zoom bằng wheel', () => {
    vi.useFakeTimers();
    const data = [createMilestoneNode('m1', 1, 'IN_PROGRESS', 1)];
    fixture.componentRef.setInput('milestones', data);
    fixture.detectChanges();

    const host: HTMLElement = fixture.nativeElement;
    const card = host.querySelector<HTMLElement>('.milestone-card')!;
    const viewport = host.querySelector<HTMLElement>('[data-testid="roadmap-tree-canvas"]')!;

    // Touch pointerenter should NOT schedule hover preview
    card.dispatchEvent(
      new PointerEvent('pointerenter', {
        bubbles: false,
        pointerType: 'touch',
        clientX: 150,
        clientY: 150,
      }),
    );
    vi.advanceTimersByTime(220);
    fixture.detectChanges();
    expect(host.querySelector('[data-testid="roadmap-node-preview"]')).toBeNull();

    // Mouse hover shows preview, then wheel hides it immediately
    card.dispatchEvent(
      new PointerEvent('pointerenter', {
        bubbles: false,
        pointerType: 'mouse',
        clientX: 150,
        clientY: 150,
      }),
    );
    vi.advanceTimersByTime(200);
    fixture.detectChanges();
    expect(host.querySelector('[data-testid="roadmap-node-preview"]')).toBeTruthy();

    viewport.dispatchEvent(new WheelEvent('wheel', { deltaY: 40, cancelable: true }));
    fixture.detectChanges();
    expect(host.querySelector('[data-testid="roadmap-node-preview"]')).toBeNull();
  });

  it('giữ nguyên trạng thái thu gọn/mở rộng thủ công khi thêm/xóa phiên học và reset khi đổi lộ trình khác', () => {
    const m1 = createMilestoneNode('m1', 1, 'IN_PROGRESS', 2);
    const m2 = createMilestoneNode('m2', 2, 'APPROVED', 2, ['m1']);
    fixture.componentRef.setInput('mode', 'draft');
    fixture.componentRef.setInput('milestones', [m1, m2]);
    fixture.detectChanges();

    // Draft mode starts expanded -> collapse m1 manually
    const host: HTMLElement = fixture.nativeElement;
    host.querySelector<HTMLButtonElement>('[data-testid="milestone-toggle-m1"]')!.click();
    fixture.detectChanges();
    expect(component.expandedIds().has('m1')).toBe(false);
    expect(component.expandedIds().has('m2')).toBe(true);

    // Add a task to m2 -> m1 MUST stay collapsed, m2 stays expanded
    const updatedM2 = createMilestoneNode('m2', 2, 'APPROVED', 3, ['m1']);
    fixture.componentRef.setInput('milestones', [m1, updatedM2]);
    fixture.detectChanges();
    expect(component.expandedIds().has('m1')).toBe(false);
    expect(component.expandedIds().has('m2')).toBe(true);

    // Switch to a completely different roadmap -> defaults reset (new milestones expanded in draft mode)
    const otherM1 = createMilestoneNode('rm2-m1', 1, 'IN_PROGRESS', 2);
    fixture.componentRef.setInput('milestones', [otherM1]);
    fixture.detectChanges();
    expect(component.expandedIds().has('rm2-m1')).toBe(true);
  });

  it('áp dụng class host-fill / tree-viewport--fill khi fillContainer=true và chừa safe inset top HUD trong fitToView khi fullViewport=true', () => {
    const data = [
      createMilestoneNode('m1', 1, 'COMPLETED', 2),
      createMilestoneNode('m2', 2, 'IN_PROGRESS', 2, ['m1']),
    ];
    fixture.componentRef.setInput('milestones', data);
    fixture.componentRef.setInput('fillContainer', true);
    fixture.detectChanges();

    const host: HTMLElement = fixture.nativeElement;
    expect(host.classList.contains('host-fill')).toBe(true);
    expect(
      host.querySelector('[data-testid="roadmap-tree-canvas"]')?.classList.contains('tree-viewport--fill'),
    ).toBe(true);

    // Full-viewport mode reserves top inset below floating app-navbar + overlay header (176px desktop, 204px mobile)
    fixture.componentRef.setInput('fullViewport', true);
    fixture.detectChanges();
    const viewport = host.querySelector<HTMLElement>('[data-testid="roadmap-tree-canvas"]')!;
    Object.defineProperty(viewport, 'clientWidth', { value: 1200, configurable: true });
    Object.defineProperty(viewport, 'clientHeight', { value: 780, configurable: true });
    component.fitToView();
    expect(component.panY()).toBeGreaterThanOrEqual(176);

    Object.defineProperty(viewport, 'clientWidth', { value: 390, configurable: true });
    Object.defineProperty(viewport, 'clientHeight', { value: 740, configurable: true });
    component.fitToView();
    expect(component.panY()).toBeGreaterThanOrEqual(204);
  });

  it('cho phép kéo nền để pan nhưng bỏ qua khi pointerdown trên nút thẻ', () => {
    const data = [createMilestoneNode('m1', 1, 'IN_PROGRESS', 1)];
    fixture.componentRef.setInput('milestones', data);
    fixture.detectChanges();

    const host: HTMLElement = fixture.nativeElement;
    const viewport = host.querySelector<HTMLElement>('[data-testid="roadmap-tree-canvas"]')!;
    const startX = component.panX();
    const startY = component.panY();

    viewport.dispatchEvent(
      new PointerEvent('pointerdown', { button: 0, pointerId: 1, clientX: 100, clientY: 100 }),
    );
    viewport.dispatchEvent(
      new PointerEvent('pointermove', { button: 0, pointerId: 1, clientX: 160, clientY: 145 }),
    );
    viewport.dispatchEvent(
      new PointerEvent('pointerup', { button: 0, pointerId: 1, clientX: 160, clientY: 145 }),
    );
    fixture.detectChanges();

    expect(component.panX()).toBe(startX + 60);
    expect(component.panY()).toBe(startY + 45);

    // Pointerdown inside a node button should NOT start panning
    const nodeBtn = host.querySelector<HTMLButtonElement>('[data-testid="milestone-node-m1"]')!;
    nodeBtn.dispatchEvent(
      new PointerEvent('pointerdown', {
        bubbles: true,
        button: 0,
        pointerId: 2,
        clientX: 120,
        clientY: 120,
      }),
    );
    expect(component.isPanning()).toBe(false);
  });
});
