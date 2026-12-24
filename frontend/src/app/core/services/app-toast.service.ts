import { DOCUMENT, Injectable, inject } from '@angular/core';
import { MessageService } from 'primeng/api';
import { ERROR_CODE_MESSAGES_VI, NormalizedApiError } from '../api/error-messages';

export type AppToastSeverity = 'success' | 'info' | 'warn' | 'error';

export interface AppToastOptions {
  readonly life?: number;
  readonly sticky?: boolean;
  readonly closable?: boolean;
  readonly dedupeKey?: string;
  readonly correlationId?: string | null;
  readonly retryAfterSeconds?: number | null;
  readonly key?: string;
}

export interface AppToastData {
  readonly correlationId: string | null;
  readonly retryAfterSeconds: number | null;
}

const DEFAULT_LIFETIMES_MS: Record<AppToastSeverity, number> = {
  success: 3_500,
  info: 3_500,
  warn: 4_500,
  error: 6_000,
};

const DEDUPE_WINDOW_MS = 2_500;
const MAX_TRACKED_KEYS = 64;

@Injectable({
  providedIn: 'root',
})
export class AppToastService {
  private readonly messageService = inject(MessageService, { optional: true });
  private readonly document = inject(DOCUMENT);
  private readonly recentToasts = new Map<string, number>();

  success(summary: string, detail?: string, opts?: AppToastOptions): void {
    this.show('success', summary, detail, opts);
  }

  info(summary: string, detail?: string, opts?: AppToastOptions): void {
    this.show('info', summary, detail, opts);
  }

  warn(summary: string, detail?: string, opts?: AppToastOptions): void {
    this.show('warn', summary, detail, opts);
  }

  error(summary: string, detail?: string, opts?: AppToastOptions): void {
    this.show('error', summary, detail, opts);
  }

  fromApiError(err: NormalizedApiError, summary?: string): void {
    const severity: AppToastSeverity =
      err.isOffline || err.isTimeout || err.status === 429 ? 'warn' : 'error';

    const resolvedSummary =
      summary ??
      (err.isOffline
        ? 'Mất kết nối mạng'
        : err.isTimeout
          ? 'Yêu cầu quá thời gian chờ'
          : err.status === 429
            ? 'Quá nhiều yêu cầu'
            : 'Đã xảy ra lỗi');

    const rawMessage = (err.message ?? '').trim();
    const isMachineCode = /^[A-Z][A-Z0-9_]{2,}$/.test(rawMessage);
    const resolvedDetail =
      rawMessage && !isMachineCode
        ? rawMessage
        : (err.code ? ERROR_CODE_MESSAGES_VI[err.code] : undefined) ??
          'Đã xảy ra lỗi không mong muốn. Vui lòng thử lại.';

    const dedupeKey = `api-error|${err.status}|${err.code ?? ''}|${resolvedDetail}`;

    this.show(severity, resolvedSummary, resolvedDetail, {
      correlationId: err.correlationId,
      retryAfterSeconds: err.retryAfterSeconds,
      dedupeKey,
    });
  }

  clear(key?: string): void {
    this.recentToasts.clear();
    this.messageService?.clear(key);
  }

  private show(
    severity: AppToastSeverity,
    summary: string,
    detail?: string,
    opts?: AppToastOptions,
  ): void {
    const now = Date.now();
    const dedupeKey = opts?.dedupeKey ?? `${severity}|${summary}|${detail ?? ''}`;
    const lastShownAt = this.recentToasts.get(dedupeKey);

    if (lastShownAt !== undefined && now - lastShownAt < DEDUPE_WINDOW_MS) {
      return;
    }

    this.pruneExpiredEntries(now);
    this.recentToasts.set(dedupeKey, now);

    const data: AppToastData = {
      correlationId: opts?.correlationId ?? null,
      retryAfterSeconds: opts?.retryAfterSeconds ?? null,
    };

    if (this.document.defaultView?.matchMedia?.('(max-width: 767px)').matches) {
      this.messageService?.clear(opts?.key);
    }

    this.messageService?.add({
      severity,
      summary,
      detail,
      life: opts?.life ?? DEFAULT_LIFETIMES_MS[severity],
      sticky: opts?.sticky ?? false,
      closable: opts?.closable ?? true,
      ...(opts?.key ? { key: opts.key } : {}),
      data,
    });
  }

  private pruneExpiredEntries(now: number): void {
    if (this.recentToasts.size < MAX_TRACKED_KEYS) {
      return;
    }
    for (const [key, timestamp] of this.recentToasts.entries()) {
      if (now - timestamp >= DEDUPE_WINDOW_MS) {
        this.recentToasts.delete(key);
      }
    }
  }
}
