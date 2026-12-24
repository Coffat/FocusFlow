import { Routes } from '@angular/router';
import { guestGuard } from '@core/guards/guest.guard';

const AUTH_SHARED_PAGES: Routes = [
  {
    path: 'sign-in',
    canActivate: [guestGuard],
    loadComponent: () =>
      import('./pages/sign-in/sign-in.component').then((m) => m.SignInComponent),
  },
  {
    path: 'sign-up',
    canActivate: [guestGuard],
    loadComponent: () =>
      import('./pages/sign-up/sign-up.component').then((m) => m.SignUpComponent),
  },
  {
    path: 'forgot-password',
    loadComponent: () =>
      import('./pages/forgot-password/forgot-password.component').then(
        (m) => m.ForgotPasswordComponent,
      ),
  },
  {
    path: 'verify-otp',
    loadComponent: () =>
      import('./pages/otp-validation/otp-validation.component').then(
        (m) => m.OtpValidationComponent,
      ),
  },
];

export const AUTH_ROOT_ROUTES: Routes = [
  ...AUTH_SHARED_PAGES,
  {
    path: 'otp-validation',
    redirectTo: 'verify-otp',
  },
];

export const AUTH_ROUTES: Routes = [
  {
    path: '',
    redirectTo: 'sign-in',
    pathMatch: 'full',
  },
  {
    path: 'login',
    redirectTo: 'sign-in',
  },
  ...AUTH_SHARED_PAGES,
];
