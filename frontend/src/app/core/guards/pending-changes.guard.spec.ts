import { TestBed } from '@angular/core/testing';
import { ActivatedRouteSnapshot, RouterStateSnapshot } from '@angular/router';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { AppConfirmService } from '../services/app-confirm.service';
import { HasPendingChanges, pendingChangesGuard } from './pending-changes.guard';

describe('pendingChangesGuard', () => {
  let mockConfirmService: {
    confirm: ReturnType<typeof vi.fn>;
  };

  const route = {} as ActivatedRouteSnapshot;
  const state = {} as RouterStateSnapshot;

  beforeEach(() => {
    mockConfirmService = {
      confirm: vi.fn(),
    };

    TestBed.configureTestingModule({
      providers: [{ provide: AppConfirmService, useValue: mockConfirmService }],
    });
  });

  it('cho phép rời trang ngay nếu component không có thay đổi chưa lưu', () => {
    const cleanComponent: HasPendingChanges = {
      hasPendingChanges: () => false,
    };

    const result = TestBed.runInInjectionContext(() =>
      pendingChangesGuard(cleanComponent, route, state, state),
    );

    expect(result).toBe(true);
    expect(mockConfirmService.confirm).not.toHaveBeenCalled();
  });

  it('cho phép rời trang nếu component chưa triển khai hasPendingChanges', () => {
    const legacyComponent = {} as HasPendingChanges;

    const result = TestBed.runInInjectionContext(() =>
      pendingChangesGuard(legacyComponent, route, state, state),
    );

    expect(result).toBe(true);
    expect(mockConfirmService.confirm).not.toHaveBeenCalled();
  });

  it('hỏi xác nhận qua AppConfirmService khi hasPendingChanges() trả về true', async () => {
    mockConfirmService.confirm.mockResolvedValue(true);
    const dirtyComponent: HasPendingChanges = {
      hasPendingChanges: () => true,
    };

    const result = await TestBed.runInInjectionContext(() =>
      pendingChangesGuard(dirtyComponent, route, state, state),
    );

    expect(result).toBe(true);
    expect(mockConfirmService.confirm).toHaveBeenCalledWith({
      header: 'Rời khỏi trang này?',
      message: 'Bạn có thay đổi chưa được lưu. Nếu rời đi ngay bây giờ, các chỉnh sửa này sẽ bị mất.',
      acceptLabel: 'Rời khỏi trang',
      rejectLabel: 'Ở lại',
      severity: 'warn',
    });
  });

  it('hỗ trợ header và message tùy chỉnh từ component và chặn điều hướng khi người dùng chọn Ở lại', async () => {
    mockConfirmService.confirm.mockResolvedValue(false);
    const customComponent: HasPendingChanges = {
      hasPendingChanges: () => true,
      getPendingChangesHeader: () => 'Đang có phiên học chạy',
      getPendingChangesMessage: () => 'Rời đi sẽ tạm ngưng đồng hồ Pomodoro.',
    };

    const result = await TestBed.runInInjectionContext(() =>
      pendingChangesGuard(customComponent, route, state, state),
    );

    expect(result).toBe(false);
    expect(mockConfirmService.confirm).toHaveBeenCalledWith({
      header: 'Đang có phiên học chạy',
      message: 'Rời đi sẽ tạm ngưng đồng hồ Pomodoro.',
      acceptLabel: 'Rời khỏi trang',
      rejectLabel: 'Ở lại',
      severity: 'warn',
    });
  });
});
