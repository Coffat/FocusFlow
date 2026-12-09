import { TestBed } from '@angular/core/testing';
import { MessageService } from 'primeng/api';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { AppToastService } from './app-toast.service';
import { NormalizedApiError } from '../api/error-messages';

describe('AppToastService', () => {
  let service: AppToastService;
  let mockMessageService: {
    add: ReturnType<typeof vi.fn>;
    clear: ReturnType<typeof vi.fn>;
  };

  beforeEach(() => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date('2026-11-28T10:00:00Z'));

    mockMessageService = {
      add: vi.fn(),
      clear: vi.fn(),
    };

    TestBed.configureTestingModule({
      providers: [{ provide: MessageService, useValue: mockMessageService }],
    });

    service = TestBed.inject(AppToastService);
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it('forwards success/info/warn/error with standard lifetimes and data payload', () => {
    service.success('Thành công', 'Đã lưu');
    service.info('Thông tin', 'Đang đồng bộ');
    service.warn('Cảnh báo', 'Sắp hết quota');
    service.error('Lỗi', 'Không thể xử lý', {
      correlationId: 'corr-999',
      retryAfterSeconds: 30,
    });

    expect(mockMessageService.add).toHaveBeenCalledTimes(4);
    expect(mockMessageService.add).toHaveBeenNthCalledWith(
      1,
      expect.objectContaining({
        severity: 'success',
        summary: 'Thành công',
        detail: 'Đã lưu',
        life: 3500,
        data: { correlationId: null, retryAfterSeconds: null },
      }),
    );
    expect(mockMessageService.add).toHaveBeenNthCalledWith(
      2,
      expect.objectContaining({ severity: 'info', life: 3500 }),
    );
    expect(mockMessageService.add).toHaveBeenNthCalledWith(
      3,
      expect.objectContaining({ severity: 'warn', life: 4500 }),
    );
    expect(mockMessageService.add).toHaveBeenNthCalledWith(
      4,
      expect.objectContaining({
        severity: 'error',
        life: 6000,
        data: { correlationId: 'corr-999', retryAfterSeconds: 30 },
      }),
    );
  });

  it('suppresses duplicate toasts within 2500ms and allows them again after window expires', () => {
    service.error('Lỗi máy chủ', 'Vui lòng thử lại');
    service.error('Lỗi máy chủ', 'Vui lòng thử lại');

    expect(mockMessageService.add).toHaveBeenCalledTimes(1);

    vi.advanceTimersByTime(2_499);
    service.error('Lỗi máy chủ', 'Vui lòng thử lại');
    expect(mockMessageService.add).toHaveBeenCalledTimes(1);

    vi.advanceTimersByTime(1);
    service.error('Lỗi máy chủ', 'Vui lòng thử lại');
    expect(mockMessageService.add).toHaveBeenCalledTimes(2);
  });

  it('supports custom dedupeKey across different messages', () => {
    service.warn('Cảnh báo 1', 'Chi tiết 1', { dedupeKey: 'shared-key' });
    service.warn('Cảnh báo 2', 'Chi tiết 2', { dedupeKey: 'shared-key' });

    expect(mockMessageService.add).toHaveBeenCalledTimes(1);
  });

  it('maps NormalizedApiError via fromApiError with correlationId and retryAfterSeconds', () => {
    const apiErr: NormalizedApiError = {
      status: 500,
      code: 'INTERNAL_ERROR',
      message: 'Máy chủ đang gặp sự cố nội bộ. Vui lòng thử lại sau.',
      details: null,
      correlationId: 'cid-500',
      retryAfterSeconds: null,
      isOffline: false,
      isTimeout: false,
    };

    service.fromApiError(apiErr);

    expect(mockMessageService.add).toHaveBeenCalledWith(
      expect.objectContaining({
        severity: 'error',
        summary: 'Đã xảy ra lỗi',
        detail: apiErr.message,
        life: 6000,
        data: { correlationId: 'cid-500', retryAfterSeconds: null },
      }),
    );
  });

  it('uses warn severity in fromApiError for offline, timeout, and 429 errors', () => {
    service.fromApiError({
      status: 429,
      code: 'AI_RATE_LIMIT_EXCEEDED',
      message: 'Quá nhiều yêu cầu.',
      details: null,
      correlationId: 'cid-429',
      retryAfterSeconds: 20,
      isOffline: false,
      isTimeout: false,
    });

    expect(mockMessageService.add).toHaveBeenCalledWith(
      expect.objectContaining({
        severity: 'warn',
        summary: 'Quá nhiều yêu cầu',
        data: { correlationId: 'cid-429', retryAfterSeconds: 20 },
      }),
    );
  });

  it('replaces raw machine code messages in fromApiError with learner-friendly copy', () => {
    service.fromApiError({
      status: 504,
      code: 'AI_GATEWAY_TIMEOUT',
      message: 'AI_GATEWAY_TIMEOUT',
      details: null,
      correlationId: 'cid-504',
      retryAfterSeconds: null,
      isOffline: false,
      isTimeout: true,
    });

    expect(mockMessageService.add).toHaveBeenCalledWith(
      expect.objectContaining({
        severity: 'warn',
        summary: 'Yêu cầu quá thời gian chờ',
        detail: expect.stringContaining('Hệ thống AI phản hồi quá chậm'),
      }),
    );
  });

  it('clears MessageService and resets deduplication cache', () => {
    service.info('A', 'B');
    service.clear();
    service.info('A', 'B');

    expect(mockMessageService.clear).toHaveBeenCalledTimes(1);
    expect(mockMessageService.add).toHaveBeenCalledTimes(2);
  });

  it('handles missing MessageService safely without throwing', () => {
    TestBed.resetTestingModule();
    TestBed.configureTestingModule({});
    const standaloneService = TestBed.inject(AppToastService);

    expect(() => standaloneService.info('No MessageService')).not.toThrow();
    expect(() => standaloneService.clear()).not.toThrow();
  });
});
