import { AdminDashboardService } from '../services/admin-dashboard.service';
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
import { PageHeaderComponent } from '../../../shared/ui/page-header/page-header.component';
import {
  AdminAIQualityTelemetryResponse,
  AdminTelemetryQueryParams,
  AdminTelemetryService,
} from '../services/admin-telemetry.service';
import { AdminUserDTO, AdminUsersService } from '../services/admin-users.service';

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
  template: `
    <section
      data-testid="admin-telemetry-panel"
      aria-labelledby="admin-telemetry-heading"
      class="admin-page"
    >
      <!-- Integrated Canvas Header -->
      <div class="admin-head">
        <ff-page-header
          title="Giám sát"
          subtitle="Đánh giá đề xuất của AI qua cách người học lập kế hoạch, thực hiện và ôn tập."
          headingId="admin-telemetry-heading"
        >
          <button
            ffPageHeaderActions
            type="button"
            data-testid="admin-telemetry-refresh-btn"
            aria-label="Làm mới dữ liệu giám sát chất lượng AI"
            [disabled]="loading()"
            (click)="loadTelemetry()"
            class="admin-action admin-action--secondary shrink-0"
          >
            <lucide-icon name="refresh-cw" [size]="16" aria-hidden="true"></lucide-icon>
            <span>Làm mới</span>
          </button>
        </ff-page-header>
      </div>

      <div class="admin-body">
        @if (acknowledgementError()) {
          <div class="attention" role="alert"><span>Đã tải thống kê nhưng chưa lưu được trạng thái đã xem cảnh báo.</span><button class="admin-action admin-action--secondary" (click)="acknowledgeReview()">Thử lại</button></div>
        }
        <div class="telemetry-layout">
          <section class="telemetry-filters" aria-label="Bộ lọc giám sát">
            <div class="telemetry-filter-bar">
              <div>
                <label
                  for="admin-telemetry-window-filter"
                  class="block text-xs font-medium text-[var(--on-surface-variant)] mb-1.5"
                >
                  Khoảng thời gian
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

              <div class="telemetry-search">
                <label
                  for="admin-telemetry-user-search-input"
                  class="block text-xs font-medium text-[var(--on-surface-variant)] mb-1.5"
                >
                  Người học
                </label>
                <div class="flex gap-2">
                  <input
                    id="admin-telemetry-user-search-input"
                    data-testid="admin-telemetry-user-search-input"
                    pInputText
                    type="text"
                    class="w-full min-w-0 px-3 py-2 text-xs"
                    placeholder="Tìm theo tên hoặc email"
                    [ngModel]="userSearchQuery()"
                    (ngModelChange)="userSearchQuery.set($event)"
                    (keyup.enter)="searchUsers()"
                  />
                  <button
                    type="button"
                    data-testid="admin-telemetry-user-search-btn"
                    aria-label="Tìm người học"
                    [disabled]="userSearching() || !userSearchQuery().trim()"
                    (click)="searchUsers()"
                    class="admin-action admin-action--secondary !px-3.5 !min-h-[44px] text-xs shrink-0"
                  >
                    <lucide-icon name="search" [size]="16" aria-hidden="true"></lucide-icon>
                    <span>{{ userSearching() ? 'Đang tìm…' : 'Tìm' }}</span>
                  </button>
                </div>

                @if (selectedUserLabel(); as label) {
                  <div
                    class="mt-2 inline-flex items-center gap-1.5 max-w-full px-2.5 py-1 rounded-full text-[11px] font-medium bg-[var(--primary-soft)] text-[var(--primary)] border border-[var(--primary)]/20"
                    data-testid="admin-telemetry-selected-user"
                  >
                    <span class="truncate">Đang chọn: {{ label }}</span>
                  </div>
                }

                @if (userSearchError(); as serr) {
                  <p class="mt-1.5 text-xs text-[var(--error)]" role="alert">{{ serr }}</p>
                }

                @if (userSearchResults().length > 0) {
                  <ul
                    data-testid="admin-telemetry-user-results"
                    class="mt-2 max-h-48 overflow-y-auto rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] divide-y divide-[var(--outline-variant)] text-xs shadow-sm"
                  >
                    @for (u of userSearchResults(); track u.id) {
                      <li>
                        <button
                          type="button"
                          [attr.data-testid]="'telemetry-pick-user-' + u.id"
                          (click)="selectUserFromPicker(u)"
                          class="w-full text-left px-3 py-2.5 hover:bg-[var(--surface-container-low)] transition-colors cursor-pointer flex items-center justify-between gap-2"
                        >
                          <span class="min-w-0 truncate">
                            <strong class="font-medium text-[var(--on-surface)]">{{ u.full_name || u.email }}</strong>
                            <span class="text-[var(--on-surface-variant)] ml-1.5">{{ u.email }}</span>
                          </span>
                          <span class="text-[10px] text-[var(--on-surface-variant)] shrink-0">{{ u.tier }}</span>
                        </button>
                      </li>
                    }
                  </ul>
                }
              </div>

              <div class="telemetry-filter-actions">
                <button
                  type="button"
                  class="admin-action admin-action--secondary"
                  aria-controls="telemetry-advanced-filters"
                  [attr.aria-expanded]="advancedFiltersOpen()"
                  (click)="advancedFiltersOpen.set(!advancedFiltersOpen())"
                >
                  <lucide-icon name="filter" [size]="16" aria-hidden="true" />
                  Lọc nâng cao
                  @if (advancedFilterCount()) {
                    <span class="telemetry-filter-count">{{ advancedFilterCount() }}</span>
                  }
                </button>
                <button
                  type="button"
                  data-testid="admin-telemetry-clear-filter-btn"
                  aria-label="Xóa bộ lọc"
                  [disabled]="loading() || !hasActiveFilters()"
                  (click)="clearUserFilter()"
                  class="admin-action admin-action--secondary"
                >
                  <lucide-icon name="x" [size]="16" aria-hidden="true" />
                  Xóa bộ lọc
                </button>
              </div>
            </div>

            @if (advancedFiltersOpen()) {
              <div id="telemetry-advanced-filters" class="telemetry-advanced">
                <p class="telemetry-filter-hint">Tra cứu chính xác bằng ID. Để trống để xem toàn bộ dữ liệu.</p>
                <div class="telemetry-advanced-fields">
                  <div>
                    <label
                      for="admin-telemetry-roadmap-id-input"
                      class="block text-xs font-medium text-[var(--on-surface-variant)] mb-1.5"
                    >
                      ID lộ trình (UUID)
                    </label>
                    <input
                      id="admin-telemetry-roadmap-id-input"
                      data-testid="admin-telemetry-roadmap-id-input"
                      pInputText
                      type="text"
                      class="w-full min-w-0 px-3 py-2 font-mono text-xs"
                      placeholder="Nhập UUID lộ trình"
                      [attr.aria-describedby]="roadmapIdValidationError() ? 'telemetry-roadmap-error' : null"
                      [attr.aria-invalid]="roadmapIdValidationError() ? 'true' : null"
                      [ngModel]="roadmapIdInput()"
                      (ngModelChange)="onRoadmapIdInputChange($event)"
                      (keyup.enter)="applyUserFilter()"
                    />
                    @if (roadmapIdValidationError(); as rErr) {
                      <p
                        role="alert"
                        id="telemetry-roadmap-error"
                        data-testid="admin-telemetry-roadmapid-validation-error"
                        class="mt-1.5 text-xs text-[var(--error)]"
                      >
                        {{ rErr }}
                      </p>
                    }
                  </div>

                  <div>
                    <label
                      for="admin-telemetry-user-id-input"
                      class="block text-xs font-medium text-[var(--on-surface-variant)] mb-1.5"
                    >
                      ID người học (UUID)
                    </label>
                    <input
                      id="admin-telemetry-user-id-input"
                      data-testid="admin-telemetry-user-id-input"
                      pInputText
                      type="text"
                      class="w-full min-w-0 px-3 py-2 font-mono text-xs"
                      placeholder="Nhập UUID người học"
                      [attr.aria-describedby]="userIdValidationError() ? 'telemetry-user-error' : null"
                      [attr.aria-invalid]="userIdValidationError() ? 'true' : null"
                      [ngModel]="userIdInput()"
                      (ngModelChange)="onUserIdInputChange($event)"
                      (keyup.enter)="applyUserFilter()"
                    />
                    @if (userIdValidationError(); as validationErr) {
                      <p
                        role="alert"
                        id="telemetry-user-error"
                        data-testid="admin-telemetry-userid-validation-error"
                        class="mt-1.5 text-xs text-[var(--error)]"
                      >
                        {{ validationErr }}
                      </p>
                    }
                  </div>
                  <button
                    type="button"
                    data-testid="admin-telemetry-apply-filter-btn"
                    [disabled]="loading()"
                    (click)="applyUserFilter()"
                    class="admin-action"
                  >
                    Áp dụng bộ lọc
                  </button>
                </div>
              </div>
            }

            @if (appliedUserId() || appliedRoadmapId()) {
              <div class="telemetry-applied" data-testid="telemetry-applied-filters" aria-live="polite">
                <span class="font-medium">Đang lọc:</span>
                @if (appliedUserId(); as userId) {
                  <span>Người học: {{ userId === userIdInput().trim() && selectedUserLabel() ? selectedUserLabel() : userId }}</span>
                }
                @if (appliedRoadmapId(); as roadmapId) {
                  <span>Lộ trình: {{ roadmapId }}</span>
                }
              </div>
            }
          </section>

          <!-- Monitoring results -->
          <div class="admin-workbench__main">
            <!-- Loading State -->
            @if (loading()) {
              <div
                role="status"
                aria-live="polite"
                data-testid="admin-telemetry-loading"
                class="admin-card flex items-center gap-3 text-sm text-[var(--on-surface-variant)]"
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
                class="admin-card !border-[var(--error)]/40 !bg-[var(--error-soft)] flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-sm"
              >
                <div class="flex items-start gap-2.5 min-w-0">
                  <lucide-icon
                    name="alert-triangle"
                    [size]="18"
                    class="text-[var(--error)] shrink-0 mt-0.5"
                    aria-hidden="true"
                  ></lucide-icon>
                  <span class="text-[var(--on-surface)] break-words">{{ errMsg }}</span>
                </div>
                <button
                  type="button"
                  data-testid="admin-telemetry-retry-btn"
                  (click)="loadTelemetry()"
                  class="admin-action shrink-0 self-start sm:self-auto"
                >
                  Thử lại
                </button>
              </div>
            } @else if (report(); as r) {
              <!-- AI Call Summary -->
              @if (r.ai_call_summary; as ai) {
                <section
                  aria-labelledby="ai-usage-title"
                  data-testid="admin-telemetry-ai-call-summary"
                  class="admin-card space-y-4"
                >
                  <div class="flex flex-wrap items-center justify-between gap-2">
                    <h2 id="ai-usage-title" class="text-sm font-semibold text-[var(--on-surface)] m-0">
                      Hoạt động gọi AI
                    </h2>
                    <span class="admin-badge-pill">{{ windowLabel() }}</span>
                  </div>

                  <dl class="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-3 m-0">
                    <div class="p-3.5 rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-low)] min-w-0">
                      <dt class="text-xs text-[var(--on-surface-variant)]">Lượt gọi AI</dt>
                      <dd class="text-lg font-semibold ff-tabular text-[var(--on-surface)] mt-1 m-0" data-testid="ai-summary-total-calls">
                        {{ ai.total_calls }}
                      </dd>
                      <div class="text-[11px] text-[var(--on-surface-variant)] mt-1">
                        Thành công: <span class="ff-tabular">{{ ai.success_calls }}</span>
                      </div>
                    </div>

                    <div class="p-3.5 rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-low)] min-w-0">
                      <dt class="text-xs text-[var(--on-surface-variant)]">Thất bại / Timeout</dt>
                      <dd class="text-lg font-semibold ff-tabular text-[var(--on-surface)] mt-1 m-0" data-testid="ai-summary-failed-calls">
                        {{ ai.failed_calls }} / {{ ai.timeout_calls }}
                      </dd>
                      <div class="text-[11px] text-[var(--on-surface-variant)] mt-1">
                        Giới hạn quota: <span class="ff-tabular">{{ ai.rate_limited_calls }}</span>
                      </div>
                    </div>

                    <div class="p-3.5 rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-low)] min-w-0">
                      <dt class="text-xs text-[var(--on-surface-variant)]">Tokens (in / out)</dt>
                      <dd class="text-sm font-semibold ff-tabular text-[var(--on-surface)] mt-1.5 m-0 break-all" data-testid="ai-summary-tokens">
                        {{ ai.prompt_tokens.toLocaleString('vi-VN') }} / {{ ai.completion_tokens.toLocaleString('vi-VN') }}
                      </dd>
                    </div>

                    <div class="p-3.5 rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-low)] min-w-0">
                      <dt class="text-xs text-[var(--on-surface-variant)]">Chi phí dự toán</dt>
                      <dd class="text-lg font-semibold ff-tabular text-[var(--primary)] mt-1 m-0" data-testid="ai-summary-cost">
                        \${{ ai.estimated_cost_usd.toFixed(4) }}
                      </dd>
                      @if (ai.cost_completeness_status === 'INCOMPLETE_LOWER_BOUND') {
                        <div class="text-[11px] text-[var(--warning)] mt-1">
                          Chưa đầy đủ ({{ ai.unpriced_calls }} UNPRICED)
                        </div>
                      }
                    </div>
                  </dl>
                </section>
              }

              <!-- Scope & Volume Overview -->
              <div data-testid="admin-telemetry-overview" class="admin-card space-y-4">
                <div class="flex flex-wrap items-center justify-between gap-2">
                  <div class="flex flex-wrap items-center gap-2 min-w-0">
                    <span class="text-sm font-semibold text-[var(--on-surface)]">Phạm vi thống kê</span>
                    <p-tag
                      data-testid="telemetry-scope-badge"
                      [value]="scopeLabel()"
                      [severity]="r.scope === 'USER' ? 'info' : 'success'"
                    />
                  </div>
                  <span class="text-xs text-[var(--on-surface-variant)]">{{ windowLabel() }}</span>
                </div>

                <dl class="grid grid-cols-1 sm:grid-cols-3 gap-3 m-0">
                  <div class="p-3.5 rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-low)] min-w-0">
                    <dt class="text-xs font-medium text-[var(--on-surface-variant)]">
                      Người học hoạt động
                    </dt>
                    <dd
                      class="text-lg font-semibold ff-tabular text-[var(--on-surface)] mt-1 m-0"
                      data-testid="telemetry-active-users-count"
                    >
                      {{ r.active_users_count }}
                    </dd>
                  </div>

                  <div class="p-3.5 rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-low)] min-w-0">
                    <dt class="text-xs font-medium text-[var(--on-surface-variant)]">
                      Tổng số lộ trình
                    </dt>
                    <dd
                      class="text-lg font-semibold ff-tabular text-[var(--primary)] mt-1 m-0"
                      data-testid="telemetry-total-roadmaps-count"
                    >
                      {{ r.total_roadmaps_count }}
                    </dd>
                  </div>

                  <div class="p-3.5 rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-low)] min-w-0">
                    <dt class="text-xs font-medium text-[var(--on-surface-variant)]">
                      Thời điểm tổng hợp
                    </dt>
                    <dd
                      class="text-sm font-semibold ff-tabular text-[var(--on-surface)] mt-1.5 m-0"
                      data-testid="telemetry-generated-at"
                    >
                      {{ r.generated_at | date: 'HH:mm dd/MM/yyyy' }}
                    </dd>
                  </div>
                </dl>
              </div>

              <!-- Empty / Insufficient Sample Banner -->
              @if (hasNoBehavioralSamples()) {
                <div
                  role="status"
                  data-testid="admin-telemetry-empty-banner"
                  class="px-4 py-3.5 rounded-2xl border border-[var(--outline-variant)] bg-[var(--surface-container-low)] flex items-start gap-2.5 text-xs sm:text-sm text-[var(--on-surface-variant)]"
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
                  class="px-4 py-3 rounded-2xl border border-[var(--warning)]/25 bg-[var(--warning-soft)] flex items-start gap-2.5 text-xs text-[var(--on-surface)]"
                >
                  <lucide-icon
                    name="info"
                    [size]="16"
                    class="text-[var(--warning)] shrink-0 mt-0.5"
                    aria-hidden="true"
                  ></lucide-icon>
                  <span>
                    Hiện có <strong>{{ insufficientSignalsCount() }}</strong> chỉ số chưa đủ mẫu để tính
                    toán trong khoảng thời gian này và được gắn nhãn &ldquo;Chưa đủ dữ liệu&rdquo;.
                  </span>
                </div>
              }

              <!-- 4 Behavioral KPI Signal Groups -->
              <div class="grid grid-cols-1 xl:grid-cols-2 gap-4" data-testid="admin-telemetry-groups">
                @for (group of signalGroups(); track group.id) {
                  <article
                    [attr.data-testid]="group.testId"
                    class="admin-card flex flex-col gap-3 min-w-0"
                  >
                    <div class="flex items-center justify-between gap-2.5 pb-3 border-b border-[var(--outline-variant)]">
                      <h2 class="text-sm font-semibold text-[var(--on-surface)] m-0 truncate">
                        {{ group.title }}
                      </h2>
                      <span class="w-8 h-8 rounded-lg bg-[var(--primary-soft)] text-[var(--primary)] inline-flex items-center justify-center shrink-0">
                        <lucide-icon
                          [name]="group.icon"
                          [size]="16"
                          aria-hidden="true"
                        ></lucide-icon>
                      </span>
                    </div>

                    <div class="divide-y divide-[var(--outline-variant)]">
                      @for (metric of group.metrics; track metric.key) {
                        <div
                          [attr.data-testid]="metric.testId"
                          class="py-3 first:pt-1 last:pb-0 flex items-start justify-between gap-3 min-w-0"
                        >
                          <div class="min-w-0 space-y-0.5">
                            <div class="text-xs font-medium text-[var(--on-surface)]">
                              {{ metric.label }}
                            </div>
                            @if (metric.detailText) {
                              <div class="text-[11px] text-[var(--on-surface-variant)] leading-snug">
                                {{ metric.detailText }}
                              </div>
                            }
                          </div>

                          <div class="shrink-0 text-right">
                            @if (metric.insufficient) {
                              <p-tag
                                [attr.data-testid]="metric.testId + '-insufficient'"
                                value="Chưa đủ dữ liệu"
                                severity="secondary"
                              />
                            } @else {
                              <span
                                [attr.data-testid]="metric.testId + '-value'"
                                class="text-sm sm:text-base font-semibold ff-tabular text-[var(--on-surface)]"
                              >
                                {{ metric.valueText }}
                              </span>
                            }
                          </div>
                        </div>
                      }
                    </div>
                  </article>
                }
              </div>
            }
          </div>
        </div>
      </div>
    </section>
  `,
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
