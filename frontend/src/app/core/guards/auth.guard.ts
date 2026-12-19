import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';
import { map } from 'rxjs';
import { AuthService } from '../services/auth.service';

const EXCLUDED_RETURN_PATHS = new Set<string>([
  '/',
  '/dashboard',
  '/sign-in',
  '/sign-up',
]);

export function sanitizeReturnUrl(url: string | null, fallback: string = '/dashboard'): string {
  if (!url) {
    return fallback;
  }

  const trimmed = url.trim();
  if (
    !trimmed.startsWith('/') ||
    trimmed.startsWith('//') ||
    trimmed.startsWith('/\\') ||
    /[\r\n]/.test(trimmed)
  ) {
    return fallback;
  }

  const pathOnly = trimmed.split('?')[0].split('#')[0];
  if (pathOnly === '/sign-in' || pathOnly === '/sign-up') {
    return fallback;
  }

  return trimmed;
}

function shouldAttachReturnUrl(url: string | undefined): url is string {
  if (!url) {
    return false;
  }
  const safe = sanitizeReturnUrl(url, '');
  if (!safe) {
    return false;
  }
  const pathOnly = safe.split('?')[0].split('#')[0];
  return !EXCLUDED_RETURN_PATHS.has(pathOnly);
}

export const authGuard: CanActivateFn = (_route, state) => {
  const authService = inject(AuthService);
  const router = inject(Router);

  if (authService.isAuthenticated()) {
    return true;
  }

  const targetUrl = state?.url;
  const redirectTree = shouldAttachReturnUrl(targetUrl)
    ? router.createUrlTree(['/sign-in'], { queryParams: { returnUrl: targetUrl } })
    : router.createUrlTree(['/sign-in']);

  return authService
    .checkSession()
    .pipe(map((isAuthed) => (isAuthed ? true : redirectTree)));
};
