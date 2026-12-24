import {
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  HostListener,
  computed,
  effect,
  inject,
  viewChild,
} from '@angular/core';
import {
  AlertTriangle,
  CheckCircle2,
  Crown,
  Info,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  Sparkles,
  X,
} from 'lucide-angular';
import { AppPopupService, SystemPopupAction, SystemPopupTone } from '../../../core/services/app-popup.service';

interface PopupToneVisual {
  readonly icon: string;
  readonly haloBgVar: string;
  readonly iconColorVar: string;
}

@Component({
  selector: 'ff-system-popup',
  standalone: true,
  imports: [LucideAngularModule],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        Crown,
        AlertTriangle,
        CheckCircle2,
        Info,
        Sparkles,
        X,
      }),
    },
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './system-popup.component.html',
})
export class SystemPopupComponent {
  readonly appPopup = inject(AppPopupService);
  readonly popup = this.appPopup.activePopup;

  private readonly dialogEl = viewChild<ElementRef<HTMLElement>>('dialogEl');

  readonly toneVisual = computed<PopupToneVisual>(() => {
    const tone: SystemPopupTone = this.popup()?.tone ?? 'info';
    switch (tone) {
      case 'upgrade':
        return {
          icon: 'crown',
          haloBgVar: 'var(--warning-soft)',
          iconColorVar: 'var(--warning)',
        };
      case 'danger':
        return {
          icon: 'alert-triangle',
          haloBgVar: 'var(--error-soft)',
          iconColorVar: 'var(--error)',
        };
      case 'warn':
        return {
          icon: 'alert-triangle',
          haloBgVar: 'var(--warning-soft)',
          iconColorVar: 'var(--warning)',
        };
      case 'success':
        return {
          icon: 'check-circle-2',
          haloBgVar: 'var(--primary-soft)',
          iconColorVar: 'var(--primary)',
        };
      case 'info':
      default:
        return {
          icon: 'info',
          haloBgVar: 'var(--surface-container-low)',
          iconColorVar: 'var(--primary)',
        };
    }
  });

  constructor() {
    effect(() => {
      const current = this.popup();
      const el = this.dialogEl()?.nativeElement;
      if (current && el && typeof el.focus === 'function') {
        el.focus();
      }
    });
  }

  @HostListener('document:keydown.escape')
  onEscapeKey(): void {
    const current = this.popup();
    if (current && current.dismissible !== false) {
      this.appPopup.close();
    }
  }

  onBackdropClick(event: MouseEvent): void {
    const current = this.popup();
    if (!current || current.dismissible === false) {
      return;
    }
    if (event.target === event.currentTarget) {
      this.appPopup.close();
    }
  }

  getActionClass(
    action: SystemPopupAction,
    tone: SystemPopupTone,
    isSecondary: boolean,
  ): string {
    const base =
      'inline-flex min-h-10 cursor-pointer items-center justify-center rounded-full px-5 py-2 text-xs font-semibold transition-[opacity,background-color,border-color,color] duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--ring)]';

    const variant = action.variant ?? (isSecondary ? 'secondary' : tone === 'danger' ? 'danger' : 'primary');

    switch (variant) {
      case 'danger':
        return `${base} bg-[var(--destructive)] text-[var(--destructive-foreground)] hover:opacity-90`;
      case 'secondary':
        return `${base} border border-[var(--outline-variant)] bg-[var(--surface-container-low)] text-[var(--on-surface)] hover:border-[var(--primary)] hover:text-[var(--primary)]`;
      case 'primary':
      default:
        return `${base} bg-[var(--primary)] text-[var(--on-primary)] hover:bg-[var(--primary-container)]`;
    }
  }
}
