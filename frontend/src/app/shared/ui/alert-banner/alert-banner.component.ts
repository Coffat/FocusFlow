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
import {
  AlertTriangle,
  Check,
  CheckCircle2,
  CircleX,
  Copy,
  Info,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  X,
} from 'lucide-angular';

export type AlertBannerSeverity = 'info' | 'warn' | 'error' | 'success';

@Component({
  selector: 'ff-alert-banner',
  standalone: true,
  imports: [LucideAngularModule],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        Info,
        AlertTriangle,
        CircleX,
        CheckCircle2,
        Copy,
        Check,
        X,
      }),
    },
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div
      [attr.role]="ariaRole()"
      [attr.aria-live]="ariaLive()"
      class="flex items-start justify-between gap-3 rounded-2xl border transition-colors duration-150"
      [class]="containerClasses()"
      [style.background-color]="accentTokens().bg"
      [style.border-color]="accentTokens().border"
    >
      <div class="flex min-w-0 flex-1 items-start gap-3">
        <span
          class="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full"
          [style.color]="accentTokens().fg"
          aria-hidden="true"
        >
          <lucide-icon [name]="iconName()" [size]="compact() ? 16 : 18" [strokeWidth]="1.75" />
        </span>

        <div class="min-w-0 flex-1">
          @if (title()) {
            <p
              class="m-0 font-medium leading-snug text-[var(--on-surface)] [text-wrap:balance]"
              [class]="compact() ? 'text-xs' : 'text-sm'"
            >
              {{ title() }}
            </p>
          }

          <p
            class="m-0 leading-relaxed text-[var(--on-surface-variant)] [text-wrap:pretty]"
            [class]="messageClasses()"
          >
            {{ message() }}
          </p>

          @if (correlationId() || actionLabel()) {
            <div class="mt-2.5 flex flex-wrap items-center gap-2.5">
              @if (actionLabel()) {
                <button
                  type="button"
                  (click)="actionClick.emit()"
                  class="inline-flex min-h-8 cursor-pointer items-center justify-center gap-1.5 rounded-full border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-3.5 py-1 text-xs font-medium text-[var(--on-surface)] transition-[border-color,color] duration-150 hover:border-[var(--primary)] hover:text-[var(--primary)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--ring)]"
                >
                  {{ actionLabel() }}
                </button>
              }

              @if (correlationId(); as cid) {
                <button
                  type="button"
                  (click)="copyCorrelationId(cid)"
                  [attr.aria-label]="'Sao chép mã hỗ trợ ' + cid"
                  data-testid="ff-alert-copy-correlation-btn"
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
              }
            </div>
          }
        </div>
      </div>

      @if (dismissible()) {
        <button
          type="button"
          (click)="dismiss.emit()"
          aria-label="Đóng thông báo"
          data-testid="ff-alert-dismiss-btn"
          class="-mr-1 -mt-1 inline-flex h-9 w-9 shrink-0 cursor-pointer items-center justify-center rounded-full text-[var(--on-surface-variant)] transition-[color,background-color] duration-150 hover:bg-[var(--surface-container-lowest)] hover:text-[var(--on-surface)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--ring)]"
        >
          <lucide-icon name="x" [size]="15" [strokeWidth]="1.75" aria-hidden="true" />
        </button>
      }
    </div>
  `,
})
export class AlertBannerComponent {
  private readonly destroyRef = inject(DestroyRef);

  readonly severity = input<AlertBannerSeverity>('info');
  readonly title = input<string>('');
  readonly message = input.required<string>();
  readonly correlationId = input<string | null>(null);
  readonly dismissible = input<boolean>(false);
  readonly actionLabel = input<string>('');
  readonly compact = input<boolean>(false);

  readonly actionClick = output<void>();
  readonly dismiss = output<void>();

  readonly copied = signal<boolean>(false);
  private copyTimerId: ReturnType<typeof setTimeout> | null = null;

  readonly ariaRole = computed<'alert' | 'status'>(() => {
    const level = this.severity();
    return level === 'error' || level === 'warn' ? 'alert' : 'status';
  });

  readonly ariaLive = computed<'assertive' | 'polite'>(() =>
    this.ariaRole() === 'alert' ? 'assertive' : 'polite',
  );

  readonly iconName = computed<string>(() => {
    switch (this.severity()) {
      case 'warn':
        return 'alert-triangle';
      case 'error':
        return 'circle-x';
      case 'success':
        return 'check-circle-2';
      case 'info':
      default:
        return 'info';
    }
  });

  readonly accentTokens = computed<{ bg: string; border: string; fg: string }>(() => {
    switch (this.severity()) {
      case 'warn':
        return {
          bg: 'var(--warning-soft)',
          border: 'color-mix(in srgb, var(--warning) 30%, transparent)',
          fg: 'var(--warning)',
        };
      case 'error':
        return {
          bg: 'var(--error-soft)',
          border: 'color-mix(in srgb, var(--error) 30%, transparent)',
          fg: 'var(--error)',
        };
      case 'success':
        return {
          bg: 'var(--primary-soft)',
          border: 'color-mix(in srgb, var(--primary) 30%, transparent)',
          fg: 'var(--primary)',
        };
      case 'info':
      default:
        return {
          bg: 'var(--surface-container-low)',
          border: 'color-mix(in srgb, var(--outline-variant) 75%, transparent)',
          fg: 'var(--primary)',
        };
    }
  });

  readonly containerClasses = computed<string>(() =>
    this.compact() ? 'px-3.5 py-2.5 text-xs' : 'px-4 py-3.5 text-sm',
  );

  readonly messageClasses = computed<string>(() => {
    const size = this.compact() ? 'text-xs' : 'text-[13px]';
    const margin = this.title() ? 'mt-0.5' : '';
    return `${size} ${margin}`.trim();
  });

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
