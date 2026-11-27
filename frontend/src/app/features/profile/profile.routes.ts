import { Routes } from '@angular/router';
import { pendingChangesGuard } from '../../core/guards/pending-changes.guard';

export const PROFILE_ROUTES: Routes = [
  {
    path: '',
    canDeactivate: [pendingChangesGuard],
    loadComponent: () =>
      import('./components/profile-page.component').then((m) => m.ProfilePageComponent),
  },
];
