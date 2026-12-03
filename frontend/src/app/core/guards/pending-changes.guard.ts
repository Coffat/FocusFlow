import { inject } from '@angular/core';
import { CanDeactivateFn } from '@angular/router';
import { AppConfirmService } from '../services/app-confirm.service';

export interface HasPendingChanges {
  hasPendingChanges(): boolean;
  getPendingChangesMessage?(): string;
  getPendingChangesHeader?(): string;
}

export const pendingChangesGuard: CanDeactivateFn<HasPendingChanges> = (component) => {
  if (
    !component ||
    typeof component.hasPendingChanges !== 'function' ||
    !component.hasPendingChanges()
  ) {
    return true;
  }

  const appConfirm = inject(AppConfirmService);
  return appConfirm.confirm({
    header: component.getPendingChangesHeader?.() ?? 'Rời khỏi trang này?',
    message:
      component.getPendingChangesMessage?.() ??
      'Bạn có thay đổi chưa được lưu. Nếu rời đi ngay bây giờ, các chỉnh sửa này sẽ bị mất.',
    acceptLabel: 'Rời khỏi trang',
    rejectLabel: 'Ở lại',
    severity: 'warn',
  });
};
