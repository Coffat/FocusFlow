import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  computed,
  inject,
  input,
  output,
  signal,
} from '@angular/core';
import { RouterLink } from '@angular/router';
import {
  AlertTriangle,
  Check,
  Copy,
  Info,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  RefreshCw,
  X,
} from 'lucide-angular';

export type ErrorStateTone = 'error' | 'warn' | 'info';

@Component({
  selector: 'ff-error-state',
  standalone: true,
  imports: [RouterLink, LucideAngularModule],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        AlertTriangle,
        Info,
        RefreshCw,
        Copy,
        Check,
        X,
      }),
    },
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section
      [attr.role]="ariaRole()"
      [attr.aria-live]="ariaLive()"
      class="relative min-w-0 max-w-full rounded-2xl border bg-[var(--surface-container-lowest)] shadow-xs transition-colors duration-150"
      [style.border-color]="accentTokens().border"
      [class]="compact() ? 'p-4' : 'px-6 py-8 sm:px-8 sm:py-10'"
    >
      @if (dismissible()) {
        <button
          type="button"
          (click)="dismiss.emit()"
          aria-label="Đóng thông báo lỗi"
          data-testid="ff-error-dismiss-btn"
          class="absolute right-3 top-3 inline-flex h-9 w-9 shrink-0 cursor-pointer items-center justify-center rounded-full text-[var(--on-surface-variant)] transition-[color,background-color] duration-150 hover:bg-[var(--surface-container-low)] hover:text-[var(--on-surface)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--ring)]"
        >
          <lucide-icon name="x" [size]="16" [strokeWidth]="1.75" aria-hidden="true" />
        </button>
      }

      @if (compact()) {
        <div class="flex items-start gap-3.5" [class.pr-9]="dismissible()">
          <div
            class="flex h-10 w-10 shrink-0 items-center justify-center rounded-full"
            [style.background-color]="accentTokens().bg"
            [style.color]="accentTokens().fg"
            aria-hidden="true"
          >
            <lucide-icon [name]="iconName()" [size]="18" [strokeWidth]="1.75" />
          </div>

          <div class="min-w-0 flex-1">
            <div class="flex flex-wrap items-center gap-2">
              <h3
                class="m-0 font-[var(--font-serif)] text-base font-medium leading-snug text-[var(--on-surface)] [text-wrap:balance]"
              >
                {{ title() }}
              </h3>

              @if (showTechnicalCode() && code(); as errorCode) {
                <span
                  data-testid="ff-error-code-tag"
                  class="inline-flex items-center rounded-full border border-[var(--outline-variant)]/70 bg-[var(--surface-container-low)] px-2 py-0.5 font-[var(--font-mono)] text-[11px] font-medium tracking-wide text-[var(--on-surface-variant)]"
                >
                  {{ errorCode }}
                </span>
              }
            </div>

            <p
              class="m-0 mt-1 text-xs leading-relaxed text-[var(--on-surface-variant)] [text-wrap:pretty]"
            >
              {{ message() }}
            </p>

            @if (hasActions()) {
              <div class="mt-3.5 flex flex-wrap items-center gap-2.5">
                @if (showRetry()) {
                  <button
                    type="button"
                    (click)="retry.emit()"
                    data-testid="ff-error-retry-btn"
                    class="inline-flex min-h-9 cursor-pointer items-center justify-center gap-2 rounded-full bg-[var(--primary)] px-4 py-1.5 text-xs font-medium text-[var(--on-primary)] transition-opacity duration-150 hover:opacity-90 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--ring)]"
                  >
                    <lucide-icon name="refresh-cw" [size]="14" [strokeWidth]="1.75" aria-hidden="true" />
                    <span>{{ retryLabel() }}</span>
                  </button>
                }

                @if (secondaryActionLabel()) {
                  @if (secondaryRouterLink(); as link) {
                    <a
                      [routerLink]="link"
                      (click)="secondaryAction.emit()"
                      data-testid="ff-error-secondary-link"
                      class="inline-flex min-h-9 items-center justify-center gap-1.5 rounded-full border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-4 py-1.5 text-xs font-medium text-[var(--on-surface)] no-underline transition-[border-color,color] duration-150 hover:border-[var(--primary)] hover:text-[var(--primary)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--ring)]"
                    >
                      {{ secondaryActionLabel() }}
                    </a>
                  } @else {
                    <button
                      type="button"
                      (click)="secondaryAction.emit()"
                      data-testid="ff-error-secondary-btn"
                      class="inline-flex min-h-9 cursor-pointer items-center justify-center gap-1.5 rounded-full border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-4 py-1.5 text-xs font-medium text-[var(--on-surface)] transition-[border-color,color] duration-150 hover:border-[var(--primary)] hover:text-[var(--primary)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--ring)]"
                    >
                      {{ secondaryActionLabel() }}
                    </button>
                  }
                }
              </div>
            }

            @if (correlationId(); as cid) {
              <div class="mt-3 flex flex-wrap items-center gap-2 text-[11px] text-[var(--on-surface-variant)]">
                <button
                  type="button"
                  (click)="copyCorrelationId(cid)"
                  [attr.aria-label]="'Sao chép mã hỗ trợ ' + cid"
                  data-testid="ff-error-copy-correlation-btn"
                  class="inline-flex min-h-7 max-w-full cursor-pointer items-center gap-1.5 rounded px-1 py-0.5 text-[11px] text-[var(--on-surface-variant)] transition-colors duration-150 hover:text-[var(--on-surface)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--ring)]"
                >
                  <span class="shrink-0">Mã hỗ trợ:</span>
                  <code class="truncate font-[var(--font-mono)] text-[11px] text-[var(--on-surface)]">
                    {{ cid }}
                  </code>
                  <span aria-hidden="true" class="text-[var(--outline)]/70">·</span>
                  <span class="shrink-0 underline decoration-[var(--outline-variant)] underline-offset-2">
                    Sao chép
                  </span>
                  <lucide-icon
                    [name]="copied() ? 'check' : 'copy'"
                    [size]="12"
                    [strokeWidth]="1.75"
                    class="shrink-0"
                    [style.color]="copied() ? 'var(--primary)' : 'currentColor'"
                    aria-hidden="true"
                  />
                </button>

                <span
                  aria-live="polite"
                  class="text-[11px] font-medium text-[var(--primary)]"
                >
                  @if (copied()) {
                    Đã sao chép
                  }
                </span>
              </div>
            }
          </div>
        </div>
      } @else {
        <div class="mx-auto flex max-w-md flex-col items-center text-center">
          <div
            class="flex h-12 w-12 items-center justify-center rounded-full"
            [style.background-color]="accentTokens().bg"
            [style.color]="accentTokens().fg"
            aria-hidden="true"
          >
            <lucide-icon [name]="iconName()" [size]="22" [strokeWidth]="1.75" />
          </div>

          <div class="mt-4 flex flex-wrap items-center justify-center gap-2">
            <h3
              class="m-0 font-[var(--font-serif)] text-lg font-medium leading-snug text-[var(--on-surface)] [text-wrap:balance] sm:text-xl"
            >
              {{ title() }}
            </h3>

            @if (showTechnicalCode() && code(); as errorCode) {
              <span
                data-testid="ff-error-code-tag"
                class="inline-flex items-center rounded-full border border-[var(--outline-variant)]/70 bg-[var(--surface-container-low)] px-2.5 py-0.5 font-[var(--font-mono)] text-[11px] font-medium tracking-wide text-[var(--on-surface-variant)]"
              >
                {{ errorCode }}
              </span>
            }
          </div>

          <p
            class="m-0 mt-2 text-sm leading-relaxed text-[var(--on-surface-variant)] [text-wrap:pretty]"
          >
            {{ message() }}
          </p>

          @if (hasActions()) {
            <div class="mt-5 flex flex-wrap items-center justify-center gap-2.5">
              @if (showRetry()) {
                <button
                  type="button"
                  (click)="retry.emit()"
                  data-testid="ff-error-retry-btn"
                  class="inline-flex min-h-10 cursor-pointer items-center justify-center gap-2 rounded-full bg-[var(--primary)] px-5 py-2 text-xs font-medium text-[var(--on-primary)] transition-opacity duration-150 hover:opacity-90 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--ring)]"
                >
                  <lucide-icon name="refresh-cw" [size]="14" [strokeWidth]="1.75" aria-hidden="true" />
                  <span>{{ retryLabel() }}</span>
                </button>
              }

              @if (secondaryActionLabel()) {
                @if (secondaryRouterLink(); as link) {
                  <a
                    [routerLink]="link"
                    (click)="secondaryAction.emit()"
                    data-testid="ff-error-secondary-link"
                    class="inline-flex min-h-10 items-center justify-center gap-1.5 rounded-full border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-5 py-2 text-xs font-medium text-[var(--on-surface)] no-underline transition-[border-color,color] duration-150 hover:border-[var(--primary)] hover:text-[var(--primary)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--ring)]"
                  >
                    {{ secondaryActionLabel() }}
                  </a>
                } @else {
                  <button
                    type="button"
                    (click)="secondaryAction.emit()"
                    data-testid="ff-error-secondary-btn"
                    class="inline-flex min-h-10 cursor-pointer items-center justify-center gap-1.5 rounded-full border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-5 py-2 text-xs font-medium text-[var(--on-surface)] transition-[border-color,color] duration-150 hover:border-[var(--primary)] hover:text-[var(--primary)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--ring)]"
                  >
                    {{ secondaryActionLabel() }}
                  </button>
                }
              }
            </div>
          }

          @if (correlationId(); as cid) {
            <div class="mt-5 flex flex-wrap items-center justify-center gap-2 text-[11px] text-[var(--on-surface-variant)]">
              <button
                type="button"
                (click)="copyCorrelationId(cid)"
                [attr.aria-label]="'Sao chép mã hỗ trợ ' + cid"
                data-testid="ff-error-copy-correlation-btn"
                class="inline-flex min-h-7 max-w-full cursor-pointer items-center gap-1.5 rounded px-1.5 py-0.5 text-[11px] text-[var(--on-surface-variant)] transition-colors duration-150 hover:text-[var(--on-surface)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--ring)]"
              >
                <span class="shrink-0">Mã hỗ trợ:</span>
                <code class="truncate font-[var(--font-mono)] text-[11px] text-[var(--on-surface)]">
                  {{ cid }}
                </code>
                <span aria-hidden="true" class="text-[var(--outline)]/70">·</span>
                <span class="shrink-0 underline decoration-[var(--outline-variant)] underline-offset-2">
                  Sao chép
                </span>
                <lucide-icon
                  [name]="copied() ? 'check' : 'copy'"
                  [size]="12"
                  [strokeWidth]="1.75"
                  class="shrink-0"
                  [style.color]="copied() ? 'var(--primary)' : 'currentColor'"
                  aria-hidden="true"
                />
              </button>

              <span
                aria-live="polite"
                class="text-[11px] font-medium text-[var(--primary)]"
              >
                @if (copied()) {
                  Đã sao chép
                }
              </span>
            </div>
          }
        </div>
      }
    </section>
  `,
})
export class ErrorStateComponent {
  private readonly destroyRef = inject(DestroyRef);

  readonly title = input<string>('Không thể tải dữ liệu');
  readonly message = input.required<string>();
  readonly code = input<string | null>(null);
  readonly showTechnicalCode = input<boolean>(false);
  readonly tone = input<ErrorStateTone>('error');
  readonly correlationId = input<string | null>(null);
  readonly retryLabel = input<string>('Thử lại');
  readonly showRetry = input<boolean>(true);
  readonly secondaryActionLabel = input<string>('');
  readonly secondaryRouterLink = input<string | null>(null);
  readonly dismissible = input<boolean>(false);
  readonly compact = input<boolean>(false);

  readonly retry = output<void>();
  readonly secondaryAction = output<void>();
  readonly dismiss = output<void>();

  readonly copied = signal<boolean>(false);
  private copyTimerId: ReturnType<typeof setTimeout> | null = null;

  readonly ariaRole = computed<'alert' | 'status'>(() =>
    this.tone() === 'error' ? 'alert' : 'status',
  );

  readonly ariaLive = computed<'assertive' | 'polite'>(() =>
    this.tone() === 'error' ? 'assertive' : 'polite',
  );

  readonly iconName = computed<string>(() =>
    this.tone() === 'info' ? 'info' : 'alert-triangle',
  );

  readonly accentTokens = computed<{ bg: string; border: string; fg: string }>(() => {
    switch (this.tone()) {
      case 'warn':
        return {
          bg: 'var(--warning-soft)',
          border: 'color-mix(in srgb, var(--warning) 35%, transparent)',
          fg: 'var(--warning)',
        };
      case 'info':
        return {
          bg: 'var(--primary-soft)',
          border: 'color-mix(in srgb, var(--primary) 30%, transparent)',
          fg: 'var(--primary)',
        };
      case 'error':
      default:
        return {
          bg: 'var(--error-soft)',
          border: 'color-mix(in srgb, var(--error) 30%, transparent)',
          fg: 'var(--error)',
        };
    }
  });

  readonly hasActions = computed<boolean>(
    () => this.showRetry() || Boolean(this.secondaryActionLabel()),
  );

  constructor() {
    this.destroyRef.onDestroy(() => {
      this.clearCopyTimer();
    });
  }

  copyCorrelationId(cid: string): void {
    const trimmed = cid.trim();
    if (!trimmed) {
      return;
    }

    if (typeof navigator !== 'undefined' && navigator.clipboard?.writeText) {
      void navigator.clipboard.writeText(trimmed).catch(() => undefined);
    }

    this.copied.set(true);
    this.clearCopyTimer();
    this.copyTimerId = setTimeout(() => {
      this.copied.set(false);
      this.copyTimerId = null;
    }, 2000);
  }

  private clearCopyTimer(): void {
    if (this.copyTimerId !== null) {
      clearTimeout(this.copyTimerId);
      this.copyTimerId = null;
    }
  }
}
