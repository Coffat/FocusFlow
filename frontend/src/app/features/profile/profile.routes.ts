import { Routes } from '@angular/router';
import { pendingChangesGuard } from '../../core/guards/pending-changes.guard';

export const PROFILE_ROUTES: Routes = [
  {
    path: '',
    canDeactivate: [pendingChangesGuard],
    loadComponent: () =>
      import('./pages/profile-page/profile-page.component').then((m) => m.ProfilePageComponent),
  },
];
