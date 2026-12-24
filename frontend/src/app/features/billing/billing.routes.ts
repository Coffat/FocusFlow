import { Routes } from '@angular/router';

export const BILLING_ROUTES: Routes = [
  {
    path: 'result',
    loadComponent: () =>
      import('./pages/billing-result-page/billing-result-page.component').then((m) => m.BillingResultPageComponent),
  },
  {
    path: '',
    redirectTo: '/checkout',
    pathMatch: 'full',
  },
];
