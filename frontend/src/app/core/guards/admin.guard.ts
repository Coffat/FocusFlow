import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';
import { map } from 'rxjs';
import { AuthService } from '../services/auth.service';
import { sanitizeReturnUrl } from './auth.guard';

export const adminGuard: CanActivateFn = (_route, state) => {
  const authService = inject(AuthService);
  const router = inject(Router);

  const requestedUrl = state?.url ?? '/admin';
  const safeReturnUrl = sanitizeReturnUrl(requestedUrl, '');

  const forbiddenTree = () =>
    router.createUrlTree(['/403'], {
      queryParams: { from: requestedUrl },
    });

  const signInTree = () =>
    safeReturnUrl
      ? router.createUrlTree(['/sign-in'], {
          queryParams: { returnUrl: safeReturnUrl },
        })
      : router.createUrlTree(['/sign-in']);

  if (authService.isAuthenticated()) {
    return authService.currentUser()?.role?.toLowerCase() === 'admin' ? true : forbiddenTree();
  }

  return authService.checkSession().pipe(
    map((isAuthed) => {
      if (!isAuthed) {
        return signInTree();
      }
      return authService.currentUser()?.role?.toLowerCase() === 'admin' ? true : forbiddenTree();
    }),
  );
};
