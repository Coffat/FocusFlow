import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { vi } from 'vitest';
import { DashboardEmptyStateComponent } from './dashboard-empty-state.component';

describe('DashboardEmptyStateComponent', () => {
  let component: DashboardEmptyStateComponent;
  let fixture: ComponentFixture<DashboardEmptyStateComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [DashboardEmptyStateComponent],
      providers: [provideRouter([])],
    }).compileComponents();

    fixture = TestBed.createComponent(DashboardEmptyStateComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('hiển thị thanh hướng dẫn 3 bước với link đặt thời gian rảnh và nút tạo lộ trình', () => {
    const el = fixture.nativeElement as HTMLElement;
    const steps = el.querySelector('[data-testid="dashboard-onboarding-steps"]');
    expect(steps).toBeTruthy();
    expect(steps?.getAttribute('aria-label')).toBe('Hướng dẫn bắt đầu');
    expect(steps?.querySelectorAll('li').length).toBe(3);

    const availabilityLink = el.querySelector<HTMLAnchorElement>(
      '[data-testid="onboarding-step-availability"]'
    );
    expect(availabilityLink?.getAttribute('href')).toBe('/availability');
    expect(availabilityLink?.textContent).toContain('Đặt thời gian rảnh');

    const createSpy = vi.fn();
    component.createCustomRoadmap.subscribe(createSpy);
    const createBtn = el.querySelector<HTMLButtonElement>(
      '[data-testid="onboarding-step-create-roadmap"]'
    );
    expect(createBtn?.textContent).toContain('Tạo lộ trình học');
    createBtn?.click();
    expect(createSpy).toHaveBeenCalledTimes(1);
  });
});
