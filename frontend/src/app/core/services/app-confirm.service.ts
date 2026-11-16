import { Injectable, inject } from '@angular/core';
import { ConfirmationService } from 'primeng/api';

export type AppConfirmSeverity = 'danger' | 'warn' | 'primary';

export interface AppConfirmOptions {
  readonly header: string;
  readonly message: string;
  readonly acceptLabel?: string;
  readonly rejectLabel?: string;
  readonly severity?: AppConfirmSeverity;
  readonly icon?: string;
  readonly target?: EventTarget;
  readonly key?: string;
}

@Injectable({
  providedIn: 'root',
})
export class AppConfirmService {
  private readonly confirmationService = inject(ConfirmationService, { optional: true });

  confirm(options: AppConfirmOptions): Promise<boolean> {
    if (!this.confirmationService) {
      return Promise.resolve(false);
    }

    const severity: AppConfirmSeverity = options.severity ?? 'primary';
    const acceptButtonStyleClass =
      severity === 'danger'
        ? 'p-button-danger'
        : severity === 'warn'
          ? 'p-button-warning'
          : 'p-button-primary';

    return new Promise<boolean>((resolve) => {
      let settled = false;
      const settle = (value: boolean): void => {
        if (!settled) {
          settled = true;
          resolve(value);
        }
      };

      this.confirmationService!.confirm({
        header: options.header,
        message: options.message,
        acceptLabel: options.acceptLabel ?? 'Xác nhận',
        rejectLabel: options.rejectLabel ?? 'Hủy',
        acceptButtonStyleClass,
        rejectButtonStyleClass: 'p-button-text',
        icon: options.icon,
        target: options.target,
        key: options.key,
        dismissableMask: true,
        closeOnEscape: true,
        accept: () => settle(true),
        reject: () => settle(false),
      });
    });
  }

  confirmDiscardUnsaved(customMessage?: string): Promise<boolean> {
    return this.confirm({
      header: 'Hủy các thay đổi chưa lưu?',
      message:
        customMessage ??
        'Nội dung bạn vừa chỉnh sửa chưa được lưu lại. Bạn có chắc muốn đóng mà không lưu không?',
      acceptLabel: 'Bỏ thay đổi',
      rejectLabel: 'Tiếp tục chỉnh sửa',
      severity: 'warn',
    });
  }
}
