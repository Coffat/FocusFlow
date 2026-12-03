import {
  ChangeDetectionStrategy,
  Component,
  computed,
  input,
  output,
} from '@angular/core';
import { RouterLink } from '@angular/router';
import {
  ArrowRight,
  Award,
  BarChart3,
  Bell,
  BookOpen,
  Calendar,
  CheckCircle2,
  Compass,
  FileText,
  FolderOpen,
  Inbox,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  Sparkles,
} from 'lucide-angular';

const REGISTERED_EMPTY_ICONS = new Set<string>([
  'inbox',
  'calendar',
  'check-circle-2',
  'bell',
  'compass',
  'bar-chart-3',
  'book-open',
  'sparkles',
  'folder-open',
  'award',
  'file-text',
]);

@Component({
  selector: 'ff-empty-state',
  standalone: true,
  imports: [RouterLink, LucideAngularModule],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        Inbox,
        Calendar,
        CheckCircle2,
        Bell,
        Compass,
        BarChart3,
        BookOpen,
        Sparkles,
        FolderOpen,
        Award,
        FileText,
        ArrowRight,
      }),
    },
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section
      class="flex min-w-0 max-w-full flex-col items-center justify-center rounded-2xl border border-[var(--outline-variant)]/60 bg-[var(--surface-container-lowest)]/70 text-center transition-colors duration-150"
      [class]="compact() ? 'px-5 py-6' : 'px-6 py-10 sm:px-8 sm:py-12'"
    >
      <div
        class="flex items-center justify-center rounded-full bg-[var(--primary-soft)] text-[var(--primary)]"
        [class]="compact() ? 'h-10 w-10' : 'h-12 w-12'"
        aria-hidden="true"
      >
        <lucide-icon [name]="resolvedIcon()" [size]="compact() ? 18 : 22" [strokeWidth]="1.75" />
      </div>

      <h3
        class="m-0 font-[var(--font-serif)] font-medium leading-snug text-[var(--on-surface)] [text-wrap:balance]"
        [class]="compact() ? 'mt-3 text-base' : 'mt-4 text-lg sm:text-xl'"
      >
        {{ title() }}
      </h3>

      @if (description()) {
        <p
          class="m-0 max-w-md leading-relaxed text-[var(--on-surface-variant)] [text-wrap:pretty]"
          [class]="compact() ? 'mt-1.5 text-xs' : 'mt-2 text-sm'"
        >
          {{ description() }}
        </p>
      }

      <div
        class="flex flex-wrap items-center justify-center gap-2.5 empty:hidden"
        [class]="compact() ? 'mt-4' : 'mt-5'"
      >
        @if (actionLabel()) {
          @if (actionRouterLink(); as link) {
            <a
              [routerLink]="link"
              (click)="actionClick.emit()"
              data-testid="ff-empty-action-link"
              class="inline-flex min-h-10 items-center justify-center gap-1.5 rounded-full border border-[var(--outline-variant)]/80 bg-[var(--surface-container-low)] px-5 py-2 text-xs font-medium text-[var(--on-surface)] no-underline transition-[border-color,color,background-color] duration-150 hover:border-[var(--primary)] hover:bg-[var(--primary-soft)] hover:text-[var(--primary)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--ring)]"
            >
              <span>{{ actionLabel() }}</span>
              <lucide-icon name="arrow-right" [size]="14" [strokeWidth]="1.75" aria-hidden="true" />
            </a>
          } @else {
            <button
              type="button"
              (click)="actionClick.emit()"
              data-testid="ff-empty-action-btn"
              class="inline-flex min-h-10 cursor-pointer items-center justify-center gap-1.5 rounded-full border border-[var(--outline-variant)]/80 bg-[var(--surface-container-low)] px-5 py-2 text-xs font-medium text-[var(--on-surface)] transition-[border-color,color,background-color] duration-150 hover:border-[var(--primary)] hover:bg-[var(--primary-soft)] hover:text-[var(--primary)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--ring)]"
            >
              <span>{{ actionLabel() }}</span>
              <lucide-icon name="arrow-right" [size]="14" [strokeWidth]="1.75" aria-hidden="true" />
            </button>
          }
        }

        <ng-content />
      </div>
    </section>
  `,
})
export class EmptyStateComponent {
  readonly icon = input<string>('inbox');
  readonly title = input.required<string>();
  readonly description = input<string>('');
  readonly actionLabel = input<string>('');
  readonly actionRouterLink = input<string | null>(null);
  readonly compact = input<boolean>(false);

  readonly actionClick = output<void>();

  readonly resolvedIcon = computed<string>(() => {
    const candidate = this.icon().trim();
    return REGISTERED_EMPTY_ICONS.has(candidate) ? candidate : 'inbox';
  });
}
