import { ChangeDetectionStrategy, Component, input, output } from '@angular/core';
import { StudySessionResponse, TimerTabMode } from '../../models/workspace.model';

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
  templateUrl: './workspace-clock-modes.component.html',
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
