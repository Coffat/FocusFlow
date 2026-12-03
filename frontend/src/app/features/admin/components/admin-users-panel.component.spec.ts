import { ComponentFixture, TestBed } from '@angular/core/testing';
import { HttpErrorResponse } from '@angular/common/http';
import { of, throwError } from 'rxjs';
import { describe, expect, it, vi, beforeEach } from 'vitest';
import { AdminUsersPanelComponent } from './admin-users-panel.component';
import { AdminUserDTO, AdminUsersService } from '../services/admin-users.service';
import { AppToastService } from '../../../core/services/app-toast.service';

const learner: AdminUserDTO = {
  id: 'u-1',
  email: 'learner@example.com',
  full_name: 'Learner',
  role: 'LEARNER',
  tier: 'FREE',
  premium_expires_at: null,
  is_locked: false,
  active_roadmaps: 2,
  created_at: '2026-12-01T00:00:00Z',
  quota: { monthly_limit: 30, used_calls: 3, reserved_calls: 0 },
};

describe('AdminUsersPanelComponent', () => {
  let fixture: ComponentFixture<AdminUsersPanelComponent>;
  let service: { listUsers: ReturnType<typeof vi.fn>; setLock: ReturnType<typeof vi.fn> };

  beforeEach(async () => {
    service = {
      listUsers: vi.fn().mockReturnValue(of({ items: [learner], total: 1 })),
      setLock: vi.fn().mockReturnValue(of({ ...learner, is_locked: true })),
    };
    await TestBed.configureTestingModule({
      imports: [AdminUsersPanelComponent],
      providers: [
        { provide: AdminUsersService, useValue: service },
        { provide: AppToastService, useValue: { success: vi.fn(), error: vi.fn() } },
      ],
    }).compileComponents();
    fixture = TestBed.createComponent(AdminUsersPanelComponent);
    fixture.detectChanges();
    await fixture.whenStable();
  });

  it('loads users on init', () => {
    expect(service.listUsers).toHaveBeenCalled();
    expect(fixture.componentInstance.users()).toEqual([learner]);
  });

  it('requires a reason before submitting a lock', () => {
    const cmp = fixture.componentInstance;
    cmp.open(learner, 'LOCK');
    cmp.submit();
    expect(service.setLock).not.toHaveBeenCalled();
    cmp.reason.set('abuse report');
    cmp.submit();
    expect(service.setLock).toHaveBeenCalledWith('u-1', { is_locked: true, reason: 'abuse report' });
    expect(cmp.users()[0].is_locked).toBe(true);
    expect(cmp.selected()).toBeNull();
  });

  it('shows backend detail when an action fails', () => {
    service.setLock.mockReturnValue(
      throwError(() => new HttpErrorResponse({ status: 403, error: { detail: 'Không được phép' } })),
    );
    const cmp = fixture.componentInstance;
    cmp.open(learner, 'LOCK');
    cmp.reason.set('abuse report');
    cmp.submit();
    expect(cmp.dialogError()).toBe('Không được phép');
    expect(cmp.selected()).not.toBeNull();
  });

  it('passes the lock filter and page offset to the API', () => {
    const cmp = fixture.componentInstance;
    cmp.lockFilter.set('LOCKED');
    cmp.search$();
    expect(service.listUsers).toHaveBeenLastCalledWith(
      expect.objectContaining({ is_locked: true, limit: 50, offset: 0 }),
    );
    cmp.total.set(120);
    cmp.goTo(1);
    expect(service.listUsers).toHaveBeenLastCalledWith(expect.objectContaining({ offset: 50 }));
    expect(cmp.rangeLabel()).toContain('51');
  });

  it('shows active roadmap count', () => {
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('[data-testid="admin-user-roadmaps-u-1"]')?.textContent?.trim()).toBe('2');
  });
});
