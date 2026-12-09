import { ComponentFixture, TestBed } from '@angular/core/testing';
import { InteractiveWorkspaceComponent } from './interactive-workspace.component';

describe('InteractiveWorkspaceComponent', () => {
  let component: InteractiveWorkspaceComponent;
  let fixture: ComponentFixture<InteractiveWorkspaceComponent>;

  beforeEach(async () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date('2026-11-18T12:00:00Z'));

    await TestBed.configureTestingModule({
      imports: [InteractiveWorkspaceComponent],
    }).compileComponents();

    fixture = TestBed.createComponent(InteractiveWorkspaceComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  afterEach(() => {
    component.pauseTimer();
    fixture.destroy();
    vi.useRealTimers();
  });

  it('should initialize with default "dag" tab, real FocusFlow Topbar/Footer chrome, and fixed-height viewport', () => {
    expect(component).toBeTruthy();
    expect(component.activeTab()).toBe('dag');

    const el = fixture.nativeElement as HTMLElement;
    const text = el.textContent ?? '';
    expect(text).toContain('Plan Smarter • Do Better');
    expect(text).toContain('Lộ trình học');
    expect(text).toContain('Thời khóa biểu');
    expect(text).toContain('Vào học');
    expect(text).toContain('Lượt AI: 24/30 lượt');
    expect(text).toContain('Kiểm tra lộ trình: Đạt');
    expect(text).toContain('Giai đoạn 1: Nền tảng Kiến trúc & Dữ liệu');
    expect(text).toContain('FocusFlow • Trợ lý lập lộ trình & xếp lịch thời gian thực');
    expect(text).toContain('Dễ tiếp cận');
    expect(text).not.toContain('Attio');
    expect(text).not.toContain('BUSR-');
    expect(text).not.toContain('OS-01');
    expect(text).not.toContain('pgvector');
    expect(el.querySelector('aside')).toBeNull();
    expect(el.querySelector('.lg\\:h-\\[468px\\]')).toBeTruthy();

    component.setTab('schedule');
    fixture.detectChanges();
    expect(el.querySelector('.lg\\:h-\\[468px\\]')).toBeTruthy();

    component.setTab('pomodoro');
    fixture.detectChanges();
    expect(el.querySelector('.lg\\:h-\\[468px\\]')).toBeTruthy();
  });

  it('should select learning path nodes and update duration, prerequisites, reference source, and validation details', () => {
    const el = fixture.nativeElement as HTMLElement;
    expect(component.selectedDagNodeId()).toBe('hexagonal');
    expect(el.textContent).toContain('Ghi chú Kiến trúc Sạch & Tách lớp Nghiệp vụ');

    component.selectDagNode('indexing');
    fixture.detectChanges();
    expect(component.selectedDagNodeId()).toBe('indexing');
    expect(el.textContent).toContain('Thời lượng dự kiến: 60 phút');
    expect(el.textContent).toContain('Mục #104');

    component.selectDagNode('outbox');
    fixture.detectChanges();
    expect(component.selectedDagNodeId()).toBe('outbox');
    expect(el.textContent).toContain('Xử lý Tác vụ Nền & Đảm bảo Tin cậy');
    expect(el.textContent).toContain('Mục #309');
    expect(el.textContent).toContain('Chưa mở khóa');
  });

  it('should switch to "schedule" tab, show overflow notice, and apply/reset proposal explicitly', () => {
    component.setTab('schedule');
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    expect(component.activeTab()).toBe('schedule');
    expect(component.proposalApplied()).toBe(false);
    expect(el.textContent).toContain('Đề xuất Lịch học (Khung giờ cố định)');
    expect(el.textContent).toContain('T2–T6: 19:30–21:30 • T7: 09:00–11:30');
    expect(el.textContent).toContain('Bản nháp lịch học');
    expect(el.textContent).toContain('Vượt nhẹ khung giờ: +15 phút ở buổi cuối ngày');
    expect(el.textContent).not.toContain('BUSR-04');

    component.applyProposal();
    fixture.detectChanges();

    expect(component.proposalApplied()).toBe(true);
    expect(el.textContent).toContain('Lịch chính thức (Đã áp dụng)');

    component.resetProposal();
    fixture.detectChanges();

    expect(component.proposalApplied()).toBe(false);
    expect(el.textContent).toContain('Bản nháp lịch học');
  });

  it('should switch to "pomodoro" tab and toggle between Pomodoro 25:00 and quick session 15:00 modes', () => {
    component.setTab('pomodoro');
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    expect(component.activeTab()).toBe('pomodoro');
    expect(component.isMvsMode()).toBe(false);
    expect(component.formattedTime()).toBe('25:00');
    expect(el.textContent).toContain('Phiên học tập trung & Đúc kết kiến thức');
    expect(el.textContent).toContain('25:00');

    component.setMvsMode(true);
    fixture.detectChanges();
    expect(component.isMvsMode()).toBe(true);
    expect(component.formattedTime()).toBe('15:00');
    expect(el.textContent).toContain('15:00');

    component.setMvsMode(false);
    fixture.detectChanges();
    expect(component.isMvsMode()).toBe(false);
    expect(component.formattedTime()).toBe('25:00');
  });

  it('should run timestamp-based countdown using Date.now() on start, pause, and reset', () => {
    component.setTab('pomodoro');
    fixture.detectChanges();

    expect(component.isTimerRunning()).toBe(false);
    expect(component.formattedTime()).toBe('25:00');

    component.toggleTimer();
    expect(component.isTimerRunning()).toBe(true);

    // Advance fake timers by 3 seconds
    vi.advanceTimersByTime(3000);
    expect(component.timerSeconds()).toBe(1497);
    expect(component.formattedTime()).toBe('24:57');

    // Simulate background tab throttling where wall-clock jumps forward by 60s before next poll
    vi.setSystemTime(Date.now() + 60_000);
    vi.advanceTimersByTime(250);
    expect(component.timerSeconds()).toBe(1437);
    expect(component.formattedTime()).toBe('23:57');

    component.toggleTimer();
    expect(component.isTimerRunning()).toBe(false);

    vi.advanceTimersByTime(5000);
    expect(component.timerSeconds()).toBe(1437);

    component.resetTimer();
    expect(component.isTimerRunning()).toBe(false);
    expect(component.timerSeconds()).toBe(1500);
    expect(component.formattedTime()).toBe('25:00');
  });

  it('should enforce TakeawayGuard OS-01 (< 20 vs >= 20 chars) before completing a session', () => {
    component.setTab('pomodoro');
    fixture.detectChanges();

    const shortNote = 'Ghi chú quá ngắn';
    component.onScratchpadInput({ target: { value: shortNote } } as unknown as Event);
    fixture.detectChanges();

    expect(component.takeawayLength()).toBe(shortNote.length);
    expect(component.takeawayLength()).toBeLessThan(20);
    expect(component.canCompleteSession()).toBe(false);

    const completeBtn = Array.from(
      (fixture.nativeElement as HTMLElement).querySelectorAll('button')
    ).find((btn) => btn.textContent?.includes('Hoàn thành phiên học'));
    expect(completeBtn?.disabled).toBe(true);

    component.completeSession();
    expect(component.sessionCompleted()).toBe(false);

    const validNote = 'Nghiên cứu lại Transaction Isolation Level trong PostgreSQL 16';
    component.onScratchpadInput({ target: { value: validNote } } as unknown as Event);
    fixture.detectChanges();

    expect(component.takeawayLength()).toBe(validNote.length);
    expect(component.canCompleteSession()).toBe(true);
    expect(completeBtn?.disabled).toBe(false);

    component.completeSession();
    fixture.detectChanges();

    expect(component.sessionCompleted()).toBe(true);
    expect((fixture.nativeElement as HTMLElement).textContent).toContain(
      'Phiên học đã hoàn thành & lưu ghi chú đúc kết!'
    );
  });

  it('should auto-play tabs every 6000ms and pause when setTab is called manually', () => {
    expect(component.activeTab()).toBe('dag');
    expect(component.isAutoPlayPaused()).toBe(false);

    vi.advanceTimersByTime(6000);
    fixture.detectChanges();
    expect(component.activeTab()).toBe('schedule');

    vi.advanceTimersByTime(6000);
    fixture.detectChanges();
    expect(component.activeTab()).toBe('pomodoro');

    vi.advanceTimersByTime(6000);
    fixture.detectChanges();
    expect(component.activeTab()).toBe('dag');

    // Manual setTab pauses auto-play
    component.setTab('schedule');
    fixture.detectChanges();
    expect(component.activeTab()).toBe('schedule');
    expect(component.isAutoPlayPaused()).toBe(true);

    vi.advanceTimersByTime(12000);
    fixture.detectChanges();
    expect(component.activeTab()).toBe('schedule');

    // Toggle auto-play back on
    component.toggleAutoPlay();
    expect(component.isAutoPlayPaused()).toBe(false);

    vi.advanceTimersByTime(6000);
    fixture.detectChanges();
    expect(component.activeTab()).toBe('pomodoro');
  });

  it('should pause auto-play while hovering and resume on mouseleave if not manually paused', () => {
    expect(component.activeTab()).toBe('dag');

    component.onShellMouseEnter();
    expect(component.isEffectiveAutoPlayPaused()).toBe(true);

    vi.advanceTimersByTime(6000);
    expect(component.activeTab()).toBe('dag');

    component.onShellMouseLeave();
    expect(component.isEffectiveAutoPlayPaused()).toBe(false);

    vi.advanceTimersByTime(6000);
    expect(component.activeTab()).toBe('schedule');
  });

  it('should trigger smooth scroll on anchor links', () => {
    const scrollSpy = vi.fn();
    Element.prototype.scrollIntoView = scrollSpy;

    const fakeEvent = new Event('click');
    const preventSpy = vi.spyOn(fakeEvent, 'preventDefault');

    component.scrollTo('capabilities', fakeEvent);

    expect(preventSpy).toHaveBeenCalled();
  });
});
