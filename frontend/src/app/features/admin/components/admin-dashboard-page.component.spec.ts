import { HttpErrorResponse } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { of, throwError } from 'rxjs';
import { AuthService } from '../../../core/services/auth.service';
import { AdminStatusService } from '../services/admin-status.service';
import { AdminDashboardPageComponent } from './admin-dashboard-page.component';

describe('Điều hướng quản trị', () => {
  const getStatus = vi.fn();
  beforeEach(() => {
    getStatus.mockReturnValue(of({ enabled: true }));
    TestBed.configureTestingModule({
      imports: [AdminDashboardPageComponent],
      providers: [
        provideRouter([]),
        { provide: AdminStatusService, useValue: { getStatus } },
        { provide: AuthService, useValue: { currentUser: () => null } },
      ],
    });
  });

  it('mở danh mục trên mobile và cung cấp liên kết tới từng nghiệp vụ', () => {
    const fixture = TestBed.createComponent(AdminDashboardPageComponent);
    fixture.detectChanges();
    const el: HTMLElement = fixture.nativeElement;
    const toggle = el.querySelector<HTMLButtonElement>('[aria-controls="admin-nav"]')!;
    toggle.click();
    fixture.detectChanges();
    expect(toggle.getAttribute('aria-expanded')).toBe('true');
    expect(Array.from(el.querySelectorAll('nav a'), a => a.getAttribute('href')))
      .toEqual(['/admin', '/admin/users', '/admin/plans', '/admin/billing', '/admin/telemetry', '/admin/ai-config', '/dashboard']);
    expect(el.querySelector('router-outlet')).toBeTruthy();
  });

  it('ẩn nội dung nghiệp vụ khi máy chủ trả 403', () => {
    getStatus.mockReturnValue(throwError(() => new HttpErrorResponse({ status: 403 })));
    const fixture = TestBed.createComponent(AdminDashboardPageComponent);
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('[role="alert"]').textContent).toContain('403');
    expect(fixture.nativeElement.querySelector('router-outlet')).toBeNull();
  });
});
