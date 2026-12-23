import { ChangeDetectionStrategy, Component, output } from '@angular/core';
import { RouterLink } from '@angular/router';
import {
  ChevronRight,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
} from 'lucide-angular';
import {
  BlueprintEmptyStateComponent,
  StarterTemplate,
} from '../../../shared/components/blueprint-empty-state/blueprint-empty-state.component';

@Component({
  selector: 'app-dashboard-empty-state',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [BlueprintEmptyStateComponent, RouterLink, LucideAngularModule],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({ ChevronRight }),
    },
  ],
  template: `
    <div class="flex flex-col gap-5">
      <ol
        aria-label="Hướng dẫn bắt đầu"
        data-testid="dashboard-onboarding-steps"
        class="m-0 grid list-none grid-cols-1 divide-y divide-[var(--hairline)] overflow-hidden rounded-2xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-0 md:grid-cols-3 md:divide-x md:divide-y-0"
      >
        <li class="min-w-0">
          <a
            routerLink="/availability"
            data-testid="onboarding-step-availability"
            class="group flex h-full items-start gap-3 px-4 py-3.5 text-left no-underline transition-colors hover:bg-[var(--surface-container-low)]/70 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-[var(--ring)] sm:px-5 sm:py-4"
          >
            <span
              class="mt-0.5 flex size-6 shrink-0 items-center justify-center rounded-full bg-[var(--primary)] text-xs font-semibold text-[var(--on-primary)] tabular-nums"
              aria-hidden="true"
            >
              1
            </span>
            <div class="min-w-0 flex-1">
              <div class="flex items-center justify-between gap-2">
                <span class="text-sm font-semibold text-[var(--on-surface)] transition-colors group-hover:text-[var(--primary)]">
                  Đặt thời gian rảnh
                </span>
                <lucide-icon
                  name="chevron-right"
                  [size]="15"
                  class="shrink-0 text-[var(--on-surface-variant)] transition-transform group-hover:translate-x-0.5 group-hover:text-[var(--primary)]"
                  aria-hidden="true"
                />
              </div>
              <p class="mt-0.5 mb-0 text-xs leading-relaxed text-[var(--on-surface-variant)]">
                Chọn khung giờ học phù hợp trong tuần
              </p>
            </div>
          </a>
        </li>

        <li class="min-w-0">
          <button
            type="button"
            data-testid="onboarding-step-create-roadmap"
            (click)="onCreateCustom()"
            class="group flex h-full w-full cursor-pointer items-start gap-3 bg-transparent px-4 py-3.5 text-left transition-colors hover:bg-[var(--surface-container-low)]/70 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-[var(--ring)] sm:px-5 sm:py-4"
          >
            <span
              class="mt-0.5 flex size-6 shrink-0 items-center justify-center rounded-full bg-[var(--primary-soft)] text-xs font-semibold text-[var(--primary)] tabular-nums"
              aria-hidden="true"
            >
              2
            </span>
            <div class="min-w-0 flex-1">
              <div class="flex items-center justify-between gap-2">
                <span class="text-sm font-semibold text-[var(--on-surface)] transition-colors group-hover:text-[var(--primary)]">
                  Tạo lộ trình học
                </span>
                <lucide-icon
                  name="chevron-right"
                  [size]="15"
                  class="shrink-0 text-[var(--on-surface-variant)] transition-transform group-hover:translate-x-0.5 group-hover:text-[var(--primary)]"
                  aria-hidden="true"
                />
              </div>
              <p class="mt-0.5 mb-0 text-xs leading-relaxed text-[var(--on-surface-variant)]">
                Nhập mục tiêu hoặc tải tài liệu lên
              </p>
            </div>
          </button>
        </li>

        <li class="min-w-0">
          <div class="flex h-full items-start gap-3 px-4 py-3.5 sm:px-5 sm:py-4">
            <span
              class="mt-0.5 flex size-6 shrink-0 items-center justify-center rounded-full border border-[var(--outline-variant)] bg-[var(--surface-container-low)] text-xs font-semibold text-[var(--on-surface-variant)] tabular-nums"
              aria-hidden="true"
            >
              3
            </span>
            <div class="min-w-0 flex-1">
              <span class="block text-sm font-semibold text-[var(--on-surface)]">
                Xem bản nháp rồi áp dụng lịch
              </span>
              <p class="mt-0.5 mb-0 text-xs leading-relaxed text-[var(--on-surface-variant)]">
                Duyệt lịch gợi ý trước khi lưu chính thức
              </p>
            </div>
          </div>
        </li>
      </ol>

      <app-blueprint-empty-state
        title="Chưa có lộ trình học"
        description="Mô tả mục tiêu hoặc tải tài liệu lên để chia thành các chặng học và xếp lịch khớp với quỹ thời gian rảnh của bạn."
        ctaLabel="Tạo lộ trình đầu tiên"
        ctaRoute="/roadmaps"
        [showPreview]="true"
        [showTemplates]="false"
        templatesLinkRoute="/roadmaps"
        templatesLinkLabel="Xem kho lộ trình mẫu"
        (selectTemplate)="onSelectTemplate($event)"
        (createCustomRoadmap)="onCreateCustom()"
      />
    </div>
  `,
})
export class DashboardEmptyStateComponent {
  readonly selectTemplate = output<StarterTemplate>();
  readonly createCustomRoadmap = output<void>();

  onSelectTemplate(tpl: StarterTemplate): void {
    this.selectTemplate.emit(tpl);
  }

  onCreateCustom(): void {
    this.createCustomRoadmap.emit();
  }
}
