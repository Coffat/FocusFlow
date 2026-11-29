import { TestBed } from '@angular/core/testing';
import { Confirmation, ConfirmationService } from 'primeng/api';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { AppConfirmService } from './app-confirm.service';

describe('AppConfirmService', () => {
  let service: AppConfirmService;
  let mockConfirmationService: {
    confirm: ReturnType<typeof vi.fn>;
  };

  beforeEach(() => {
    mockConfirmationService = {
      confirm: vi.fn(),
    };

    TestBed.configureTestingModule({
      providers: [{ provide: ConfirmationService, useValue: mockConfirmationService }],
    });

    service = TestBed.inject(AppConfirmService);
  });

  it('ủy quyền ConfirmationService.confirm và resolve true khi accept', async () => {
    mockConfirmationService.confirm.mockImplementation((conf: Confirmation) => {
      conf.accept?.();
    });

    const result = await service.confirm({
      header: 'Xác nhận xóa',
      message: 'Bạn có chắc muốn xóa mục này?',
      acceptLabel: 'Xóa ngay',
      rejectLabel: 'Giữ lại',
      severity: 'danger',
    });

    expect(result).toBe(true);
    expect(mockConfirmationService.confirm).toHaveBeenCalledWith(
      expect.objectContaining({
        header: 'Xác nhận xóa',
        message: 'Bạn có chắc muốn xóa mục này?',
        acceptLabel: 'Xóa ngay',
        rejectLabel: 'Giữ lại',
        acceptButtonStyleClass: 'p-button-danger',
        rejectButtonStyleClass: 'p-button-text',
        dismissableMask: true,
        closeOnEscape: true,
      }),
    );
  });

  it('resolve false khi reject được gọi', async () => {
    mockConfirmationService.confirm.mockImplementation((conf: Confirmation) => {
      conf.reject?.();
    });

    const result = await service.confirm({
      header: 'Xác nhận',
      message: 'Tiếp tục?',
    });

    expect(result).toBe(false);
    expect(mockConfirmationService.confirm).toHaveBeenCalledWith(
      expect.objectContaining({
        acceptButtonStyleClass: 'p-button-primary',
      }),
    );
  });

  it('confirmDiscardUnsaved dùng cấu hình tiếng Việt cảnh báo mặc định và hỗ trợ thông điệp tùy chỉnh', async () => {
    mockConfirmationService.confirm.mockImplementation((conf: Confirmation) => {
      conf.accept?.();
    });

    const defaultRes = await service.confirmDiscardUnsaved();
    expect(defaultRes).toBe(true);
    expect(mockConfirmationService.confirm).toHaveBeenCalledWith(
      expect.objectContaining({
        header: 'Hủy các thay đổi chưa lưu?',
        message:
          'Nội dung bạn vừa chỉnh sửa chưa được lưu lại. Bạn có chắc muốn đóng mà không lưu không?',
        acceptLabel: 'Bỏ thay đổi',
        rejectLabel: 'Tiếp tục chỉnh sửa',
        acceptButtonStyleClass: 'p-button-warning',
      }),
    );

    await service.confirmDiscardUnsaved('Bạn đang làm dở bài kiểm tra.');
    expect(mockConfirmationService.confirm).toHaveBeenLastCalledWith(
      expect.objectContaining({
        message: 'Bạn đang làm dở bài kiểm tra.',
      }),
    );
  });

  it('trả về false an toàn khi thiếu ConfirmationService', async () => {
    TestBed.resetTestingModule();
    TestBed.configureTestingModule({});
    const standalone = TestBed.inject(AppConfirmService);

    await expect(
      standalone.confirm({
        header: 'Test',
        message: 'No ConfirmationService',
      }),
    ).resolves.toBe(false);
  });
});
