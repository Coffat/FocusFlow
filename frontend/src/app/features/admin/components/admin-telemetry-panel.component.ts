import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  OnInit,
  computed,
  inject,
  signal,
} from '@angular/core';
import { DatePipe } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
import { FormsModule } from '@angular/forms';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  Activity,
  AlertTriangle,
  BarChart3,
  CheckCircle2,
  Edit3,
  Filter,
  GraduationCap,
  Info,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  RefreshCw,
  X,
} from 'lucide-angular';
import { InputTextModule } from 'primeng/inputtext';
import { SelectModule } from 'primeng/select';
import { TagModule } from 'primeng/tag';
import {
  AdminAIQualityTelemetryResponse,
  AdminTelemetryQueryParams,
  AdminTelemetryService,
} from '../services/admin-telemetry.service';

export type TelemetryWindowOption = '7' | '30' | '90' | 'ALL';

interface WindowSelectOption {
  label: string;
  value: TelemetryWindowOption;
}

interface TelemetryMetricView {
  key: string;
  testId: string;
  label: string;
  valueText: string;
  detailText: string;
  insufficient: boolean;
}

interface TelemetrySignalGroupView {
  id: string;
  testId: string;
  eyebrow: string;
  title: string;
  icon: string;
  metrics: TelemetryMetricView[];
}

const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const INSUFFICIENT_DATA_LABEL = 'Chưa đủ dữ liệu';

@Component({
  selector: 'app-admin-telemetry-panel',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        Activity,
        AlertTriangle,
        BarChart3,
        CheckCircle2,
        Edit3,
        Filter,
        GraduationCap,
        Info,
        RefreshCw,
        X,
      }),
    },
  ],
  imports: [DatePipe, FormsModule, LucideAngularModule, InputTextModule, SelectModule, TagModule],
  template: `
    <section
      data-testid="admin-telemetry-panel"
      aria-labelledby="admin-telemetry-heading"
      class="rounded-2xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-4 sm:p-6 space-y-6"
    >
      <!-- Header -->
      <div
        class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-[var(--outline-variant)] pb-4"
      >
        <div class="min-w-0">
          <span class="ff-eyebrow text-[var(--primary)]">UC-28 • Giám Sát Chất Lượng AI</span>
          <h2
            id="admin-telemetry-heading"
            class="text-xl font-serif font-bold text-[var(--on-surface)] mt-0.5"
          >
            Bảng Điều Khiển AI Quality Telemetry
          </h2>
          <p class="text-xs text-[var(--on-surface-variant)] mt-1 leading-relaxed">
            Tổng hợp 4 nhóm tín hiệu hành vi thực tế của người học từ Planning, Execution và
            Evaluation. Mọi chỉ số thiếu mẫu hiển thị trung thực là &ldquo;Chưa đủ dữ liệu&rdquo;.
          </p>
        </div>

        <button
          type="button"
          data-testid="admin-telemetry-refresh-btn"
          aria-label="Làm mới dữ liệu giám sát chất lượng AI"
          [disabled]="loading()"
          (click)="loadTelemetry()"
          class="inline-flex items-center gap-1.5 px-4 py-2 rounded-full text-xs font-semibold border border-[var(--outline-variant)] bg-[var(--surface-container-low)] text-[var(--on-surface)] hover:border-[var(--primary)] transition-colors cursor-pointer self-start sm:self-auto disabled:opacity-50 shrink-0"
        >
          <lucide-icon name="refresh-cw" [size]="14" aria-hidden="true"></lucide-icon>
          <span>Làm mới</span>
        </button>
      </div>

      <!-- Filters Bar -->
      <div class="grid grid-cols-1 md:grid-cols-12 gap-3 items-start">
        <div class="space-y-1 md:col-span-4">
          <label
            for="admin-telemetry-window-filter"
            class="block text-xs font-semibold text-[var(--on-surface)]"
          >
            Cửa sổ thời gian
          </label>
          <p-select
            inputId="admin-telemetry-window-filter"
            data-testid="admin-telemetry-window-filter"
            [options]="windowOptions"
            optionLabel="label"
            optionValue="value"
            [ngModel]="windowOption()"
            (ngModelChange)="onWindowOptionChange($event)"
            styleClass="w-full"
          />
        </div>

        <div class="space-y-1 md:col-span-8">
          <label
            for="admin-telemetry-user-id-input"
            class="block text-xs font-semibold text-[var(--on-surface)]"
          >
            Lọc theo User ID (UUID — tùy chọn)
          </label>
          <div class="flex flex-col sm:flex-row gap-2">
            <input
              id="admin-telemetry-user-id-input"
              data-testid="admin-telemetry-user-id-input"
              pInputText
              type="text"
              class="w-full min-w-0 font-mono text-xs"
              placeholder="Ví dụ: 550e8400-e29b-41d4-a716-446655440000"
              [attr.aria-invalid]="userIdValidationError() ? 'true' : null"
              [ngModel]="userIdInput()"
              (ngModelChange)="onUserIdInputChange($event)"
              (keyup.enter)="applyUserFilter()"
            />
            <div class="flex gap-2 shrink-0">
              <button
                type="button"
                data-testid="admin-telemetry-apply-filter-btn"
                aria-label="Áp dụng bộ lọc theo User ID"
                [disabled]="loading()"
                (click)="applyUserFilter()"
                class="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-xs font-semibold bg-[var(--primary)] text-[var(--on-primary)] hover:bg-[var(--primary-container)] transition-colors cursor-pointer disabled:opacity-50"
              >
                <lucide-icon name="filter" [size]="14" aria-hidden="true"></lucide-icon>
                <span>Lọc</span>
              </button>
              @if (appliedUserId() || userIdInput().trim().length > 0) {
                <button
                  type="button"
                  data-testid="admin-telemetry-clear-filter-btn"
                  aria-label="Xóa bộ lọc User ID"
                  [disabled]="loading()"
                  (click)="clearUserFilter()"
                  class="inline-flex items-center gap-1 px-3 py-2 rounded-lg text-xs font-semibold border border-[var(--outline-variant)] bg-[var(--surface-container-low)] text-[var(--on-surface)] hover:border-[var(--primary)] transition-colors cursor-pointer disabled:opacity-50"
                >
                  <lucide-icon name="x" [size]="14" aria-hidden="true"></lucide-icon>
                  <span>Xóa</span>
                </button>
              }
            </div>
          </div>
          @if (userIdValidationError(); as validationErr) {
            <p
              role="alert"
              data-testid="admin-telemetry-userid-validation-error"
              class="text-xs text-[var(--error)] pt-0.5"
            >
              {{ validationErr }}
            </p>
          }
        </div>
      </div>

      <!-- Loading State -->
      @if (loading()) {
        <div
          role="status"
          aria-live="polite"
          data-testid="admin-telemetry-loading"
          class="p-5 rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-low)] flex items-center gap-3 text-xs sm:text-sm text-[var(--on-surface-variant)]"
        >
          <lucide-icon
            name="activity"
            [size]="18"
            class="text-[var(--primary)] shrink-0 animate-pulse"
            aria-hidden="true"
          ></lucide-icon>
          <span>Đang tổng hợp tín hiệu chất lượng AI từ máy chủ...</span>
        </div>
      } @else if (errorMessage(); as errMsg) {
        <!-- Error State -->
        <div
          role="alert"
          data-testid="admin-telemetry-error"
          class="p-4 rounded-xl border border-[var(--error)] bg-[var(--error-soft)] flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs sm:text-sm"
        >
          <div class="flex items-start gap-2 min-w-0">
            <lucide-icon
              name="alert-triangle"
              [size]="16"
              class="text-[var(--error)] shrink-0 mt-0.5"
              aria-hidden="true"
            ></lucide-icon>
            <span class="text-[var(--on-surface)] break-words">{{ errMsg }}</span>
          </div>
          <button
            type="button"
            data-testid="admin-telemetry-retry-btn"
            (click)="loadTelemetry()"
            class="px-4 py-1.5 rounded-full text-xs font-semibold bg-[var(--primary)] text-[var(--on-primary)] hover:bg-[var(--primary-container)] transition-colors cursor-pointer self-start sm:self-auto shrink-0"
          >
            Thử lại
          </button>
        </div>
      } @else if (report(); as r) {
        <!-- Scope & Volume Overview Strip -->
        <div
          data-testid="admin-telemetry-overview"
          class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3"
        >
          <div
            class="p-3.5 rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-low)] space-y-1.5 min-w-0"
          >
            <span
              class="text-[10px] font-mono uppercase tracking-wider text-[var(--on-surface-variant)] block"
            >
              Phạm vi thống kê
            </span>
            <div class="flex flex-wrap items-center gap-2">
              <p-tag
                data-testid="telemetry-scope-badge"
                [value]="scopeLabel()"
                [severity]="r.scope === 'USER' ? 'info' : 'success'"
              />
              <span class="text-xs text-[var(--on-surface-variant)]">{{ windowLabel() }}</span>
            </div>
          </div>

          <div
            class="p-3.5 rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-low)] space-y-1 min-w-0"
          >
            <span
              class="text-[10px] font-mono uppercase tracking-wider text-[var(--on-surface-variant)] block"
            >
              Người học hoạt động
            </span>
            <div
              class="text-lg font-serif font-bold text-[var(--on-surface)] ff-tabular"
              data-testid="telemetry-active-users-count"
            >
              {{ r.active_users_count }}
            </div>
          </div>

          <div
            class="p-3.5 rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-low)] space-y-1 min-w-0"
          >
            <span
              class="text-[10px] font-mono uppercase tracking-wider text-[var(--on-surface-variant)] block"
            >
              Tổng số lộ trình
            </span>
            <div
              class="text-lg font-serif font-bold text-[var(--primary)] ff-tabular"
              data-testid="telemetry-total-roadmaps-count"
            >
              {{ r.total_roadmaps_count }}
            </div>
          </div>

          <div
            class="p-3.5 rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-low)] space-y-1 min-w-0"
          >
            <span
              class="text-[10px] font-mono uppercase tracking-wider text-[var(--on-surface-variant)] block"
            >
              Thời điểm tổng hợp
            </span>
            <div
              class="text-xs sm:text-sm font-semibold text-[var(--on-surface)] ff-tabular"
              data-testid="telemetry-generated-at"
            >
              {{ r.generated_at | date: 'HH:mm dd/MM/yyyy' }}
            </div>
          </div>
        </div>

        <!-- Empty / Insufficient Sample Banner -->
        @if (hasNoBehavioralSamples()) {
          <div
            role="status"
            data-testid="admin-telemetry-empty-banner"
            class="p-4 rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-low)] flex items-start gap-2.5 text-xs sm:text-sm text-[var(--on-surface-variant)]"
          >
            <lucide-icon
              name="info"
              [size]="16"
              class="text-[var(--primary)] shrink-0 mt-0.5"
              aria-hidden="true"
            ></lucide-icon>
            <span>
              Chưa có đủ dữ liệu hành vi thực tế trong cửa sổ thời gian đã chọn. Toàn bộ các chỉ số
              chưa có mẫu được hiển thị là <strong>Chưa đủ dữ liệu</strong> thay vì 0%.
            </span>
          </div>
        } @else if (insufficientSignalsCount() > 0) {
          <div
            role="status"
            data-testid="admin-telemetry-partial-banner"
            class="px-4 py-3 rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-low)] flex items-start gap-2 text-xs text-[var(--on-surface-variant)]"
          >
            <lucide-icon
              name="info"
              [size]="15"
              class="text-[var(--primary)] shrink-0 mt-0.5"
              aria-hidden="true"
            ></lucide-icon>
            <span>
              Hiện có <strong>{{ insufficientSignalsCount() }}</strong> chỉ số chưa đủ mẫu để tính
              toán trong khoảng thời gian này và được gắn nhãn &ldquo;Chưa đủ dữ liệu&rdquo;.
            </span>
          </div>
        }

        <!-- 4 Behavioral KPI Signal Groups -->
        <div class="grid grid-cols-1 lg:grid-cols-2 gap-4" data-testid="admin-telemetry-groups">
          @for (group of signalGroups(); track group.id) {
            <article
              [attr.data-testid]="group.testId"
              class="rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-low)] p-4 space-y-3 min-w-0"
            >
              <div class="flex items-start justify-between gap-2">
                <div class="min-w-0">
                  <span
                    class="text-[10px] font-mono uppercase tracking-wider text-[var(--primary)] block"
                  >
                    {{ group.eyebrow }}
                  </span>
                  <h3 class="text-sm sm:text-base font-bold text-[var(--on-surface)] mt-0.5">
                    {{ group.title }}
                  </h3>
                </div>
                <lucide-icon
                  [name]="group.icon"
                  [size]="18"
                  class="text-[var(--primary)] shrink-0 mt-0.5"
                  aria-hidden="true"
                ></lucide-icon>
              </div>

              <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                @for (metric of group.metrics; track metric.key) {
                  <div
                    [attr.data-testid]="metric.testId"
                    class="p-3 rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] space-y-1 min-w-0"
                  >
                    <div class="text-[11px] font-medium text-[var(--on-surface-variant)]">
                      {{ metric.label }}
                    </div>
                    @if (metric.insufficient) {
                      <div class="pt-0.5">
                        <p-tag
                          [attr.data-testid]="metric.testId + '-insufficient'"
                          value="Chưa đủ dữ liệu"
                          severity="secondary"
                        />
                      </div>
                    } @else {
                      <div
                        [attr.data-testid]="metric.testId + '-value'"
                        class="text-base sm:text-lg font-serif font-bold text-[var(--on-surface)] ff-tabular"
                      >
                        {{ metric.valueText }}
                      </div>
                    }
                    @if (metric.detailText) {
                      <div class="text-[11px] text-[var(--on-surface-variant)] leading-snug">
                        {{ metric.detailText }}
                      </div>
                    }
                  </div>
                }
              </div>
            </article>
          }
        </div>
      }
    </section>
  `,
})
export class AdminTelemetryPanelComponent implements OnInit {
  private readonly adminTelemetryService = inject(AdminTelemetryService);
  private readonly destroyRef = inject(DestroyRef);

  readonly windowOptions: WindowSelectOption[] = [
    { label: '7 ngày gần nhất', value: '7' },
    { label: '30 ngày gần nhất', value: '30' },
    { label: '90 ngày gần nhất', value: '90' },
    { label: 'Toàn thời gian', value: 'ALL' },
  ];

  readonly windowOption = signal<TelemetryWindowOption>('30');
  readonly userIdInput = signal<string>('');
  readonly appliedUserId = signal<string | null>(null);
  readonly userIdValidationError = signal<string | null>(null);

  readonly loading = signal<boolean>(false);
  readonly errorMessage = signal<string | null>(null);
  readonly report = signal<AdminAIQualityTelemetryResponse | null>(null);

  readonly insufficientSet = computed<Set<string>>(
    () => new Set(this.report()?.insufficient_data_signals ?? []),
  );

  readonly insufficientSignalsCount = computed<number>(() => this.insufficientSet().size);

  readonly scopeLabel = computed<string>(() =>
    this.report()?.scope === 'USER' ? 'Theo người học' : 'Toàn hệ thống',
  );

  readonly windowLabel = computed<string>(() => {
    const days = this.report()?.window_days;
    if (days === null || days === undefined) {
      return 'Toàn thời gian';
    }
    return `${days} ngày gần nhất`;
  });

  readonly hasNoBehavioralSamples = computed<boolean>(() => {
    const r = this.report();
    if (!r) {
      return false;
    }
    return (
      r.total_proposals === 0 &&
      r.proof_attempts_count === 0 &&
      r.concept_masteries_count === 0 &&
      r.task_completion_rate == null &&
      r.session_completion_rate == null
    );
  });

  readonly signalGroups = computed<TelemetrySignalGroupView[]>(() => {
    const r = this.report();
    if (!r) {
      return [];
    }
    const insufficient = this.insufficientSet();

    return [
      {
        id: 'apply-rate',
        testId: 'telemetry-group-apply-rate',
        eyebrow: 'Nhóm 1 • Apply Rate',
        title: 'Tỉ lệ áp dụng lịch',
        icon: 'check-circle-2',
        metrics: [
          this.buildSignalMetric({
            key: 'apply_rate',
            testId: 'metric-apply-rate',
            label: 'Tỉ lệ áp dụng bản nháp',
            rawValue: r.apply_rate,
            insufficientSet: insufficient,
            formatter: (v) => this.formatPercent(v),
            detailText: `${r.applied_proposals} / ${r.total_proposals} bản nháp đã áp dụng`,
          }),
          {
            key: 'applied_vs_total',
            testId: 'metric-applied-proposals',
            label: 'Đã áp dụng / Tổng bản nháp',
            valueText: `${r.applied_proposals} / ${r.total_proposals}`,
            detailText: 'Bản nháp AI được người học chọn Apply',
            insufficient: false,
          },
          {
            key: 'discarded_proposals',
            testId: 'metric-discarded-proposals',
            label: 'Bản nháp bị hủy bỏ',
            valueText: String(r.discarded_proposals),
            detailText: 'Số đề xuất lịch bị loại bỏ không áp dụng',
            insufficient: false,
          },
        ],
      },
      {
        id: 'edit-cancel',
        testId: 'telemetry-group-edit-cancel',
        eyebrow: 'Nhóm 2 • Edit & Cancel',
        title: 'Chỉnh sửa & hủy',
        icon: 'edit-3',
        metrics: [
          this.buildSignalMetric({
            key: 'proposal_edit_rate',
            testId: 'metric-proposal-edit-rate',
            label: 'Tỉ lệ sửa bản nháp lịch',
            rawValue: r.proposal_edit_rate,
            insufficientSet: insufficient,
            formatter: (v) => this.formatPercent(v),
            detailText: 'Bản nháp có chỉnh sửa trước khi áp dụng',
          }),
          this.buildSignalMetric({
            key: 'avg_proposal_edits',
            testId: 'metric-avg-proposal-edits',
            label: 'Số lần sửa trung bình / bản nháp',
            rawValue: r.avg_proposal_edits,
            insufficientSet: insufficient,
            formatter: (v) => `${v.toFixed(2)} lần`,
            detailText: 'Mức độ can thiệp thủ công vào bản nháp AI',
          }),
          this.buildSignalMetric({
            key: 'task_manual_edit_rate',
            testId: 'metric-task-manual-edit-rate',
            label: 'Tỉ lệ sửa task thủ công',
            rawValue: r.task_manual_edit_rate,
            insufficientSet: insufficient,
            formatter: (v) => this.formatPercent(v),
            detailText: 'Task bị người học chỉnh sửa sau khi tạo',
          }),
          this.buildSignalMetric({
            key: 'task_cancel_rate',
            testId: 'metric-task-cancel-rate',
            label: 'Tỉ lệ hủy task',
            rawValue: r.task_cancel_rate,
            insufficientSet: insufficient,
            formatter: (v) => this.formatPercent(v),
            detailText: 'Task bị hủy trên tổng số task tạo ra',
          }),
        ],
      },
      {
        id: 'completion-adherence',
        testId: 'telemetry-group-completion-adherence',
        eyebrow: 'Nhóm 3 • Completion & Adherence',
        title: 'Hoàn thành & bám lịch',
        icon: 'bar-chart-3',
        metrics: [
          this.buildSignalMetric({
            key: 'task_completion_rate',
            testId: 'metric-task-completion-rate',
            label: 'Tỉ lệ hoàn thành task',
            rawValue: r.task_completion_rate,
            insufficientSet: insufficient,
            formatter: (v) => this.formatPercent(v),
            detailText: 'Task hoàn thành trên tổng task chưa bị hủy',
          }),
          this.buildSignalMetric({
            key: 'session_completion_rate',
            testId: 'metric-session-completion-rate',
            label: 'Tỉ lệ hoàn thành phiên học',
            rawValue: r.session_completion_rate,
            insufficientSet: insufficient,
            formatter: (v) => this.formatPercent(v),
            detailText: 'Phiên học kết thúc trọn vẹn kế hoạch',
          }),
          this.buildSignalMetric({
            key: 'session_early_stop_rate',
            testId: 'metric-session-early-stop-rate',
            label: 'Tỉ lệ dừng phiên sớm',
            rawValue: r.session_early_stop_rate,
            insufficientSet: insufficient,
            formatter: (v) => this.formatPercent(v),
            detailText: 'Phiên dừng sớm (PARTIAL hoặc CANCELLED)',
          }),
          this.buildSignalMetric({
            key: 'mean_actual_to_planned_ratio',
            testId: 'metric-actual-to-planned-ratio',
            label: 'Tỉ số thời lượng thực tế / dự kiến',
            rawValue: r.mean_actual_to_planned_ratio,
            insufficientSet: insufficient,
            formatter: (v) => `${v.toFixed(2)}×`,
            detailText: '1.00× nghĩa là thời lượng thực tế khớp dự kiến',
          }),
        ],
      },
      {
        id: 'mastery-calibration',
        testId: 'telemetry-group-mastery-calibration',
        eyebrow: 'Nhóm 4 • Mastery & Calibration',
        title: 'Năng lực & hiệu chuẩn',
        icon: 'graduation-cap',
        metrics: [
          this.buildSignalMetric({
            key: 'mastery_delta',
            testId: 'metric-mastery-delta',
            label: 'Tiến bộ năng lực (Mastery Delta)',
            rawValue: r.mastery_delta,
            insufficientSet: insufficient,
            formatter: (v) => this.formatSignedPoints(v),
            detailText: `${r.milestones_with_repeat_proofs} cột mốc có kiểm chứng lặp (${r.proof_attempts_count} lượt nộp)`,
          }),
          this.buildSignalMetric({
            key: 'mean_concept_mastery',
            testId: 'metric-mean-concept-mastery',
            label: 'Điểm làm chủ khái niệm TB',
            rawValue: r.mean_concept_mastery,
            insufficientSet: insufficient,
            formatter: (v) => this.formatPercent(v),
            detailText: `${r.concept_masteries_count} khái niệm được theo dõi`,
          }),
          this.buildSignalMetric({
            key: 'mean_calibration_error',
            testId: 'metric-mean-calibration-error',
            label: 'Sai số hiệu chuẩn tự tin',
            rawValue: r.mean_calibration_error,
            insufficientSet: insufficient,
            formatter: (v) => this.formatPercent(v),
            detailText: 'Chênh lệch TB giữa mức tự tin và điểm Prove Mode',
          }),
          this.buildSignalMetric({
            key: 'illusion_of_competence_rate',
            testId: 'metric-illusion-of-competence-rate',
            label: 'Tỉ lệ ảo tưởng năng lực',
            rawValue: r.illusion_of_competence_rate,
            insufficientSet: insufficient,
            formatter: (v) => this.formatPercent(v),
            detailText: 'Tự tin ≥ 80% nhưng điểm kiểm chứng < 60',
          }),
        ],
      },
    ];
  });

  ngOnInit(): void {
    this.loadTelemetry();
  }

  onWindowOptionChange(value: TelemetryWindowOption): void {
    this.windowOption.set(value || '30');
    this.loadTelemetry();
  }

  onUserIdInputChange(value: string): void {
    this.userIdInput.set(value);
    if (this.userIdValidationError()) {
      this.userIdValidationError.set(null);
    }
  }

  applyUserFilter(): void {
    const trimmed = this.userIdInput().trim();
    if (trimmed.length === 0) {
      this.userIdValidationError.set(null);
      this.appliedUserId.set(null);
      this.loadTelemetry();
      return;
    }

    if (!UUID_PATTERN.test(trimmed)) {
      this.userIdValidationError.set(
        'User ID phải đúng định dạng UUID (ví dụ: 550e8400-e29b-41d4-a716-446655440000).',
      );
      return;
    }

    this.userIdValidationError.set(null);
    this.appliedUserId.set(trimmed);
    this.loadTelemetry();
  }

  clearUserFilter(): void {
    this.userIdInput.set('');
    this.userIdValidationError.set(null);
    if (this.appliedUserId() !== null) {
      this.appliedUserId.set(null);
      this.loadTelemetry();
    }
  }

  loadTelemetry(): void {
    this.loading.set(true);
    this.errorMessage.set(null);

    const queryParams = this.buildQueryParams();

    this.adminTelemetryService
      .getAiQualityTelemetry(queryParams)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (res) => {
          this.report.set(res);
          this.loading.set(false);
        },
        error: (err: unknown) => {
          this.loading.set(false);
          this.errorMessage.set(this.mapErrorMessage(err));
        },
      });
  }

  private buildQueryParams(): AdminTelemetryQueryParams {
    const option = this.windowOption();
    const userId = this.appliedUserId();

    if (option === 'ALL') {
      return {
        allTime: true,
        userId,
      };
    }

    return {
      windowDays: Number(option),
      allTime: false,
      userId,
    };
  }

  private buildSignalMetric(params: {
    key: string;
    testId: string;
    label: string;
    rawValue: number | null | undefined;
    insufficientSet: Set<string>;
    formatter: (value: number) => string;
    detailText: string;
  }): TelemetryMetricView {
    const rawValue = params.rawValue;
    const isInsufficient =
      rawValue === null || rawValue === undefined || params.insufficientSet.has(params.key);

    return {
      key: params.key,
      testId: params.testId,
      label: params.label,
      valueText:
        isInsufficient || rawValue === null || rawValue === undefined
          ? INSUFFICIENT_DATA_LABEL
          : params.formatter(rawValue),
      detailText: params.detailText,
      insufficient: isInsufficient,
    };
  }

  private formatPercent(value: number): string {
    return `${(value * 100).toFixed(1)}%`;
  }

  private formatSignedPoints(value: number): string {
    const sign = value > 0 ? '+' : '';
    return `${sign}${value.toFixed(1)} điểm`;
  }

  private mapErrorMessage(err: unknown): string {
    if (err instanceof HttpErrorResponse) {
      if (err.status === 403) {
        return 'Bạn không có quyền ADMIN để xem dữ liệu giám sát chất lượng AI (403 Forbidden).';
      }
      if (err.status === 400 || err.status === 422) {
        return 'Tham số bộ lọc không hợp lệ. Vui lòng kiểm tra lại User ID (UUID) hoặc cửa sổ thời gian.';
      }
      if (err.status >= 500) {
        return 'Máy chủ gặp lỗi khi tổng hợp tín hiệu chất lượng AI (500). Vui lòng thử lại sau.';
      }
    }
    return 'Không thể tải dữ liệu giám sát chất lượng AI. Vui lòng kiểm tra kết nối và thử lại.';
  }
}
