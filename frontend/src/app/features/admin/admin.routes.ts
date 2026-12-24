import { Routes } from '@angular/router';
import { AdminDashboardPageComponent } from './pages/admin-dashboard-page/admin-dashboard-page.component';

export const ADMIN_ROUTES: Routes = [{
  path: '',
  component: AdminDashboardPageComponent,
  children: [
    { path: '', loadComponent: () => import('./ui/admin-operations-panel/admin-operations-panel.component').then(m => m.AdminOperationsPanelComponent) },
    { path: 'users', loadComponent: () => import('./ui/admin-users-panel/admin-users-panel.component').then(m => m.AdminUsersPanelComponent) },
    { path: 'plans', loadComponent: () => import('./pages/admin-plans-page/admin-plans-page.component').then(m => m.AdminPlansPageComponent) },
    { path: 'billing', loadComponent: () => import('./ui/admin-billing-panel/admin-billing-panel.component').then(m => m.AdminBillingPanelComponent) },
    { path: 'telemetry', loadComponent: () => import('./ui/admin-telemetry-panel/admin-telemetry-panel.component').then(m => m.AdminTelemetryPanelComponent) },
    { path: 'ai-config', loadComponent: () => import('./pages/admin-ai-config-page/admin-ai-config-page.component').then(m => m.AdminAIConfigPageComponent) },
  ],
}];
