import { TestBed } from '@angular/core/testing';
import {
  HttpClient,
  HttpContext,
  HttpErrorResponse,
  provideHttpClient,
  withInterceptors,
} from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { Router, provideRouter } from '@angular/router';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { SKIP_GLOBAL_ERROR_TOAST, errorInterceptor } from './error.interceptor';
import { AppPopupService } from '../services/app-popup.service';
import { AppToastService } from '../services/app-toast.service';

describe('errorInterceptor', () => {
  let http: HttpClient;
  let httpTesting: HttpTestingController;
  let router: Router;
  let mockToast: {
    fromApiError: ReturnType<typeof vi.fn>;
  };
  let mockPopup: {
    showQuotaExhausted: ReturnType<typeof vi.fn>;
  };

  beforeEach(() => {
    mockToast = {
      fromApiError: vi.fn(),
    };
    mockPopup = {
      showQuotaExhausted: vi.fn(),
    };

    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        provideHttpClient(withInterceptors([errorInterceptor])),
        provideHttpClientTesting(),
        { provide: AppToastService, useValue: mockToast },
        { provide: AppPopupService, useValue: mockPopup },
      ],
    });

    http = TestBed.inject(HttpClient);
    httpTesting = TestBed.inject(HttpTestingController);
    router = TestBed.inject(Router);
    vi.spyOn(router, 'navigate').mockResolvedValue(true);
  });

  afterEach(() => {
    httpTesting.verify();
  });

  it('triggers global toast for 5xx errors and rethrows original error', () => {
    let caughtError: unknown;
    http.get('/api/v1/roadmaps').subscribe({
      error: (err) => {
        caughtError = err;
      },
    });

    const req = httpTesting.expectOne('/api/v1/roadmaps');
    req.flush(
      { code: 'INTERNAL_ERROR' },
      {
        status: 500,
        statusText: 'Internal Server Error',
        headers: { 'X-Correlation-ID': 'corr-500' },
      },
    );

    expect(caughtError).toBeInstanceOf(HttpErrorResponse);
    expect(mockToast.fromApiError).toHaveBeenCalledWith(
      expect.objectContaining({
        status: 500,
        correlationId: 'corr-500',
      }),
    );
  });

  it('triggers global toast for 429 rate-limit errors with retryAfterSeconds', () => {
    let caughtError: unknown;
    http.post('/api/v1/ai/plan', {}).subscribe({
      error: (err) => {
        caughtError = err;
      },
    });

    const req = httpTesting.expectOne('/api/v1/ai/plan');
    req.flush(
      { code: 'AI_RATE_LIMIT_EXCEEDED' },
      {
        status: 429,
        statusText: 'Too Many Requests',
        headers: { 'Retry-After': '45' },
      },
    );

    expect(caughtError).toBeInstanceOf(HttpErrorResponse);
    expect(mockToast.fromApiError).toHaveBeenCalledWith(
      expect.objectContaining({
        status: 429,
        retryAfterSeconds: 45,
      }),
    );
  });

  it('skips global toast when SKIP_GLOBAL_ERROR_TOAST context token is set', () => {
    let caughtError: unknown;
    http
      .get('/api/v1/tasks', {
        context: new HttpContext().set(SKIP_GLOBAL_ERROR_TOAST, true),
      })
      .subscribe({
        error: (err) => {
          caughtError = err;
        },
      });

    const req = httpTesting.expectOne('/api/v1/tasks');
    req.flush({ message: 'Failed' }, { status: 500, statusText: 'Internal Server Error' });

    expect(caughtError).toBeInstanceOf(HttpErrorResponse);
    expect(mockToast.fromApiError).not.toHaveBeenCalled();
  });

  it('does not toast on 4xx client validation errors (e.g. 400, 404, 422)', () => {
    let caughtError: unknown;
    http.get('/api/v1/tasks/missing').subscribe({
      error: (err) => {
        caughtError = err;
      },
    });

    const req = httpTesting.expectOne('/api/v1/tasks/missing');
    req.flush({ detail: 'Not found' }, { status: 404, statusText: 'Not Found' });

    expect(caughtError).toBeInstanceOf(HttpErrorResponse);
    expect(mockToast.fromApiError).not.toHaveBeenCalled();
  });

  it('suppresses offline toast for background /notifications requests', () => {
    let caughtError: unknown;
    http.get('/api/v1/notifications?limit=20&offset=0').subscribe({
      error: (err) => {
        caughtError = err;
      },
    });

    const req = httpTesting.expectOne('/api/v1/notifications?limit=20&offset=0');
    req.error(new ProgressEvent('error'));

    expect(caughtError).toBeInstanceOf(HttpErrorResponse);
    expect(mockToast.fromApiError).not.toHaveBeenCalled();
  });

  it('navigates to /503 when response signals X-Maintenance-Mode: true', () => {
    let caughtError: unknown;
    http.get('/api/v1/dashboard').subscribe({
      error: (err) => {
        caughtError = err;
      },
    });

    const req = httpTesting.expectOne('/api/v1/dashboard');
    req.flush(
      { code: 'SERVICE_MAINTENANCE' },
      {
        status: 503,
        statusText: 'Service Unavailable',
        headers: {
          'X-Maintenance-Mode': 'true',
          'X-Correlation-ID': 'maint-1',
          'Retry-After': '120',
        },
      },
    );

    expect(caughtError).toBeInstanceOf(HttpErrorResponse);
    expect(mockToast.fromApiError).not.toHaveBeenCalled();
    expect(router.navigate).toHaveBeenCalledWith(['/503'], {
      state: {
        correlationId: 'maint-1',
        retryAfterSeconds: 120,
      },
    });
  });

  it('navigates to /503 on 503 with SERVICE_MAINTENANCE code unless already on /503', () => {
    vi.spyOn(router, 'url', 'get').mockReturnValue('/503');

    http.get('/api/v1/dashboard').subscribe({ error: () => {} });
    const req = httpTesting.expectOne('/api/v1/dashboard');
    req.flush(
      { code: 'SERVICE_MAINTENANCE' },
      { status: 503, statusText: 'Service Unavailable' },
    );

    expect(router.navigate).not.toHaveBeenCalled();
  });

  it('triggers AppPopupService.showQuotaExhausted instead of toast on QUOTA_EXHAUSTED', () => {
    let caughtError: unknown;
    http.post('/api/v1/ai/roadmap', {}).subscribe({
      error: (err) => {
        caughtError = err;
      },
    });

    const req = httpTesting.expectOne('/api/v1/ai/roadmap');
    req.flush(
      { code: 'QUOTA_EXHAUSTED', detail: 'Hết lượt AI tháng này.' },
      { status: 429, statusText: 'Too Many Requests' },
    );

    expect(caughtError).toBeInstanceOf(HttpErrorResponse);
    expect(mockPopup.showQuotaExhausted).toHaveBeenCalledTimes(1);
    expect(mockToast.fromApiError).not.toHaveBeenCalled();
  });

  it('respects SKIP_GLOBAL_ERROR_TOAST for QUOTA_EXHAUSTED', () => {
    http
      .post(
        '/api/v1/ai/roadmap',
        {},
        { context: new HttpContext().set(SKIP_GLOBAL_ERROR_TOAST, true) },
      )
      .subscribe({ error: () => {} });

    const req = httpTesting.expectOne('/api/v1/ai/roadmap');
    req.flush({ code: 'QUOTA_EXHAUSTED' }, { status: 429, statusText: 'Too Many Requests' });

    expect(mockPopup.showQuotaExhausted).not.toHaveBeenCalled();
    expect(mockToast.fromApiError).not.toHaveBeenCalled();
  });
});
