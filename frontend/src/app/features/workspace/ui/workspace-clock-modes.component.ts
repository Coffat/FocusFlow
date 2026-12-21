import { ChangeDetectionStrategy, Component, input, output } from '@angular/core';
import { StudySessionResponse, TimerTabMode } from '../models/workspace.model';

interface ModeTabItem {
  readonly id: TimerTabMode;
  readonly label: string;
  readonly testId: string;
}

const MODE_TABS: readonly ModeTabItem[] = [
  { id: 'pomodoro', label: 'Pomodoro', testId: 'mode-standard-btn' },
  { id: 'mvs', label: 'Phiên ngắn', testId: 'mode-mvs-btn' },
  { id: 'stopwatch', label: 'Đếm xuôi', testId: 'mode-stopwatch-btn' },
  { id: 'break', label: 'Nghỉ ngơi', testId: 'mode-break-btn' },
];

@Component({
  selector: 'ff-workspace-clock-modes',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { class: 'flex w-full justify-center' },
  template: `
    <div
      role="group"
      aria-label="Chế độ đồng hồ"
      class="grid w-full max-w-[21rem] grid-cols-4 gap-0.5 rounded-full border border-[var(--ws-border,var(--outline-variant))] bg-[var(--ws-surface-control,var(--surface))] p-1 backdrop-blur-sm"
    >
      @for (tab of modeTabs; track tab.id) {
        @let locked = isTabLocked(tab.id);
        <button
          type="button"
          [attr.data-testid]="tab.testId"
          [attr.aria-pressed]="activeTabMode() === tab.id"
          [disabled]="locked"
          [attr.title]="locked ? 'Đang trong phiên học' : null"
          (click)="selectTabMode.emit(tab.id)"
          class="min-h-8 min-w-0 cursor-pointer rounded-full px-1 py-1 text-center text-xs font-medium leading-tight text-[var(--ws-text-secondary,var(--on-surface-variant))] transition-colors enabled:aria-[pressed=false]:hover:bg-[var(--ws-surface-elevated,var(--surface-container-low))] focus-visible:outline-2 focus-visible:outline-[var(--ws-accent,var(--primary))] disabled:cursor-not-allowed disabled:opacity-50 aria-pressed:bg-[var(--ws-text-primary,var(--on-surface))] aria-pressed:text-[var(--ws-accent-contrast,var(--on-primary))]"
        >
          {{ tab.label }}
        </button>
      }
    </div>
  `,
})
export class WorkspaceClockModesComponent {
  readonly activeTabMode = input.required<TimerTabMode>();
  readonly activeSession = input.required<StudySessionResponse | null>();
  readonly selectTabMode = output<TimerTabMode>();

  protected readonly modeTabs = MODE_TABS;

  protected isTabLocked(tab: TimerTabMode): boolean {
    const session = this.activeSession();
    if (!session || session.status !== 'IN_PROGRESS') {
      return false;
    }
    if (tab === 'break') {
      return true;
    }
    if (session.session_mode === 'MVS') {
      return tab !== 'mvs';
    }
    return session.session_mode === 'STANDARD' && tab === 'mvs';
  }
}
