import { AdminDashboardService } from '../../data/admin-dashboard.service';
import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  OnInit,
  computed,
  inject,
  signal,
} from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { Subscription } from 'rxjs';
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
  Search,
  X,
} from 'lucide-angular';
import { InputTextModule } from 'primeng/inputtext';
import { SelectModule } from 'primeng/select';
import { TagModule } from 'primeng/tag';
import { PageHeaderComponent } from '@shared/ui/page-header/page-header.component';
import {
  AdminAIQualityTelemetryResponse,
  AdminTelemetryQueryParams,
  AdminTelemetryService,
} from '../../data/admin-telemetry.service';
import { AdminUserDTO, AdminUsersService } from '../../data/admin-users.service';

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
        Search,
        X,
      }),
    },
  ],
  imports: [DatePipe, FormsModule, LucideAngularModule, InputTextModule, SelectModule, TagModule, PageHeaderComponent],
  styleUrl: './admin-telemetry-panel.component.scss',
  templateUrl: './admin-telemetry-panel.component.html',
})
export class AdminTelemetryPanelComponent implements OnInit {
  private readonly dashboardService = inject(AdminDashboardService);
  readonly acknowledgementError = signal(false);

  private readonly adminTelemetryService = inject(AdminTelemetryService);
  private readonly adminUsersService = inject(AdminUsersService);
  private readonly route = inject(ActivatedRoute);
  private readonly destroyRef = inject(DestroyRef);

  readonly windowOptions: WindowSelectOption[] = [
    { label: '7 ngày gần nhất', value: '7' },
    { label: '30 ngày gần nhất', value: '30' },
    { label: '90 ngày gần nhất', value: '90' },
    { label: 'Toàn thời gian', value: 'ALL' },
  ];

  readonly advancedFiltersOpen = signal(false);
  readonly advancedFilterCount = computed(() =>
    Number(Boolean(this.userIdInput().trim())) + Number(Boolean(this.roadmapIdInput().trim())),
  );

  readonly windowOption = signal<TelemetryWindowOption>('30');
  readonly userIdInput = signal<string>('');
  readonly appliedUserId = signal<string | null>(null);
  readonly userIdValidationError = signal<string | null>(null);

  readonly roadmapIdInput = signal<string>('');
  readonly appliedRoadmapId = signal<string | null>(null);
  readonly roadmapIdValidationError = signal<string | null>(null);

  readonly userSearchQuery = signal<string>('');
  readonly userSearching = signal<boolean>(false);
  readonly userSearchError = signal<string | null>(null);
  readonly userSearchResults = signal<AdminUserDTO[]>([]);
  readonly selectedUserLabel = signal<string | null>(null);

  readonly loading = signal<boolean>(false);
  readonly errorMessage = signal<string | null>(null);
  readonly report = signal<AdminAIQualityTelemetryResponse | null>(null);

  readonly hasActiveFilters = computed<boolean>(
    () =>
      Boolean(this.userSearchQuery().trim()) ||
      Boolean(this.appliedUserId()) ||
      Boolean(this.appliedRoadmapId()) ||
      this.userIdInput().trim().length > 0 ||
      this.roadmapIdInput().trim().length > 0,
  );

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

  private reportRequest?: Subscription;
  private userSearchRequest?: Subscription;

  ngOnInit(): void {
    const days = this.route.snapshot.queryParamMap.get('days');
    if (days === '7' || days === '30' || days === '90') this.windowOption.set(days);
    this.loadTelemetry();
  }

  onWindowOptionChange(value: TelemetryWindowOption): void {
    this.windowOption.set(value || '30');
    this.loadTelemetry();
  }

  onUserIdInputChange(value: string): void {
    this.userIdInput.set(value);
    this.selectedUserLabel.set(null);
    if (this.userIdValidationError()) {
      this.userIdValidationError.set(null);
    }
  }

  onRoadmapIdInputChange(value: string): void {
    this.roadmapIdInput.set(value);
    if (this.roadmapIdValidationError()) {
      this.roadmapIdValidationError.set(null);
    }
  }

  searchUsers(): void {
    const q = this.userSearchQuery().trim();
    if (!q) {
      this.userSearchResults.set([]);
      return;
    }
    this.userSearchRequest?.unsubscribe();
    this.userSearching.set(true);
    this.userSearchError.set(null);
    this.userSearchRequest = this.adminUsersService
      .listUsers({ search: q, limit: 8 })
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (res) => {
          this.userSearchResults.set(res.items);
          this.userSearching.set(false);
          if (res.items.length === 0) {
            this.userSearchError.set('Không tìm thấy người học phù hợp.');
          }
        },
        error: () => {
          this.userSearching.set(false);
          this.userSearchError.set('Không thể tìm kiếm người học. Vui lòng thử lại.');
        },
      });
  }

  selectUserFromPicker(user: AdminUserDTO): void {
    this.userIdInput.set(user.id);
    this.selectedUserLabel.set(`${user.full_name || user.email} (${user.email})`);
    this.userSearchResults.set([]);
    this.userSearchError.set(null);
    this.applyUserFilter();
  }

  applyUserFilter(): void {
    const trimmedUser = this.userIdInput().trim();
    const trimmedRoadmap = this.roadmapIdInput().trim();

    let hasError = false;
    if (trimmedUser.length > 0 && !UUID_PATTERN.test(trimmedUser)) {
      this.userIdValidationError.set(
        'User ID phải đúng định dạng UUID (ví dụ: 550e8400-e29b-41d4-a716-446655440000).',
      );
      hasError = true;
    } else {
      this.userIdValidationError.set(null);
    }

    if (trimmedRoadmap.length > 0 && !UUID_PATTERN.test(trimmedRoadmap)) {
      this.roadmapIdValidationError.set(
        'Roadmap ID phải đúng định dạng UUID (ví dụ: 550e8400-e29b-41d4-a716-446655440000).',
      );
      hasError = true;
    } else {
      this.roadmapIdValidationError.set(null);
    }

    if (hasError) {
      this.advancedFiltersOpen.set(true);
      return;
    }

    this.appliedUserId.set(trimmedUser.length > 0 ? trimmedUser : null);
    this.appliedRoadmapId.set(trimmedRoadmap.length > 0 ? trimmedRoadmap : null);
    this.loadTelemetry();
  }

  clearUserFilter(): void {
    this.userSearchRequest?.unsubscribe();
    this.userSearching.set(false);
    const hadApplied = this.appliedUserId() !== null || this.appliedRoadmapId() !== null;
    this.userIdInput.set('');
    this.roadmapIdInput.set('');
    this.userSearchQuery.set('');
    this.userSearchResults.set([]);
    this.selectedUserLabel.set(null);
    this.userIdValidationError.set(null);
    this.roadmapIdValidationError.set(null);
    this.userSearchError.set(null);
    if (hadApplied) {
      this.appliedUserId.set(null);
      this.appliedRoadmapId.set(null);
      this.loadTelemetry();
    }
  }

  loadTelemetry(): void {
    this.reportRequest?.unsubscribe();
    this.loading.set(true);
    this.errorMessage.set(null);

    const queryParams = this.buildQueryParams();

    this.reportRequest = this.adminTelemetryService
      .getAiQualityTelemetry(queryParams)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (res) => {
          this.report.set(res);
          this.loading.set(false);
          this.acknowledgeReview();
        },
        error: (err: unknown) => {
          this.loading.set(false);
          this.errorMessage.set(this.mapErrorMessage(err));
        },
      });
  }

  acknowledgeReview(): void {
    const before = this.route.snapshot.queryParamMap.get('review_before');
    const days = Number(this.route.snapshot.queryParamMap.get('days'));
    if (!before || ![7, 30, 90].includes(days)) return;
    this.dashboardService.acknowledgeAiErrors(days, before).pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
      next: () => this.acknowledgementError.set(false),
      error: () => this.acknowledgementError.set(true),
    });
  }

  private buildQueryParams(): AdminTelemetryQueryParams {
    const option = this.windowOption();
    const userId = this.appliedUserId();
    const roadmapId = this.appliedRoadmapId();

    if (option === 'ALL') {
      return {
        allTime: true,
        userId,
        roadmapId,
      };
    }

    return {
      windowDays: Number(option),
      allTime: false,
      userId,
      roadmapId,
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
        return 'Bạn không có quyền ADMIN để xem dữ liệu giám sát chất lượng AI.';
      }
      if (err.status === 422) {
        return 'Tham số lọc không hợp lệ. Vui lòng kiểm tra lại User ID hoặc Roadmap ID.';
      }
      if (err.status >= 500) {
        return `Máy chủ gặp lỗi (${err.status}) khi tổng hợp dữ liệu giám sát chất lượng AI. Vui lòng thử lại.`;
      }
      const payload = err.error as { detail?: unknown; message?: unknown } | null;
      if (typeof payload?.detail === 'string' && payload.detail.trim().length > 0) {
        return payload.detail;
      }
      if (typeof payload?.message === 'string' && payload.message.trim().length > 0) {
        return payload.message;
      }
    }
    return 'Không thể tải dữ liệu giám sát chất lượng AI. Vui lòng thử lại.';
  }
}
