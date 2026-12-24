import { Routes } from '@angular/router';
import { pendingChangesGuard } from '../../core/guards/pending-changes.guard';

export const ROADMAPS_ROUTES: Routes = [
  {
    path: '',
    loadComponent: () =>
      import('./pages/roadmaps-hub/roadmaps-hub.component').then(m => m.RoadmapsHubComponent),
  },
  {
    path: 'new',
    loadComponent: () =>
      import('./pages/roadmap-page/roadmap-page.component').then(m => m.RoadmapPageComponent),
  },
  {
    path: ':id',
    canDeactivate: [pendingChangesGuard],
    data: { fullCanvas: true },
    loadComponent: () =>
      import('./pages/roadmap-page/roadmap-page.component').then(m => m.RoadmapPageComponent),
  },
];
