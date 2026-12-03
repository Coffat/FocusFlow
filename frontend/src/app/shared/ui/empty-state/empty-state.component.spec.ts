import { ChangeDetectionStrategy, Component } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { vi } from 'vitest';
import { EmptyStateComponent } from './empty-state.component';

@Component({
  standalone: true,
  imports: [EmptyStateComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <ff-empty-state
      icon="calendar"
      title="Chưa có lịch học nào"
      description="Tạo lộ trình mới hoặc thiết lập khung giờ rảnh để bắt đầu."
      actionLabel="Tạo Roadmap"
      actionRouterLink="/roadmaps"
    >
      <button type="button" data-testid="projected-secondary-cta">Cài đặt giờ rảnh</button>
    </ff-empty-state>
  `,
})
class EmptyStateProjectionHostComponent {}

describe('EmptyStateComponent', () => {
  let fixture: ComponentFixture<EmptyStateComponent>;
  let component: EmptyStateComponent;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [EmptyStateComponent, EmptyStateProjectionHostComponent],
      providers: [provideRouter([])],
    }).compileComponents();

    fixture = TestBed.createComponent(EmptyStateComponent);
    component = fixture.componentInstance;
    fixture.componentRef.setInput('title', 'Chưa có thông báo nào');
    fixture.detectChanges();
  });

  it('should render title, default inbox icon, and optional description', () => {
    const el = fixture.nativeElement as HTMLElement;
    expect(component.resolvedIcon()).toBe('inbox');
    expect(el.textContent).toContain('Chưa có thông báo nào');

    fixture.componentRef.setInput('description', 'Mọi cập nhật quan trọng sẽ hiển thị tại đây.');
    fixture.componentRef.setInput('icon', 'bell');
    fixture.detectChanges();

    expect(component.resolvedIcon()).toBe('bell');
    expect(el.textContent).toContain('Mọi cập nhật quan trọng sẽ hiển thị tại đây.');
  });

  it('should fall back to inbox when icon is unregistered', () => {
    fixture.componentRef.setInput('icon', 'unknown-custom-icon');
    fixture.detectChanges();
    expect(component.resolvedIcon()).toBe('inbox');
  });

  it('should emit actionClick when button CTA is clicked', () => {
    const clickSpy = vi.fn();
    component.actionClick.subscribe(clickSpy);

    fixture.componentRef.setInput('actionLabel', 'Tạo tác vụ mới');
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    const btn = el.querySelector<HTMLButtonElement>('[data-testid="ff-empty-action-btn"]');
    expect(btn).toBeTruthy();
    btn?.click();
    expect(clickSpy).toHaveBeenCalledTimes(1);
  });

  it('should render routerLink action and support ng-content projection for dual CTAs', () => {
    const hostFixture = TestBed.createComponent(EmptyStateProjectionHostComponent);
    hostFixture.detectChanges();

    const el = hostFixture.nativeElement as HTMLElement;
    const link = el.querySelector<HTMLAnchorElement>('[data-testid="ff-empty-action-link"]');
    const projected = el.querySelector<HTMLButtonElement>('[data-testid="projected-secondary-cta"]');

    expect(link?.getAttribute('href')).toBe('/roadmaps');
    expect(link?.textContent).toContain('Tạo Roadmap');
    expect(projected?.textContent).toContain('Cài đặt giờ rảnh');
  });
});
