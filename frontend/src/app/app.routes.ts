import { Routes } from '@angular/router';
import { authGuard } from './core/guards/auth.guard';
import { adminGuard } from './core/guards/admin.guard';
import { guestGuard } from './core/guards/guest.guard';
import { pendingChangesGuard } from './core/guards/pending-changes.guard';

export const routes: Routes = [
  {
    path: '',
    pathMatch: 'full',
    loadComponent: () => import('./features/marketing/landing/landing.component').then(m => m.LandingComponent)
  },
  {
    path: 'how-it-works',
    loadComponent: () => import('./features/marketing/how-it-works/how-it-works.component').then(m => m.HowItWorksComponent)
  },
  {
    path: 'features',
    loadComponent: () => import('./features/marketing/features/features.component').then(m => m.FeaturesComponent)
  },
  {
    path: 'pricing',
    loadComponent: () => import('./features/marketing/pricing/pricing.component').then(m => m.PricingComponent)
  },
  {
    path: 'faq',
    loadComponent: () => import('./features/marketing/faq/faq.component').then(m => m.FaqComponent)
  },
  {
    path: 'privacy',
    loadComponent: () =>
      import('./features/marketing/legal/privacy-policy/privacy-policy.component').then(m => m.PrivacyPolicyComponent)
  },
  {
    path: 'terms',
    loadComponent: () =>
      import('./features/marketing/legal/terms-of-service/terms-of-service.component').then(m => m.TermsOfServiceComponent)
  },
  {
    path: '',
    loadComponent: () => import('./layout/auth-layout/auth-layout.component').then(m => m.AuthLayoutComponent),
    children: [
      {
        path: 'sign-in',
        canActivate: [guestGuard],
        loadComponent: () => import('./features/auth/sign-in/sign-in.component').then(m => m.SignInComponent)
      },
      {
        path: 'sign-up',
        canActivate: [guestGuard],
        loadComponent: () => import('./features/auth/sign-up/sign-up.component').then(m => m.SignUpComponent)
      },
      {
        path: 'forgot-password',
        loadComponent: () => import('./features/auth/forgot-password/forgot-password.component').then(m => m.ForgotPasswordComponent)
      },
      {
        path: 'verify-otp',
        loadComponent: () => import('./features/auth/otp-validation/otp-validation.component').then(m => m.OtpValidationComponent)
      },
      {
        path: 'otp-validation',
        redirectTo: 'verify-otp'
      }
    ]
  },
  {
    path: 'auth',
    loadComponent: () => import('./layout/auth-layout/auth-layout.component').then(m => m.AuthLayoutComponent),
    children: [
      {
        path: '',
        redirectTo: 'sign-in',
        pathMatch: 'full'
      },
      {
        path: 'login',
        redirectTo: 'sign-in'
      },
      {
        path: 'sign-in',
        canActivate: [guestGuard],
        loadComponent: () => import('./features/auth/sign-in/sign-in.component').then(m => m.SignInComponent)
      },
      {
        path: 'sign-up',
        canActivate: [guestGuard],
        loadComponent: () => import('./features/auth/sign-up/sign-up.component').then(m => m.SignUpComponent)
      },
      {
        path: 'forgot-password',
        loadComponent: () => import('./features/auth/forgot-password/forgot-password.component').then(m => m.ForgotPasswordComponent)
      },
      {
        path: 'verify-otp',
        loadComponent: () => import('./features/auth/otp-validation/otp-validation.component').then(m => m.OtpValidationComponent)
      }
    ]
  },
  {
    path: 'admin',
    canActivate: [authGuard, adminGuard],
    loadChildren: () => import('./features/admin/admin.routes').then(m => m.ADMIN_ROUTES)
  },
  {
    path: '',
    loadComponent: () => import('./layout/main-layout/main-layout.component').then(m => m.MainLayoutComponent),
    canActivate: [authGuard],
    children: [
      {
        path: 'dashboard',
        loadComponent: () => import('./features/dashboard/dashboard.component').then(m => m.DashboardComponent)
      },
      {
        path: 'roadmaps',
        loadChildren: () => import('./features/roadmaps/roadmaps.routes').then(m => m.ROADMAPS_ROUTES)
      },
      {
        path: 'workspace',
        loadChildren: () => import('./features/workspace/workspace.routes').then(m => m.WORKSPACE_ROUTES)
      },
      {
        path: 'schedule',
        loadChildren: () => import('./features/schedule/schedule.routes').then(m => m.SCHEDULE_ROUTES)
      },
      {
        path: 'availability',
        canDeactivate: [pendingChangesGuard],
        loadComponent: () => import('./features/settings/pages/availability-config/availability-config.component').then(m => m.AvailabilityConfigComponent)
      },
      {
        path: 'tasks',
        loadChildren: () => import('./features/tasks/tasks.routes').then(m => m.TASKS_ROUTES)
      },
      {
        path: 'analytics',
        loadChildren: () => import('./features/analytics/analytics.routes').then(m => m.ANALYTICS_ROUTES)
      },
      {
        path: 'profile',
        loadChildren: () => import('./features/profile/profile.routes').then(m => m.PROFILE_ROUTES)
      },
      {
        path: 'settings',
        loadChildren: () => import('./features/settings/settings.routes').then(m => m.SETTINGS_ROUTES)
      },
      {
        path: 'checkout',
        loadComponent: () =>
          import('./features/billing/pages/checkout-page/checkout-page.component').then(
            m => m.CheckoutPageComponent
          )
      },
      {
        path: 'billing',
        loadChildren: () =>
          import('./features/billing/billing.routes').then(m => m.BILLING_ROUTES)
      },
      {
        path: 'notifications',
        loadComponent: () =>
          import('./features/notifications/pages/notifications-page/notifications-page.component').then(
            m => m.NotificationsPageComponent
          )
      }
    ]
  },
  {
    path: '403',
    data: { errorCode: 403 },
    loadComponent: () =>
      import('./features/errors/pages/error-page/error-page.component').then(m => m.ErrorPageComponent)
  },
  {
    path: '404',
    data: { errorCode: 404 },
    loadComponent: () =>
      import('./features/errors/pages/error-page/error-page.component').then(m => m.ErrorPageComponent)
  },
  {
    path: '500',
    data: { errorCode: 500 },
    loadComponent: () =>
      import('./features/errors/pages/error-page/error-page.component').then(m => m.ErrorPageComponent)
  },
  {
    path: '503',
    data: { errorCode: 503 },
    loadComponent: () =>
      import('./features/errors/pages/error-page/error-page.component').then(m => m.ErrorPageComponent)
  },
  {
    path: 'login',
    redirectTo: 'sign-in'
  },
  {
    path: 'register',
    redirectTo: 'sign-up'
  },
  {
    path: 'forgot-pass',
    redirectTo: 'forgot-password'
  },
  {
    path: '**',
    data: { errorCode: 404 },
    loadComponent: () =>
      import('./features/errors/pages/error-page/error-page.component').then(m => m.ErrorPageComponent)
  }
];
