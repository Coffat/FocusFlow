import {
  ChangeDetectionStrategy,
  Component,
  HostListener,
  inject,
  input,
  output,
  signal,
} from '@angular/core';
import { CommonModule } from '@angular/common';
import { Router } from '@angular/router';
import {
  ArrowRight,
  CalendarDays,
  Check,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  SlidersHorizontal,
  X,
} from 'lucide-angular';

export type AvailabilitySetupOption = 'hybrid' | 'calendar';

@Component({
  selector: 'app-prerequisite-availability-dialog',
  standalone: true,
  imports: [CommonModule, LucideAngularModule],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        ArrowRight,
        CalendarDays,
        Check,
        SlidersHorizontal,
        X,
      }),
    },
  ],
  templateUrl: './prerequisite-availability-dialog.component.html',
  styleUrl: './prerequisite-availability-dialog.component.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class PrerequisiteAvailabilityDialogComponent {
  private readonly router = inject(Router);

  readonly open = input<boolean>(false);
  readonly returnUrl = input<string>('/roadmaps');

  readonly closeDialog = output<void>();
  readonly setupOptionSelected = output<AvailabilitySetupOption>();

  readonly selectedOption = signal<AvailabilitySetupOption>('hybrid');

  @HostListener('document:keydown.escape')
  onEscapeKey(): void {
    if (this.open()) {
      this.closeDialog.emit();
    }
  }

  selectOption(option: AvailabilitySetupOption): void {
    this.selectedOption.set(option);
  }

  onClose(): void {
    this.closeDialog.emit();
  }

  onBackdropClick(event: MouseEvent): void {
    if (event.target === event.currentTarget) {
      this.closeDialog.emit();
    }
  }

  proceed(): void {
    this.navigateWithOption(this.selectedOption());
  }

  directNavigate(option: AvailabilitySetupOption): void {
    this.selectedOption.set(option);
    this.navigateWithOption(option);
  }

  private navigateWithOption(option: AvailabilitySetupOption): void {
    this.setupOptionSelected.emit(option);
    this.closeDialog.emit();

    if (option === 'calendar') {
      this.router.navigate(['/settings'], {
        queryParams: {
          tab: 'calendar',
          focus: 'calendar',
          returnUrl: this.returnUrl(),
          autoOpen: 'true',
        },
      });
    } else {
      this.router.navigate(['/availability'], {
        queryParams: {
          returnUrl: this.returnUrl(),
          autoOpen: 'true',
        },
      });
    }
  }
}
