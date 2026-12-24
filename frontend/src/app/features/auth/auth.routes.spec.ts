import { TestBed } from '@angular/core/testing';
import { provideRouter, Router } from '@angular/router';
import { provideHttpClient } from '@angular/common/http';
import { provideNoopAnimations } from '@angular/platform-browser/animations';
import { describe, it, expect, beforeEach } from 'vitest';
import { routes } from '../../app.routes';
import { AUTH_ROOT_ROUTES, AUTH_ROUTES } from './auth.routes';

describe('Auth routing parity', () => {
  it('keeps otp-validation redirect only in AUTH_ROOT_ROUTES, not AUTH_ROUTES', () => {
    expect(AUTH_ROOT_ROUTES.some((r) => r.path === 'otp-validation')).toBe(true);
    expect(AUTH_ROUTES.some((r) => r.path === 'otp-validation')).toBe(false);
  });

  describe('Router navigation', () => {
    let router: Router;

    beforeEach(() => {
      TestBed.configureTestingModule({
        providers: [provideRouter(routes), provideHttpClient(), provideNoopAnimations()],
      });
      router = TestBed.inject(Router);
    });

    it('redirects /otp-validation to /verify-otp', async () => {
      await router.navigateByUrl('/otp-validation');
      expect(router.url).toBe('/verify-otp');
    });

    it('does not redirect /auth/otp-validation to /auth/verify-otp (falls through to 404)', async () => {
      await router.navigateByUrl('/auth/otp-validation');
      expect(router.url).toBe('/auth/otp-validation');
      expect(router.routerState.snapshot.root.firstChild?.data['errorCode']).toBe(404);
    });
  });
});
