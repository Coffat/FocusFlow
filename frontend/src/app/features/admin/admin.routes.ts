import { Routes } from '@angular/router';
import { AdminDashboardPageComponent } from './components/admin-dashboard-page.component';

export const ADMIN_ROUTES: Routes = [{
  path: '',
  component: AdminDashboardPageComponent,
  children: [
    { path: '', loadComponent: () => import('./components/admin-operations-panel.component').then(m => m.AdminOperationsPanelComponent) },
    { path: 'users', loadComponent: () => import('./components/admin-users-panel.component').then(m => m.AdminUsersPanelComponent) },
    { path: 'plans', loadComponent: () => import('./components/admin-plans-page.component').then(m => m.AdminPlansPageComponent) },
    { path: 'billing', loadComponent: () => import('./components/admin-billing-panel.component').then(m => m.AdminBillingPanelComponent) },
    { path: 'telemetry', loadComponent: () => import('./components/admin-telemetry-panel.component').then(m => m.AdminTelemetryPanelComponent) },
    { path: 'ai-config', loadComponent: () => import('./components/admin-ai-config-page.component').then(m => m.AdminAIConfigPageComponent) },
  ],
}];
