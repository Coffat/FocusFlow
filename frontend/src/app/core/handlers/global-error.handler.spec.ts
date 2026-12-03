import { ErrorHandler } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { HttpErrorResponse } from '@angular/common/http';
import { Router, provideRouter } from '@angular/router';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { GlobalErrorHandler } from './global-error.handler';
import { AppToastService } from '../services/app-toast.service';

describe('GlobalErrorHandler', () => {
  let handler: GlobalErrorHandler;
  let router: Router;
  let mockToast: {
    warn: ReturnType<typeof vi.fn>;
    error: ReturnType<typeof vi.fn>;
  };
  let consoleErrorSpy: ReturnType<typeof vi.spyOn>;

  beforeEach(() => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date('2026-11-28T10:00:00Z'));

    mockToast = {
      warn: vi.fn(),
      error: vi.fn(),
    };
    consoleErrorSpy = vi.spyOn(console, 'error').mockImplementation(() => {});

    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        { provide: AppToastService, useValue: mockToast },
        { provide: ErrorHandler, useClass: GlobalErrorHandler },
      ],
    });

    handler = TestBed.inject(ErrorHandler) as GlobalErrorHandler;
    router = TestBed.inject(Router);
    vi.spyOn(router, 'navigate').mockResolvedValue(true);
  });

  afterEach(() => {
    vi.restoreAllMocks();
    vi.useRealTimers();
  });

  it('ignores HttpErrorResponse because HTTP interceptors handle them', () => {
    handler.handleError(new HttpErrorResponse({ status: 500 }));

    expect(consoleErrorSpy).not.toHaveBeenCalled();
    expect(mockToast.error).not.toHaveBeenCalled();
    expect(router.navigate).not.toHaveBeenCalled();
  });

  it('shows reload warning toast on dynamic import / ChunkLoadError', () => {
    handler.handleError(new Error('Failed to fetch dynamically imported module /chunk-ABC.js'));

    expect(mockToast.warn).toHaveBeenCalledWith(
      'Phiên bản mới đã được cập nhật',
      expect.stringContaining('tải lại trang'),
      expect.objectContaining({ dedupeKey: 'chunk-load-error' }),
    );
    expect(router.navigate).not.toHaveBeenCalled();
  });

  it('navigates to /500 with sanitized logging on fatal client errors and respects cooldown', () => {
    handler.handleError(
      new Error('Crash for learner@example.com with Bearer secret-token-123'),
    );

    expect(consoleErrorSpy).toHaveBeenCalledTimes(1);
    const logged = String(consoleErrorSpy.mock.calls[0][1]);
    expect(logged).not.toContain('learner@example.com');
    expect(logged).not.toContain('secret-token-123');
    expect(logged).toContain('[REDACTED_EMAIL]');
    expect(logged).toContain('Bearer [REDACTED]');

    expect(router.navigate).toHaveBeenCalledTimes(1);
    expect(router.navigate).toHaveBeenCalledWith(['/500'], { state: { source: 'client' } });

    // Second error within cooldown should not trigger navigation loop
    handler.handleError(new Error('Secondary error'));
    expect(router.navigate).toHaveBeenCalledTimes(1);
    expect(mockToast.error).toHaveBeenCalledTimes(1);
  });

  it('shows toast instead of navigating when already on an error page', () => {
    vi.spyOn(router, 'url', 'get').mockReturnValue('/500');

    handler.handleError(new Error('Error on /500'));

    expect(router.navigate).not.toHaveBeenCalled();
    expect(mockToast.error).toHaveBeenCalledTimes(1);
  });
});
