import { Routes } from '@angular/router';
import { pendingChangesGuard } from '../../core/guards/pending-changes.guard';

export const WORKSPACE_ROUTES: Routes = [
  {
    path: '',
    canDeactivate: [pendingChangesGuard],
    loadComponent: () => import('./pages/workspace-page/workspace.component').then(m => m.WorkspaceComponent)
  }
];
