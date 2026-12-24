/**
 * Public API surface of the `roadmaps` feature slice.
 *
 * Architectural exception note (2026-12-24):
 * The default frontend guideline shares cross-slice code via `core/` or `shared/`.
 * To preserve ownership of roadmap-specific dialogs inside `features/roadmaps/` without
 * splitting domain logic, `features/dashboard/` is explicitly allowed (and constrained by
 * ESLint) to import only the named exports declared in this file.
 */
export type { PlanningStep, PriorKnowledgeLevel } from './models/roadmap.model';
export { RoadmapService } from './data/roadmap.service';
export { RoadmapWizardHostComponent } from './ui/dialogs/roadmap-wizard-host/roadmap-wizard-host.component';
export {
  type AdaptationConfirmEvent,
  AdaptationModalDialogComponent,
} from './ui/dialogs/adaptation-modal-dialog/adaptation-modal-dialog.component';
export { PrerequisiteAvailabilityDialogComponent } from './ui/dialogs/prerequisite-availability-dialog/prerequisite-availability-dialog.component';
