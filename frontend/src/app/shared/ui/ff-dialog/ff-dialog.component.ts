import { DOCUMENT } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  ElementRef,
  computed,
  effect,
  inject,
  input,
  output,
  viewChild,
} from '@angular/core';
import { Dialog } from 'primeng/dialog';
import { LucideAngularModule, X } from 'lucide-angular';

export type FfDialogSize = 'sm' | 'md' | 'lg' | 'xl';

let nextFfDialogId = 0;

const HIGHER_OVERLAY_SELECTOR =
  '[data-testid="global-confirm-dialog"], [data-testid="system-popup-dialog"], [data-testid="consent-required-dialog"]';

const FOCUSABLE_SELECTOR = [
  'a[href]',
  'button:not([disabled])',
  'textarea:not([disabled])',
  'input:not([disabled]):not([type="hidden"])',
  'select:not([disabled])',
  '[tabindex]:not([tabindex="-1"])',
]
  .map((selector) => `${selector}:not([aria-hidden="true"]):not(.p-hidden-focusable)`)
  .join(', ');

@Component({
  selector: 'ff-dialog',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [Dialog, LucideAngularModule],
  host: {
    '(document:keydown.escape)': 'onDocumentEscape($event)',
  },
  template: `
    <p-dialog
      [visible]="visible()"
      [modal]="true"
      [draggable]="false"
      [resizable]="false"
      [closable]="false"
      [closeOnEscape]="false"
      [dismissableMask]="false"
      [focusTrap]="true"
      [focusOnShow]="false"
      [blockScroll]="true"
      [appendTo]="appendTo()"
      [styleClass]="computedStyleClass()"
      [maskStyleClass]="computedMaskStyleClass()"
      [pt]="dialogPt()"
    >
      <ng-template #headless>
        <div #dialogShell class="ff-dialog-shell" tabindex="-1">
          <header class="ff-dialog-header">
            <div
              class="mx-auto mb-2.5 h-1 w-9 rounded-full bg-[var(--outline)]/25 sm:hidden"
              aria-hidden="true"
            ></div>

            <div class="flex items-start justify-between gap-3">
              <div class="min-w-0 flex-1">
                @if (eyebrow(); as eyebrowText) {
                  <p class="m-0 mb-1 text-xs font-medium text-[var(--on-surface-variant)]">
                    {{ eyebrowText }}
                  </p>
                }

                @if (title(); as titleText) {
                  <h2
                    [id]="resolvedTitleId()"
                    class="m-0 text-lg font-semibold leading-snug tracking-tight text-[var(--on-surface)] [text-wrap:balance]"
                  >
                    {{ titleText }}
                  </h2>
                }

                @if (subtitle(); as subtitleText) {
                  <p class="m-0 mt-1 text-[13px] leading-relaxed text-[var(--on-surface-variant)] [text-wrap:pretty]">
                    {{ subtitleText }}
                  </p>
                }

                <div class="ff-dialog-header-meta mt-2.5"><ng-content select="[ffDialogHeaderMeta]" /></div>
              </div>

              @if (showCloseButton()) {
                <button
                  type="button"
                  data-testid="ff-dialog-close-btn"
                  (click)="requestClose()"
                  [attr.aria-label]="closeAriaLabel()"
                  class="-mr-2 -mt-1.5 inline-flex h-11 w-11 shrink-0 cursor-pointer items-center justify-center rounded-xl text-[var(--on-surface-variant)] transition-[color,background-color] duration-150 hover:bg-[var(--surface-container-low)] hover:text-[var(--on-surface)] active:bg-[var(--surface-container)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--ring)]"
                >
                  <lucide-icon [img]="closeIcon" [size]="18" aria-hidden="true" />
                </button>
              }
            </div>
          </header>

          <div class="ff-dialog-body">
            <ng-content />
          </div>

          <footer class="ff-dialog-footer"><ng-content select="[ffDialogFooter]" /></footer>
        </div>
      </ng-template>
    </p-dialog>
  `,
})
export class FfDialogComponent {
  private readonly document = inject(DOCUMENT);
  private readonly destroyRef = inject(DestroyRef);
  private readonly generatedTitleId = `ff-dialog-title-${++nextFfDialogId}`;
  private readonly dialogShell = viewChild<ElementRef<HTMLElement>>('dialogShell');
  private previouslyFocusedElement: HTMLElement | null = null;
  private hasFocusedCurrentOpen = false;
  protected readonly closeIcon = X;

  readonly visible = input<boolean>(false);
  readonly size = input<FfDialogSize>('md');
  readonly eyebrow = input<string | null>(null);
  readonly title = input<string>('');
  readonly subtitle = input<string | null>(null);
  readonly titleId = input<string | null>(null);
  readonly ariaLabel = input<string | null>(null);
  readonly showCloseButton = input<boolean>(true);
  readonly closeAriaLabel = input<string>('Đóng hộp thoại');
  readonly dismissableMask = input<boolean>(false);
  readonly closeOnEscape = input<boolean>(true);
  readonly appendTo = input<'self' | 'body'>('self');
  readonly styleClass = input<string>('');
  readonly maskStyleClass = input<string>('');
  readonly dialogTestId = input<string | null>(null);

  readonly closeRequested = output<void>();

  protected readonly resolvedTitleId = computed(
    () => this.titleId() ?? this.generatedTitleId
  );

  protected readonly hasVisibleTitle = computed(
    () => this.title().trim().length > 0
  );

  protected readonly computedStyleClass = computed(() => {
    const custom = this.styleClass().trim();
    return ['ff-dialog', `ff-dialog--${this.size()}`, custom].filter(Boolean).join(' ');
  });

  protected readonly computedMaskStyleClass = computed(() => {
    const custom = this.maskStyleClass().trim();
    return ['ff-dialog-mask', custom].filter(Boolean).join(' ');
  });

  private readonly onMaskMouseDown = (event: MouseEvent): void => {
    if (!this.visible() || !this.dismissableMask()) {
      return;
    }
    if (event.target === event.currentTarget) {
      this.requestClose();
    }
  };

  protected readonly dialogPt = computed(() => ({
    root: {
      'aria-labelledby': this.hasVisibleTitle() ? this.resolvedTitleId() : null,
      'aria-label': this.hasVisibleTitle() ? null : this.ariaLabel(),
      ...(this.dialogTestId() ? { 'data-testid': this.dialogTestId() } : {}),
    },
    mask: {
      onMousedown: this.onMaskMouseDown,
    },
  }));

  constructor() {
    // PrimeNG Dialog.focusOnShow skips headless templates because contentViewChild is absent.
    effect(() => {
      const isOpen = this.visible();
      const shell = this.dialogShell()?.nativeElement ?? null;

      if (isOpen) {
        if (!this.hasFocusedCurrentOpen) {
          if (!this.previouslyFocusedElement) {
            const active = this.document.activeElement;
            if (
              active instanceof HTMLElement &&
              active !== this.document.body &&
              (!shell || !shell.contains(active))
            ) {
              this.previouslyFocusedElement = active;
            }
          }
          if (shell) {
            this.hasFocusedCurrentOpen = true;
            queueMicrotask(() => {
              if (!this.visible() || !shell.isConnected) {
                return;
              }
              const active = this.document.activeElement;
              if (active instanceof HTMLElement && shell.contains(active)) {
                return;
              }
              this.focusInitialElement(shell);
            });
          }
        }
      } else if (this.hasFocusedCurrentOpen || this.previouslyFocusedElement) {
        this.hasFocusedCurrentOpen = false;
        this.restoreFocus();
      }
    });

    this.destroyRef.onDestroy(() => {
      this.restoreFocus();
    });
  }

  protected onDocumentEscape(event: Event): void {
    if (!this.visible() || !this.closeOnEscape()) {
      return;
    }
    // Yield Escape to higher-priority overlays (confirm dialog, system popup, consent dialog) if open.
    if (this.document.querySelector(HIGHER_OVERLAY_SELECTOR)) {
      return;
    }
    event.preventDefault();
    this.requestClose();
  }

  protected requestClose(): void {
    this.closeRequested.emit();
  }

  private focusInitialElement(shell: HTMLElement): void {
    const autoFocusTarget = shell.querySelector<HTMLElement>('[autofocus], [data-autofocus]');
    if (autoFocusTarget) {
      autoFocusTarget.focus();
      return;
    }

    const regions: Array<HTMLElement | null> = [
      shell.querySelector<HTMLElement>('.ff-dialog-body'),
      shell.querySelector<HTMLElement>('.ff-dialog-footer'),
      shell.querySelector<HTMLElement>('.ff-dialog-header'),
    ];
    for (const region of regions) {
      const target = region?.querySelector<HTMLElement>(FOCUSABLE_SELECTOR);
      if (target) {
        target.focus();
        return;
      }
    }

    shell.focus();
  }

  private restoreFocus(): void {
    const target = this.previouslyFocusedElement;
    this.previouslyFocusedElement = null;
    if (
      target &&
      target.isConnected &&
      !this.document.querySelector(HIGHER_OVERLAY_SELECTOR)
    ) {
      target.focus();
    }
  }
}
