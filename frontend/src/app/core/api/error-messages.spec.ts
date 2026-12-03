import { HttpErrorResponse, HttpHeaders } from '@angular/common/http';
import { TimeoutError } from 'rxjs';
import { afterEach, describe, expect, it, vi } from 'vitest';
import {
  ERROR_CODE_MESSAGES_VI,
  normalizeApiError,
  parseRetryAfterSeconds,
} from './error-messages';

describe('error-messages', () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  describe('parseRetryAfterSeconds', () => {
    it('returns null for null, empty, or invalid header values', () => {
      expect(parseRetryAfterSeconds(null)).toBeNull();
      expect(parseRetryAfterSeconds('')).toBeNull();
      expect(parseRetryAfterSeconds('   ')).toBeNull();
      expect(parseRetryAfterSeconds('not-a-date')).toBeNull();
    });

    it('parses integer seconds', () => {
      expect(parseRetryAfterSeconds('45')).toBe(45);
      expect(parseRetryAfterSeconds(' 0 ')).toBe(0);
    });

    it('parses HTTP-date relative to current time', () => {
      vi.useFakeTimers();
      vi.setSystemTime(new Date('2026-11-28T10:00:00Z'));
      expect(parseRetryAfterSeconds('Sat, 28 Nov 2026 10:02:00 GMT')).toBe(120);
      expect(parseRetryAfterSeconds('Sat, 28 Nov 2026 09:59:00 GMT')).toBe(0);
    });
  });

  describe('normalizeApiError', () => {
    it('returns fallback for null/undefined/unknown values', () => {
      const res = normalizeApiError(null, 'Custom fallback');
      expect(res).toEqual({
        status: 0,
        code: null,
        message: 'Custom fallback',
        details: null,
        correlationId: null,
        retryAfterSeconds: null,
        isOffline: false,
        isTimeout: false,
      });
    });

    it('normalizes RxJS TimeoutError to 504 REQUEST_TIMEOUT', () => {
      const timeoutErr = new TimeoutError();
      const res = normalizeApiError(timeoutErr);

      expect(res.status).toBe(504);
      expect(res.code).toBe('REQUEST_TIMEOUT');
      expect(res.isTimeout).toBe(true);
      expect(res.isOffline).toBe(false);
      expect(res.message).toBe(ERROR_CODE_MESSAGES_VI['REQUEST_TIMEOUT']);
    });

    it('normalizes HttpErrorResponse with status 0 to NETWORK_OFFLINE', () => {
      const err = new HttpErrorResponse({
        status: 0,
        statusText: 'Unknown Error',
        url: '/api/v1/roadmaps',
      });
      const res = normalizeApiError(err);

      expect(res.status).toBe(0);
      expect(res.code).toBe('NETWORK_OFFLINE');
      expect(res.isOffline).toBe(true);
      expect(res.isTimeout).toBe(false);
      expect(res.message).toBe(ERROR_CODE_MESSAGES_VI['NETWORK_OFFLINE']);
      expect(res.message).not.toContain('Http failure response');
    });

    it('reads correlationId from X-Correlation-ID header when missing from body', () => {
      const err = new HttpErrorResponse({
        status: 500,
        statusText: 'Internal Server Error',
        headers: new HttpHeaders({ 'X-Correlation-ID': 'corr-header-123' }),
        url: '/api/v1/tasks',
      });

      const res = normalizeApiError(err);
      expect(res.correlationId).toBe('corr-header-123');
      expect(res.message).not.toContain('Http failure response');
    });

    it('prefers correlation_id from body when present', () => {
      const err = new HttpErrorResponse({
        status: 500,
        error: { correlation_id: 'corr-body-456', code: 'AI_SERVICE_UNAVAILABLE' },
        headers: new HttpHeaders({ 'X-Correlation-ID': 'corr-header-123' }),
      });

      const res = normalizeApiError(err);
      expect(res.correlationId).toBe('corr-body-456');
      expect(res.code).toBe('AI_SERVICE_UNAVAILABLE');
      expect(res.message).toBe(ERROR_CODE_MESSAGES_VI['AI_SERVICE_UNAVAILABLE']);
    });

    it('maps all SRS domain error codes to Vietnamese copy when no body message is provided', () => {
      const requiredCodes = [
        'QUOTA_EXHAUSTED',
        'AI_GATEWAY_TIMEOUT',
        'AI_RATE_LIMIT_EXCEEDED',
        'AI_SERVICE_UNAVAILABLE',
        'AI_SCHEMA_VALIDATION_ERROR',
        'VALIDATION_OVERLOAD',
        'DEPENDENCY_CYCLE_DETECTED',
        'SOFT_OVERFLOW_CONFIRMATION_REQUIRED',
        'STALLED_TASK_REQUIRES_INTERVENTION',
        'TASK_BLOCKED_BY_PREDECESSOR',
        'TASK_WEEKLY_RESCHEDULE_BUDGET_EXCEEDED',
        'ROADMAP_ALREADY_PAUSED',
        'ROADMAP_NOT_PAUSED',
        'DUPLICATE_WEEKLY_REVIEW',
        'PAYMENT_METHOD_UNAVAILABLE',
        'PAYMENT_GATEWAY_ERROR',
        'INVALID_PAYMENT_STATE_TRANSITION',
        'BILLING_UNAVAILABLE',
        'BILLING_FORBIDDEN',
        'PAYMENT_TRANSACTION_NOT_FOUND',
        'PAYMENT_AMOUNT_MISMATCH',
        'REQUEST_TIMEOUT',
        'NETWORK_OFFLINE',
        'SERVICE_MAINTENANCE',
      ];

      for (const code of requiredCodes) {
        expect(ERROR_CODE_MESSAGES_VI[code]).toBeTruthy();
        const err = new HttpErrorResponse({
          status: 400,
          error: { code },
        });
        const res = normalizeApiError(err);
        expect(res.code).toBe(code);
        expect(res.message).toBe(ERROR_CODE_MESSAGES_VI[code]);
      }
    });

    it('strips "Value error, " prefix from FastAPI 422 validation detail array', () => {
      const err = new HttpErrorResponse({
        status: 422,
        error: {
          detail: [{ loc: ['body', 'title'], msg: 'Value error, Tiêu đề không hợp lệ.' }],
        },
      });
      const res = normalizeApiError(err);
      expect(res.message).toBe('Tiêu đề không hợp lệ.');
      expect(Array.isArray(res.details)).toBe(true);
    });

    it('preserves specific string detail from backend (e.g. auth errors)', () => {
      const err = new HttpErrorResponse({
        status: 401,
        error: { detail: 'Invalid credentials' },
      });
      expect(normalizeApiError(err).message).toBe('Invalid credentials');
    });

    it('reads Retry-After header and appends wait hint on 429', () => {
      const err = new HttpErrorResponse({
        status: 429,
        error: { code: 'AI_RATE_LIMIT_EXCEEDED' },
        headers: new HttpHeaders({ 'Retry-After': '30' }),
      });

      const res = normalizeApiError(err);
      expect(res.retryAfterSeconds).toBe(30);
      expect(res.message).toContain('Vui lòng thử lại sau 30 giây.');
    });

    it('reads retry_after_seconds from body when Retry-After header is absent', () => {
      const err = new HttpErrorResponse({
        status: 429,
        error: { retry_after_seconds: 15 },
      });

      const res = normalizeApiError(err);
      expect(res.retryAfterSeconds).toBe(15);
      expect(res.message).toContain('Vui lòng thử lại sau 15 giây.');
    });

    it('detects SERVICE_MAINTENANCE from X-Maintenance-Mode header on 503', () => {
      const err = new HttpErrorResponse({
        status: 503,
        headers: new HttpHeaders({ 'X-Maintenance-Mode': 'true', 'Retry-After': '120' }),
      });

      const res = normalizeApiError(err);
      expect(res.code).toBe('SERVICE_MAINTENANCE');
      expect(res.retryAfterSeconds).toBe(120);
      expect(res.message).toBe(ERROR_CODE_MESSAGES_VI['SERVICE_MAINTENANCE']);
    });

    it('never leaks raw Angular Http failure response text', () => {
      const statuses = [401, 403, 404, 409, 422, 429, 500, 502, 503, 504];
      for (const status of statuses) {
        const err = new HttpErrorResponse({
          status,
          statusText: 'Error',
          url: 'http://localhost:8000/api/v1/test',
        });
        const res = normalizeApiError(err);
        expect(res.message).not.toContain('Http failure response');
        expect(res.message.length).toBeGreaterThan(0);
      }
    });
  });
});
