import {
  HttpContextToken,
  HttpErrorResponse,
  HttpInterceptorFn,
} from '@angular/common/http';
import { inject } from '@angular/core';
import { Router } from '@angular/router';
import { catchError, throwError } from 'rxjs';
import { normalizeApiError } from '../api/error-messages';
import { AppPopupService } from '../services/app-popup.service';
import { AppToastService } from '../services/app-toast.service';

/** Opt-out token for requests that handle error presentation entirely inline or silently. */
export const SKIP_GLOBAL_ERROR_TOAST = new HttpContextToken<boolean>(() => false);

export const errorInterceptor: HttpInterceptorFn = (req, next) => {
  const router = inject(Router);
  const appToast = inject(AppToastService);
  const appPopup = inject(AppPopupService);

  return next(req).pipe(
    catchError((err: unknown) => {
      const normalized = normalizeApiError(err);

      const isMaintenance =
        err instanceof HttpErrorResponse &&
        (err.headers?.get('X-Maintenance-Mode') === 'true' ||
          (err.status === 503 && normalized.code === 'SERVICE_MAINTENANCE'));

      if (isMaintenance) {
        const currentPath = (router.url ?? '').split('?')[0].split('#')[0];
        if (currentPath !== '/503') {
          void router.navigate(['/503'], {
            state: {
              correlationId: normalized.correlationId,
              retryAfterSeconds: normalized.retryAfterSeconds,
            },
          });
        }
      } else if (!req.context.get(SKIP_GLOBAL_ERROR_TOAST)) {
        if (normalized.code === 'QUOTA_EXHAUSTED') {
          appPopup.showQuotaExhausted();
        } else {
          const isNotificationRequest = req.url.includes('/notifications');
          const shouldNotify =
            normalized.isTimeout ||
            normalized.status === 429 ||
            normalized.status >= 500 ||
            (normalized.isOffline && !isNotificationRequest);

          if (shouldNotify) {
            appToast.fromApiError(normalized);
          }
        }
      }

      return throwError(() => err);
    }),
  );
};
