import { ErrorHandler, Injectable, Injector, inject } from '@angular/core';
import { HttpErrorResponse } from '@angular/common/http';
import { Router } from '@angular/router';
import { AppToastService } from '../services/app-toast.service';

const ERROR_PAGE_PATHS = new Set<string>(['/403', '/404', '/500', '/503']);
const NAVIGATION_COOLDOWN_MS = 5_000;
const CHUNK_LOAD_ERROR_PATTERN =
  /ChunkLoadError|Loading chunk \d+ failed|Failed to fetch dynamically imported module|Importing a module script failed/i;

function unwrapError(error: unknown): unknown {
  if (typeof error === 'object' && error !== null && 'rejection' in error) {
    const rejection = (error as { rejection?: unknown }).rejection;
    if (rejection !== undefined) {
      return rejection;
    }
  }
  return error;
}

function extractRawErrorText(error: unknown): string {
  if (error instanceof Error) {
    return `${error.name}: ${error.message}`;
  }
  if (typeof error === 'string') {
    return error;
  }
  return 'Unknown client error';
}

function sanitizeForLog(text: string): string {
  return text
    .replace(/Bearer\s+[A-Za-z0-9\-._~+/]+=*/gi, 'Bearer [REDACTED]')
    .replace(/eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+/g, '[REDACTED_JWT]')
    .replace(/[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}/gi, '[REDACTED_EMAIL]')
    .replace(/([?&](?:token|access_token|refresh_token|secret|key|password)=)[^&\s]+/gi, '$1[REDACTED]');
}

function isChunkLoadError(error: unknown): boolean {
  const text = extractRawErrorText(error);
  return CHUNK_LOAD_ERROR_PATTERN.test(text);
}

@Injectable()
export class GlobalErrorHandler implements ErrorHandler {
  private readonly injector = inject(Injector);
  private isHandlingError = false;
  private lastFatalNavigationAt = 0;

  handleError(error: unknown): void {
    const unwrapped = unwrapError(error);

    if (unwrapped instanceof HttpErrorResponse) {
      return;
    }

    if (this.isHandlingError) {
      return;
    }

    this.isHandlingError = true;
    try {
      const appToast = this.injector.get(AppToastService, null);
      const router = this.injector.get(Router, null);

      if (isChunkLoadError(unwrapped)) {
        appToast?.warn(
          'Phiên bản mới đã được cập nhật',
          'Vui lòng tải lại trang để tiếp tục sử dụng ứng dụng.',
          {
            dedupeKey: 'chunk-load-error',
            life: 8_000,
          },
        );
        return;
      }

      const sanitized = sanitizeForLog(extractRawErrorText(unwrapped));
      console.error('[GlobalErrorHandler]', sanitized);

      const currentPath = (router?.url ?? '').split('?')[0].split('#')[0];
      const now = Date.now();
      const canNavigateTo500 =
        router !== null &&
        !ERROR_PAGE_PATHS.has(currentPath) &&
        now - this.lastFatalNavigationAt >= NAVIGATION_COOLDOWN_MS;

      if (canNavigateTo500) {
        this.lastFatalNavigationAt = now;
        void router
          .navigate(['/500'], { state: { source: 'client' } })
          .catch(() => {
            appToast?.error(
              'Đã xảy ra sự cố không mong muốn',
              'Vui lòng tải lại trang và thử lại.',
              { dedupeKey: 'global-client-error' },
            );
          });
      } else {
        appToast?.error(
          'Đã xảy ra sự cố không mong muốn',
          'Vui lòng tải lại trang và thử lại.',
          { dedupeKey: 'global-client-error' },
        );
      }
    } finally {
      this.isHandlingError = false;
    }
  }
}
