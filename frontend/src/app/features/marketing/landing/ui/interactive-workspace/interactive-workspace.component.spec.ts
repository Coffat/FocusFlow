import { ComponentFixture, TestBed } from '@angular/core/testing';
import { InteractiveWorkspaceComponent } from './interactive-workspace.component';
import { DemoSession } from './shared/demo-session';

describe('InteractiveWorkspaceComponent', () => {
  let fixture: ComponentFixture<InteractiveWorkspaceComponent>;
  let demo: InteractiveWorkspaceComponent;
  let session: DemoSession;
  beforeEach(() => {
    vi.useFakeTimers();
    fixture = TestBed.createComponent(InteractiveWorkspaceComponent);
    demo = fixture.componentInstance;
    session = fixture.debugElement.injector.get(DemoSession);
    fixture.detectChanges();
  });
  afterEach(() => {
    fixture.destroy();
    vi.useRealTimers();
  });

  it('keeps the selected lesson and schedule changes local', () => {
    expect(demo.activeTab()).toBe('create');
    session.selected.set(1);
    expect(session.lesson().title).toContain('SQL');
    session.apply();
    expect(session.applied()).toBe(false);
    session.accepted.set(true);
    session.apply();
    expect(session.applied()).toBe(true);
    session.resetSchedule();
    expect(session.accepted()).toBe(false);
    expect(session.applied()).toBe(false);
    expect(session.selected()).toBe(1);
  });

  it('uses elapsed time, preserves pause and resets the MVS clock', () => {
    session.toggle();
    vi.advanceTimersByTime(3000);
    session.toggle();
    vi.advanceTimersByTime(3000);
    expect(session.time()).toBe('24:57');
    session.reset(15);
    expect(session.time()).toBe('15:00');
    session.toggle();
    vi.advanceTimersByTime(900000);
    expect(session.time()).toBe('00:00');
    expect(session.running()).toBe(false);
    expect(session.reviewing()).toBe(true);
  });

  it('requires a valid takeaway and confidence before advancing progress', () => {
    session.toggle();
    session.review();
    session.takeaway.set('Một hai ba bốn năm sáu');
    session.finish();
    expect(session.completed()).toBe(false);
    session.takeaway.set('Cổng giao tiếp giúp tách nghiệp vụ khỏi cơ sở dữ liệu.');
    session.finish();
    expect(session.completed()).toBe(false);
    session.confidence.set(4);
    session.finish();
    expect(session.completed()).toBe(true);
    expect(session.progress()).toBe(80);
  });

  it('shows weekly and monthly reviews before restarting the tour', () => {
    demo.setVisible(true);
    vi.advanceTimersByTime(40000);
    expect(demo.activeTab()).toBe('review');
    expect(demo.month()).toBe(false);
    vi.advanceTimersByTime(8000);
    expect(demo.month()).toBe(true);
    vi.advanceTimersByTime(8000);
    expect(demo.activeTab()).toBe('create');
  });

  it('cycles only while visible and stops after manual selection', () => {
    demo.setVisible(true);
    vi.advanceTimersByTime(8000);
    expect(demo.activeTab()).toBe('dag');
    demo.setVisible(false);
    vi.advanceTimersByTime(8000);
    expect(demo.activeTab()).toBe('dag');
    demo.select('pomodoro');
    demo.setVisible(true);
    vi.advanceTimersByTime(8000);
    expect(demo.activeTab()).toBe('pomodoro');
  });
});
