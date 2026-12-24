import { describe, it } from 'node:test';
import { RuleTester } from 'eslint';
import tseslint from 'typescript-eslint';
import { focusflowBoundaryPlugin } from './eslint-boundary-plugin.mjs';

const ruleTester = new RuleTester({
  languageOptions: {
    parser: tseslint.parser,
    ecmaVersion: 'latest',
    sourceType: 'module',
  },
});

const rule = focusflowBoundaryPlugin.rules['enforce-boundaries'];

describe('focusflow/enforce-boundaries ESLint rule', () => {
  it('validates allowed and forbidden imports after path resolution', () => {
    ruleTester.run('enforce-boundaries', rule, {
      valid: [
        {
          name: 'intra-slice relative and alias imports',
          filename: '/repo/frontend/src/app/features/roadmaps/pages/roadmap-page/roadmap-page.component.ts',
          code: `
            import { RoadmapService } from '../../data/roadmap.service';
            import type { RoadmapResponse } from '@features/roadmaps/models/roadmap.model';
            export const lazy = () => import('../../ui/kpi-card/kpi-card.component');
          `,
        },
        {
          name: 'feature importing core, shared, layout via alias or relative',
          filename: '/repo/frontend/src/app/features/tasks/pages/tasks-page/tasks-page.component.ts',
          code: `
            import { AuthService } from '@core/services/auth.service';
            import { AppIconComponent } from '@shared/ui/app-icon/app-icon.component';
            import { FloatingNavbarComponent } from '@layout/public-layout/floating-navbar/floating-navbar.component';
            import { API_ENDPOINTS } from '../../../../core/constants/api-endpoints';
          `,
        },
        {
          name: 'controlled exception: dashboard importing roadmaps public-api via alias, relative, and dynamic import()',
          filename: '/repo/frontend/src/app/features/dashboard/pages/dashboard-page/dashboard.component.ts',
          code: `
            import { RoadmapService } from '@features/roadmaps/public-api';
            import type { PlanningStep } from '../../../roadmaps/public-api';
            export const loadPublicApi = () => import('@features/roadmaps/public-api');
          `,
        },
        {
          name: 'app.routes.ts lazy-loading feature slices',
          filename: '/repo/frontend/src/app/app.routes.ts',
          code: `
            export const r = [
              { path: 'tasks', loadChildren: () => import('./features/tasks/tasks.routes') },
              { path: 'admin', loadChildren: () => import('@features/admin/admin.routes') },
            ];
          `,
        },
        {
          name: 'external packages are ignored',
          filename: '/repo/frontend/src/app/core/services/auth.service.ts',
          code: `
            import { Injectable } from '@angular/core';
            import { of } from 'rxjs';
          `,
        },
        {
          name: 'TypeScript references and relative paths follow the same allowed boundaries',
          filename: '/repo/frontend/src/app/features/dashboard/pages/dashboard-page/dashboard.component.ts',
          code: `
            export type Step = import('@features/roadmaps/public-api').PlanningStep;
            import Roadmaps = require('../../../../../app/features/roadmaps/public-api');
            export { Roadmaps };
            export * from '../../../../../assets/test-fixture';
          `,
        },
      ],
      invalid: [
        {
          name: 'dashboard importing roadmaps internal via alias',
          filename: '/repo/frontend/src/app/features/dashboard/pages/dashboard-page/dashboard.component.ts',
          code: `import { RoadmapService } from '@features/roadmaps/data/roadmap.service';`,
          errors: [{ messageId: 'forbiddenCrossSlice' }],
        },
        {
          name: 'dashboard importing roadmaps internal via relative path',
          filename: '/repo/frontend/src/app/features/dashboard/pages/dashboard-page/dashboard.component.ts',
          code: `import { RoadmapService } from '../../../roadmaps/data/roadmap.service';`,
          errors: [{ messageId: 'forbiddenCrossSlice' }],
        },
        {
          name: 'dashboard dynamic import() of roadmaps internal',
          filename: '/repo/frontend/src/app/features/dashboard/pages/dashboard-page/dashboard.component.ts',
          code: `export const x = () => import('../../../roadmaps/ui/dialogs/prove-mode-dialog/prove-mode-dialog.component');`,
          errors: [{ messageId: 'forbiddenCrossSlice' }],
        },
        {
          name: 'dashboard dynamic import() via alias of roadmaps internal',
          filename: '/repo/frontend/src/app/features/dashboard/pages/dashboard-page/dashboard.component.ts',
          code: `export const x = () => import('@features/roadmaps/data/roadmap.service');`,
          errors: [{ messageId: 'forbiddenCrossSlice' }],
        },
        {
          name: 'dashboard TypeScript import type and import-equals cannot reference a roadmap internal',
          filename: '/repo/frontend/src/app/features/dashboard/pages/dashboard-page/dashboard.component.ts',
          code: `
            export type Step = import('@features/roadmaps/models/roadmap.model').PlanningStep;
            import Roadmaps = require('@features/roadmaps/data/roadmap.service');
            export { Roadmaps };
          `,
          errors: [{ messageId: 'forbiddenCrossSlice' }, { messageId: 'forbiddenCrossSlice' }],
        },
        {
          name: 'cross-slice relative import is resolved from its source file through src/app',
          filename: '/repo/frontend/src/app/features/dashboard/pages/dashboard-page/dashboard.component.ts',
          code: `import { RoadmapService } from '../../../../../app/features/roadmaps/data/roadmap.service';`,
          errors: [{ messageId: 'forbiddenCrossSlice' }],
        },
        {
          name: 'non-dashboard slice importing roadmaps public-api (static and dynamic)',
          filename: '/repo/frontend/src/app/features/tasks/pages/tasks-page/tasks-page.component.ts',
          code: `
            import { RoadmapService } from '@features/roadmaps/public-api';
            export const y = () => import('../../../roadmaps/public-api');
          `,
          errors: [{ messageId: 'forbiddenCrossSlice' }, { messageId: 'forbiddenCrossSlice' }],
        },
        {
          name: 'deep relative cross-slice import (5+ levels) and path traversal bypass attempt',
          filename: '/repo/frontend/src/app/features/schedule/ui/dialogs/deep/nested/file.ts',
          code: `
            import { TaskService } from '../../../../../tasks/data/task.service';
            import { RoadmapService } from '@features/schedule/../roadmaps/data/roadmap.service';
          `,
          errors: [{ messageId: 'forbiddenCrossSlice' }, { messageId: 'forbiddenCrossSlice' }],
        },
        {
          name: 'cross-slice re-export (named and star)',
          filename: '/repo/frontend/src/app/features/analytics/data/analytics.store.ts',
          code: `
            export { TaskService } from '@features/tasks/data/task.service';
            export * from '../../schedule/models/schedule.model';
          `,
          errors: [{ messageId: 'forbiddenCrossSlice' }, { messageId: 'forbiddenCrossSlice' }],
        },
        {
          name: 'legacy paths still blocked inside feature slices (not overridden)',
          filename: '/repo/frontend/src/app/features/auth/pages/sign-in/sign-in.component.ts',
          code: `
            import { AUTH_ENDPOINTS } from '../../../../constant/api.constant';
            import type { LoginRequest } from '../../../../models/auth.interface';
            import { X } from '../../../../shared/components/bento-card/bento-card.component';
            export const z = () => import('@shared/components/roadmap-card/roadmap-card.component');
          `,
          errors: [
            { messageId: 'forbiddenLegacyPath' },
            { messageId: 'forbiddenLegacyPath' },
            { messageId: 'forbiddenLegacyPath' },
            { messageId: 'forbiddenLegacyPath' },
          ],
        },
        {
          name: 'core, shared, and layout cannot depend on features (static or dynamic)',
          filename: '/repo/frontend/src/app/core/services/auth.service.ts',
          code: `
            import { DashboardService } from '@features/dashboard/data/dashboard.service';
            export const load = () => import('../../features/workspace/models/workspace.model');
          `,
          errors: [{ messageId: 'forbiddenReverseLayer' }, { messageId: 'forbiddenReverseLayer' }],
        },
        {
          name: 'shared/ui cannot depend on features via deep relative',
          filename: '/repo/frontend/src/app/shared/ui/roadmap-card/roadmap-card.component.ts',
          code: `import type { DashboardActiveRoadmap } from '../../../features/dashboard/models/dashboard.model';`,
          errors: [{ messageId: 'forbiddenReverseLayer' }],
        },
        {
          name: 'layout cannot depend on features',
          filename: '/repo/frontend/src/app/layout/main-layout/main-layout.component.ts',
          code: `import { AdminUsersService } from '@features/admin/data/admin-users.service';`,
          errors: [{ messageId: 'forbiddenReverseLayer' }],
        },
        {
          name: 'Windows backslash filename still enforces cross-slice boundary',
          filename: 'D:\\repo\\frontend\\src\\app\\features\\billing\\pages\\checkout-page\\checkout-page.component.ts',
          code: `import { TaskService } from '../../../tasks/data/task.service';`,
          errors: [{ messageId: 'forbiddenCrossSlice' }],
        },
      ],
    });
  });
});
