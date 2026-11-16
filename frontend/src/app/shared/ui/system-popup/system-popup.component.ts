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
  template: `
    @if (popup(); as config) {
      <div
        data-testid="system-popup-backdrop"
        (click)="onBackdropClick($event)"
        class="fixed inset-0 z-[1200] flex items-center justify-center bg-[var(--on-surface)]/30 p-4 backdrop-blur-[2px]"
      >
        <section
          #dialogEl
          tabindex="-1"
          role="dialog"
          aria-modal="true"
          aria-labelledby="ff-system-popup-title"
          aria-describedby="ff-system-popup-message"
          data-testid="system-popup-dialog"
          [attr.data-tone]="config.tone"
          class="w-full max-w-[440px] rounded-3xl border border-[var(--outline-variant)]/80 bg-[var(--surface-container-lowest)] p-6 text-[var(--on-surface)] shadow-2xl outline-none"
        >
          <div class="flex items-start justify-between gap-3">
            <div class="flex min-w-0 items-center gap-3">
              <div
                class="flex h-12 w-12 shrink-0 items-center justify-center rounded-full"
                [style.background-color]="toneVisual().haloBgVar"
                [style.color]="toneVisual().iconColorVar"
                aria-hidden="true"
              >
                <lucide-icon
                  [name]="toneVisual().icon"
                  [size]="22"
                  [strokeWidth]="1.75"
                />
              </div>

              @if (config.badge) {
                <span
                  data-testid="system-popup-badge"
                  class="inline-flex items-center rounded-full border border-[var(--outline-variant)]/70 bg-[var(--surface-container-low)] px-2.5 py-1 text-[11px] font-semibold tracking-wide text-[var(--on-surface-variant)]"
                >
                  {{ config.badge }}
                </span>
              }
            </div>

            @if (config.dismissible !== false) {
              <button
                type="button"
                data-testid="system-popup-close-btn"
                (click)="appPopup.close()"
                aria-label="Đóng thông báo"
                class="-mr-1 -mt-1 inline-flex h-9 w-9 shrink-0 cursor-pointer items-center justify-center rounded-full text-[var(--on-surface-variant)] transition-[color,background-color] duration-150 hover:bg-[var(--surface-container-low)] hover:text-[var(--on-surface)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--ring)]"
              >
                <lucide-icon name="x" [size]="16" [strokeWidth]="1.75" aria-hidden="true" />
              </button>
            }
          </div>

          <h2
            id="ff-system-popup-title"
            data-testid="system-popup-title"
            class="m-0 mt-4 font-[var(--font-serif)] text-xl font-semibold leading-snug text-[var(--on-surface)] [text-wrap:balance]"
          >
            {{ config.title }}
          </h2>

          <p
            id="ff-system-popup-message"
            data-testid="system-popup-message"
            class="m-0 mt-2 text-sm leading-relaxed text-[var(--on-surface-variant)] [text-wrap:pretty]"
          >
            {{ config.message }}
          </p>

          @if (config.note) {
            <div
              data-testid="system-popup-note"
              class="mt-4 flex items-center gap-2 rounded-2xl border border-[var(--outline-variant)]/70 bg-[var(--surface-container-low)] px-3.5 py-2.5 text-xs text-[var(--on-surface-variant)]"
            >
              <lucide-icon
                name="sparkles"
                [size]="14"
                [strokeWidth]="1.75"
                class="shrink-0 text-[var(--primary)]"
                aria-hidden="true"
              />
              <span>{{ config.note }}</span>
            </div>
          }

          <div class="mt-6 flex flex-wrap items-center justify-end gap-2.5">
            @if (config.secondaryAction; as secondary) {
              <button
                type="button"
                data-testid="system-popup-secondary-btn"
                (click)="appPopup.confirmAction(secondary)"
                [class]="getActionClass(secondary, config.tone, true)"
              >
                {{ secondary.label }}
              </button>
            }

            <button
              type="button"
              data-testid="system-popup-primary-btn"
              (click)="appPopup.confirmAction(config.primaryAction)"
              [class]="getActionClass(config.primaryAction, config.tone, false)"
            >
              {{ config.primaryAction.label }}
            </button>
          </div>
        </section>
      </div>
    }
  `,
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
