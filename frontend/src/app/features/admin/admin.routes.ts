import { Routes } from '@angular/router';

export const ADMIN_ROUTES: Routes = [
  {
    path: 'ai-config',
    loadComponent: () => import('./components/admin-ai-config-page.component').then(m => m.AdminAIConfigPageComponent),
  },
  {
    path: '',
    loadComponent: () =>
      import('./components/admin-dashboard-page.component').then(
        m => m.AdminDashboardPageComponent
      )
  }
];
