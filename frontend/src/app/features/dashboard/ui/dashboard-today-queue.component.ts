import { Component, ChangeDetectionStrategy, input, computed } from '@angular/core';
import { RouterLink } from '@angular/router';
import {
  Focus,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  Play,
  Timer,
} from 'lucide-angular';
import { DashboardTodayQueueItem } from '../models/dashboard.model';

@Component({
  selector: 'app-dashboard-today-queue',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, LucideAngularModule],
  styles: [':host { display: block; width: 100%; }'],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({ Focus, Play, Timer })
    }
  ],
  template: `
    @if (preview()) {
      <section
        aria-label="Nhiệm vụ hôm nay"
        data-testid="dashboard-today-preview"
        class="rounded-2xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-6"
      >
        <div class="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-2">
          <h2 class="m-0 font-sans text-xl font-semibold text-[var(--on-surface)]">Hôm nay học gì?</h2>
          <div class="flex flex-wrap gap-x-4 gap-y-2">
            <a routerLink="/tasks" class="rounded text-sm font-medium text-[var(--primary)] hover:underline focus-visible:ring-2 focus-visible:ring-[var(--ring)]">
              Xem nhiệm vụ
            </a>
            <a routerLink="/schedule" class="rounded text-sm font-medium text-[var(--primary)] hover:underline focus-visible:ring-2 focus-visible:ring-[var(--ring)]">
              Xem thời khóa biểu
            </a>
          </div>
        </div>

        @if (previewTasks()[0]; as next) {
          <div class="mt-4 flex flex-wrap items-center justify-between gap-4 rounded-xl bg-[var(--primary-soft)] p-4">
            <div class="min-w-0 flex-1">
              <p class="m-0 text-xs font-medium text-[var(--primary)]">
                {{ next.status === 'in_progress' ? 'Đang học' : 'Nhiệm vụ tiếp theo' }}
              </p>
              <h3 class="m-0 mt-1 break-words text-base font-semibold text-[var(--on-surface)]">{{ next.title }}</h3>
              <p class="m-0 mt-1 text-sm text-[var(--on-surface-variant)]">
                {{ next.scheduledTime }} · {{ next.durationMinutes }} phút
              </p>
            </div>
            <a
              routerLink="/workspace"
              [queryParams]="{ taskId: next.id }"
              class="rounded-lg bg-[var(--primary)] px-4 py-2 text-sm font-semibold text-[var(--on-primary)] hover:bg-[var(--primary-container)] focus-visible:ring-2 focus-visible:ring-[var(--ring)] focus-visible:ring-offset-2"
            >
              Vào học
            </a>
          </div>

          @if (previewTasks().length > 1) {
            <ul class="m-0 mt-2 list-none divide-y divide-[var(--hairline-subtle)] p-0">
              @for (task of previewTasks().slice(1); track task.id) {
                <li class="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 py-3">
                  <span class="min-w-0 break-words text-sm text-[var(--on-surface)]">{{ task.title }}</span>
                  <span class="ff-tabular text-xs text-[var(--on-surface-variant)]">{{ task.scheduledTime }}</span>
                </li>
              }
            </ul>
          }
        } @else {
          <p class="m-0 mt-4 text-sm text-[var(--on-surface-variant)]">
            {{ tasks().length ? 'Đã hoàn thành các nhiệm vụ hôm nay' : 'Hôm nay chưa có nhiệm vụ đã lên lịch' }}
          </p>
        }
      </section>
    } @else {
    <div class="bg-white border border-neutral-200/80 rounded-2xl p-6 shadow-xs flex flex-col justify-between">
      <div>
        <!-- Section Header -->
        <div class="flex items-center justify-between mb-5">
          <div class="flex items-center gap-2">
            <lucide-icon name="focus" [size]="20" class="text-[var(--primary)]" aria-hidden="true"></lucide-icon>
            <h3 class="font-bold text-base text-neutral-900 font-sans">
              Hàng đợi Trọng tâm Hôm nay
            </h3>
          </div>
          <span class="text-xs font-semibold px-2.5 py-0.5 rounded-full bg-neutral-100 text-neutral-600 border border-neutral-200/60">
            {{ tasks().length }} phiên
          </span>
        </div>

        <!-- Active Focus Task Card -->
        @if (activeTask(); as active) {
          <div class="p-4 rounded-xl border-2 border-[var(--primary)] bg-[var(--primary-soft)] mb-4 shadow-xs">
            <div class="flex items-center justify-between gap-2 mb-2">
              <span class="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-[var(--primary)] text-[var(--on-primary)]">
                <span class="w-1.5 h-1.5 rounded-full bg-[var(--on-primary-container)] animate-ping"></span>
                Phiên học Hiện tại
              </span>
              <span class="text-xs font-sans font-bold text-[var(--primary)]">
                {{ active.scheduledTime }}
              </span>
            </div>

            <div class="mb-3">
              <div class="text-[11px] font-sans font-bold text-[var(--primary)] mb-0.5">
                {{ active.taskId }} &bull; {{ active.roadmapTitle }}
              </div>
              <h4 class="text-base font-bold text-neutral-900 leading-snug">
                {{ active.title }}
              </h4>
              <p class="text-xs text-neutral-500 mt-1">
                {{ active.milestoneTitle }} &bull; {{ active.pomodoroCount }} Pomodoro (~{{ active.durationMinutes }} phút)
              </p>
            </div>

            <a
              routerLink="/workspace"
              [queryParams]="{ taskId: active.id }"
              class="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-full bg-[var(--primary)] text-[var(--on-primary)] text-xs font-bold hover:bg-[var(--primary-container)] transition-all shadow-xs group cursor-pointer no-underline"
            >
              <lucide-icon name="play" [size]="16" aria-hidden="true"></lucide-icon>
              <span>Vào học ngay (Start)</span>
              <span class="group-hover:translate-x-0.5 transition-transform">&rarr;</span>
            </a>
          </div>
        }

        <!-- Upcoming Tasks in Queue -->
        <div class="space-y-2.5">
          <div class="text-[11px] font-bold uppercase tracking-wider text-neutral-400 font-sans">
            Kế hoạch các ca tiếp theo:
          </div>

          @for (task of upcomingTasks(); track task.id) {
            <div class="p-3 rounded-xl border border-neutral-200/80 bg-neutral-50/50 flex items-center justify-between gap-3 hover:border-[var(--primary)]/40 hover:bg-white transition-all">
              <div class="min-w-0">
                <div class="flex items-center gap-1.5 text-xs text-neutral-500 mb-0.5">
                  <span class="font-sans font-bold text-neutral-800">{{ task.scheduledTime }}</span>
                  <span>&bull;</span>
                  <span class="font-sans text-[11px] font-semibold text-neutral-600">{{ task.taskId }}</span>
                </div>
                <div class="font-semibold text-xs text-neutral-900 truncate">
                  {{ task.title }}
                </div>
              </div>

              <div class="flex items-center gap-2 shrink-0">
                <span class="inline-flex items-center gap-1 text-[11px] font-medium text-neutral-600 bg-neutral-100 px-2 py-0.5 rounded-full border border-neutral-200/60">
                  <lucide-icon name="timer" [size]="14" class="shrink-0 text-[var(--primary)]" aria-hidden="true"></lucide-icon>
                  <span>{{ task.pomodoroCount }} phiên</span>
                </span>
                <a
                  routerLink="/workspace"
                  [queryParams]="{ taskId: task.id }"
                  class="text-xs font-semibold text-[var(--primary)] hover:text-[var(--primary-container)] hover:underline no-underline"
                >
                  Bắt đầu &rarr;
                </a>
              </div>
            </div>
          } @empty {
            <div class="p-4 text-center text-xs text-neutral-500 bg-neutral-50/60 rounded-xl border border-dashed border-neutral-200">
              Không còn ca học nào trong hàng đợi hôm nay.
            </div>
          }
        </div>
      </div>
    </div>
    }
  `
})
export class DashboardTodayQueueComponent {
  readonly tasks = input<DashboardTodayQueueItem[]>([]);
  readonly preview = input(false);

  readonly previewTasks = computed(() => {
    const remaining = this.tasks().filter(task => task.status !== 'completed');
    const next = remaining.find(task => task.status === 'in_progress')
      ?? remaining.find(task => task.status === 'active')
      ?? remaining[0];

    return next ? [next, ...remaining.filter(task => task.id !== next.id).slice(0, 2)] : [];
  });

  readonly activeTask = computed(() => {
    return this.tasks().find(t => t.status === 'active') || this.tasks()[0];
  });

  readonly upcomingTasks = computed(() => {
    const active = this.activeTask();
    return this.tasks().filter(t => t.id !== active?.id);
  });
}
