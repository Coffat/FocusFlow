import { ComponentFixture, TestBed } from '@angular/core/testing';
import { HttpErrorResponse } from '@angular/common/http';
import { of, throwError } from 'rxjs';
import { describe, expect, it, vi, beforeEach } from 'vitest';
import { AdminUsersPanelComponent } from './admin-users-panel.component';
import { AdminUserDTO, AdminUsersService } from '../services/admin-users.service';
import { AppToastService } from '../../../core/services/app-toast.service';

const learner: AdminUserDTO = {
  id: '550e8400-e29b-41d4-a716-446655440000',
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
  let service: {
    listUsers: ReturnType<typeof vi.fn>;
    getUserDetail: ReturnType<typeof vi.fn>;
    setLock: ReturnType<typeof vi.fn>;
    revealPii: ReturnType<typeof vi.fn>;
  };

  beforeEach(async () => {
    service = {
      listUsers: vi.fn().mockReturnValue(of({ items: [learner], total: 1 })),
      getUserDetail: vi.fn().mockReturnValue(of({ ...learner, active_roadmaps: 4 })),
      setLock: vi.fn().mockReturnValue(of({ ...learner, is_locked: true })),
      revealPii: vi.fn().mockReturnValue(
        of({
          user_id: learner.id,
          email: 'real-learner@example.com',
          full_name: 'Nguyen Van Real',
          reason: 'Ho tro doi soat #123',
          revealed_at: '2026-12-19T12:00:00Z',
        }),
      ),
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

  it('loads users on init and renders id, role, quota, and active_roadmaps in table', () => {
    expect(service.listUsers).toHaveBeenCalled();
    expect(fixture.componentInstance.users()).toEqual([learner]);
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector(`[data-testid="admin-user-id-${learner.id}"]`)?.textContent?.trim()).toBe('550e8400…');
    expect(el.querySelector(`[data-testid="admin-user-role-${learner.id}"]`)?.textContent).toContain('LEARNER');
    expect(el.querySelector(`[data-testid="admin-user-quota-${learner.id}"]`)?.textContent?.trim()).toBe('3 / 30');
    expect(el.querySelector(`[data-testid="admin-user-roadmaps-cell-${learner.id}"]`)?.textContent?.trim()).toBe('2');
  });

  it('requires a reason before submitting a lock', () => {
    const cmp = fixture.componentInstance;
    cmp.open(learner, 'LOCK');
    cmp.submit();
    expect(service.setLock).not.toHaveBeenCalled();
    cmp.reason.set('abuse report');
    cmp.submit();
    expect(service.setLock).toHaveBeenCalledWith(learner.id, { is_locked: true, reason: 'abuse report' });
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

  it('fetches fresh user detail from backend when opening the detail drawer', () => {
    const el = fixture.nativeElement as HTMLElement;
    el.querySelector<HTMLButtonElement>('.account-link')!.click();
    fixture.detectChanges();
    expect(service.getUserDetail).toHaveBeenCalledWith(learner.id);
    expect(el.querySelector(`[data-testid="admin-user-roadmaps-${learner.id}"]`)?.textContent?.trim()).toBe('4');
    expect(el.querySelector('[data-testid="admin-user-detail-id"]')?.textContent?.trim()).toBe(learner.id);
    expect(el.querySelector('[data-testid="admin-user-detail-role"]')?.textContent?.trim()).toBe('LEARNER');
  });

  it('requires reason >= 5 chars to reveal PII and clears revealed PII on close', () => {
    const cmp = fixture.componentInstance;
    cmp.openRevealPii(learner);
    cmp.revealReason.set('1234');
    cmp.submitRevealPii();
    expect(service.revealPii).not.toHaveBeenCalled();

    cmp.revealReason.set('Ho tro doi soat #123');
    cmp.submitRevealPii();
    expect(service.revealPii).toHaveBeenCalledWith(learner.id, { reason: 'Ho tro doi soat #123' });
    expect(cmp.revealedPii()?.email).toBe('real-learner@example.com');
    expect(cmp.revealedPii()?.full_name).toBe('Nguyen Van Real');

    cmp.closeRevealPii();
    expect(cmp.revealedPii()).toBeNull();
    expect(cmp.revealTarget()).toBeNull();
    expect(cmp.revealReason()).toBe('');
  });
});
