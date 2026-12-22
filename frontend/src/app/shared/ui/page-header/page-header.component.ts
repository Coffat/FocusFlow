import { ChangeDetectionStrategy, Component, input } from '@angular/core';

@Component({
  selector: 'ff-page-header',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <header class="ff-page-header flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
      <div class="min-w-0 flex-1">
        <div class="ff-page-header-top empty:hidden mb-2">
          <ng-content select="[ffPageHeaderTop]" />
        </div>
        <h1
          [attr.id]="headingId()"
          class="m-0 text-[26px] sm:text-[28px] font-semibold leading-[1.2] tracking-[-0.02em] text-[var(--on-surface)] font-sans"
        >
          {{ title() }}
        </h1>
        @if (subtitle()) {
          <p class="mt-1 mb-0 max-w-2xl text-sm leading-relaxed text-[var(--on-surface-variant)]">
            {{ subtitle() }}
          </p>
        }
        <div class="ff-page-header-meta empty:hidden mt-1 text-sm leading-relaxed text-[var(--on-surface-variant)]">
          <ng-content select="[ffPageHeaderMeta]" />
        </div>
      </div>
      <div class="ff-page-header-actions empty:hidden flex flex-wrap items-center gap-2.5 shrink-0">
        <ng-content select="[ffPageHeaderActions]" />
      </div>
    </header>
  `,
})
export class PageHeaderComponent {
  readonly title = input.required<string>();
  readonly subtitle = input<string | null>(null);
  readonly headingId = input<string | null>(null);
}
