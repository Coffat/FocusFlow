import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';
import { map } from 'rxjs';
import { AuthService, resolveDefaultHomeRoute } from '../services/auth.service';

export const guestGuard: CanActivateFn = () => {
  const authService = inject(AuthService);
  const router = inject(Router);

  if (authService.isAuthenticated()) {
    return router.createUrlTree([resolveDefaultHomeRoute(authService.currentUser()?.role)]);
  }

  return authService.checkSession().pipe(
    map((isAuthed) =>
      isAuthed
        ? router.createUrlTree([resolveDefaultHomeRoute(authService.currentUser()?.role)])
        : true,
    ),
  );
};
