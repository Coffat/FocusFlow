import { HttpInterceptorFn } from '@angular/common/http';

export const CORRELATION_ID_HEADER = 'X-Correlation-ID';

function generateCorrelationId(): string {
  const cryptoObj = globalThis.crypto;
  if (cryptoObj && typeof cryptoObj.randomUUID === 'function') {
    return cryptoObj.randomUUID();
  }

  if (cryptoObj && typeof cryptoObj.getRandomValues === 'function') {
    const bytes = new Uint8Array(16);
    cryptoObj.getRandomValues(bytes);
    bytes[6] = (bytes[6] & 0x0f) | 0x40;
    bytes[8] = (bytes[8] & 0x3f) | 0x80;
    const hex = Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('');
    return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
  }

  const timePart = Date.now().toString(36);
  const randPart = Math.random().toString(36).slice(2, 10);
  return `ff-${timePart}-${randPart}`;
}

function isApiV1Request(url: string): boolean {
  return url.startsWith('/api/v1/') || url.includes('/api/v1/');
}

export const correlationInterceptor: HttpInterceptorFn = (req, next) => {
  if (!isApiV1Request(req.url) || req.headers.has(CORRELATION_ID_HEADER)) {
    return next(req);
  }

  const correlatedReq = req.clone({
    headers: req.headers.set(CORRELATION_ID_HEADER, generateCorrelationId()),
  });

  return next(correlatedReq);
};
