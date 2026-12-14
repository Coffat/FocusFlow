import { TestBed } from '@angular/core/testing';
import {
  HttpClient,
  HttpHeaders,
  provideHttpClient,
  withInterceptors,
} from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { CORRELATION_ID_HEADER, correlationInterceptor } from './correlation.interceptor';

describe('correlationInterceptor', () => {
  let http: HttpClient;
  let httpTesting: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(withInterceptors([correlationInterceptor])),
        provideHttpClientTesting(),
      ],
    });
    http = TestBed.inject(HttpClient);
    httpTesting = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpTesting.verify();
  });

  it('adds X-Correlation-ID header to /api/v1/ requests when missing', () => {
    http.get('/api/v1/roadmaps').subscribe();

    const req = httpTesting.expectOne('/api/v1/roadmaps');
    const correlationId = req.request.headers.get(CORRELATION_ID_HEADER);
    expect(correlationId).toBeTruthy();
    expect(correlationId?.length).toBeGreaterThan(8);
    req.flush({});
  });

  it('preserves existing X-Correlation-ID header if already set', () => {
    http
      .get('/api/v1/tasks', {
        headers: new HttpHeaders({ [CORRELATION_ID_HEADER]: 'custom-corr-123' }),
      })
      .subscribe();

    const req = httpTesting.expectOne('/api/v1/tasks');
    expect(req.request.headers.get(CORRELATION_ID_HEADER)).toBe('custom-corr-123');
    req.flush({});
  });

  it('does not attach X-Correlation-ID header to non-API asset requests', () => {
    http.get('/assets/color/palette.json').subscribe();

    const req = httpTesting.expectOne('/assets/color/palette.json');
    expect(req.request.headers.has(CORRELATION_ID_HEADER)).toBe(false);
    req.flush({});
  });
});
