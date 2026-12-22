import {
  Component,
  ChangeDetectionStrategy,
  ElementRef,
  inject,
  linkedSignal,
  signal,
  computed,
  OnInit,
  viewChildren,
} from '@angular/core';
import { CommonModule, DatePipe, DecimalPipe } from '@angular/common';
import { FormBuilder, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import {
  LucideAngularModule,
  LUCIDE_ICONS,
  LucideIconProvider,
  User,
  Check,
  ChevronDown,
  Lock,
  Shield,
  RotateCcw,
  Sparkles,
  Clock,
  Brain,
  Compass,
  Filter,
  CheckCircle2,
  AlertTriangle,
  Layers,
  ArrowRight,
} from 'lucide-angular';
import { ConfirmationService } from 'primeng/api';
import { AppToastService } from '../../../core/services/app-toast.service';
import { HasPendingChanges } from '../../../core/guards/pending-changes.guard';
import { ProfileService } from '../services/profile.service';
import type { LearnerMemoryResponseDTO } from '../models/profile.model';
import { PageHeaderComponent } from '../../../shared/ui/page-header/page-header.component';

interface TimezoneOption {
  value: string;
  label: string;
  offset: string;
}

type ProfileTab = 'personal' | 'learning' | 'memory' | 'reset';

const MEMORY_TITLES: Readonly<Record<string, string>> = {
  'preference:learning_style': 'Cách học bạn ưu tiên',
  'preference:desired_depth': 'Mức độ chuyên sâu mong muốn',
  'constraint:learning_pace': 'Nhịp học và thời gian có thể dành',
  'background:prior_knowledge': 'Kiến thức đã có',
  'background:practical_experience': 'Kinh nghiệm thực hành',
  prove_mode: 'Kết quả kiểm chứng cột mốc',
  weekly_review: 'Ghi nhận từ tổng kết tuần',
  monthly_review: 'Ghi nhận từ đánh giá tháng',
  session_capacity: 'Thời lượng phiên học phù hợp',
};

const MEMORY_ORIGINS: Readonly<Record<string, string>> = {
  EXPLICIT: 'Bạn cung cấp',
  OBSERVED: 'Từ hoạt động học',
  INFERRED: 'Nhận định của AI',
};

const MEMORY_CATEGORY_ALIASES: Readonly<Record<string, string>> = {
  PREFERENCE: 'PROFILE',
  BEHAVIOR: 'BEHAVIORAL',
};

@Component({
  selector: 'app-profile-page',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    CommonModule,
    ReactiveFormsModule,
    DatePipe,
    DecimalPipe,
    LucideAngularModule,
    PageHeaderComponent,
  ],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        User,
        Check,
        ChevronDown,
        Lock,
        Shield,
        RotateCcw,
        Sparkles,
        Clock,
        Brain,
        Compass,
        Filter,
        CheckCircle2,
        AlertTriangle,
        Layers,
        ArrowRight,
      }),
    },
  ],
  template: `
    <div class="min-h-screen bg-[var(--surface)] text-[var(--on-surface)]">
      <div class="max-w-7xl mx-auto w-full px-4 sm:px-6 lg:px-8 py-6 sm:py-8 space-y-6">
        <!-- Top Editorial Header -->
        <ff-page-header
          title="Hồ sơ người học"
          subtitle="Cập nhật thông tin tài khoản, múi giờ và theo dõi thói quen học tập của bạn."
        >
          <div
            ffPageHeaderActions
            data-testid="srl-state-badge"
            class="inline-flex items-center gap-2 text-xs text-[var(--on-surface-variant)] bg-[var(--surface-container-lowest)] border border-[var(--outline-variant)] px-3 py-1.5 rounded-full"
          >
            <span
              class="w-2 h-2 rounded-full"
              [ngClass]="isSrlColdStart() ? 'bg-[var(--warning)]' : 'bg-[var(--primary)]'"
              aria-hidden="true"
            ></span>
            <span>{{ isSrlColdStart() ? 'Thói quen: Chưa đủ dữ liệu' : 'Thói quen: Đang cá nhân hóa' }}</span>
          </div>
        </ff-page-header>

        <!-- 2-Column Master-Detail Layout -->
        <div class="grid grid-cols-1 items-start gap-6 lg:grid-cols-[16rem_minmax(0,1fr)] xl:grid-cols-[18rem_minmax(0,1fr)]">
          <!-- Left Column (lg:col-span-4): Identity Card & Sticky Index -->
          <aside class="min-w-0 space-y-4 lg:sticky lg:top-24">
            <!-- Identity Hero Card -->
            <div class="bg-white rounded-2xl border border-[#EAE8E7] p-5 shadow-xs space-y-5">
              <div class="flex flex-col items-center text-center">
                <!-- Monogram Avatar -->
                <div class="w-16 h-16 rounded-full bg-[#246B4A]/10 text-[#246B4A] border border-[#246B4A]/25 font-bold text-xl flex items-center justify-center font-sans">
                  {{ userInitials() }}
                </div>

                <!-- Full Name & Badges -->
                <h2 class="mt-3 max-w-full break-words font-sans text-lg font-bold tracking-tight text-[#1B1C1C]">
                  {{ profile()?.full_name || 'Đang tải...' }}
                </h2>

                <!-- Email with verified check -->
                <div class="mt-1 flex max-w-full items-center gap-1.5 text-xs text-[var(--on-surface-variant)]">
                  <span class="min-w-0 [overflow-wrap:anywhere]">{{ profile()?.email || '' }}</span>
                  <span class="inline-flex items-center text-[var(--primary)]" title="Email đã xác thực">
                    <lucide-icon name="check-circle-2" [size]="14" class="shrink-0" aria-hidden="true"></lucide-icon>
                  </span>
                </div>

                <!-- Tier Pill -->
                <div class="flex items-center gap-2 mt-3">
                  <span
                    class="px-2.5 py-0.5 rounded-full text-xs font-semibold border"
                    [ngClass]="{
                      'bg-[var(--primary-soft)] text-[var(--primary)] border-[var(--primary)]/25': profile()?.tier === 'PRO' || profile()?.tier === 'PREMIUM',
                      'bg-[var(--surface-container-low)] text-[var(--on-surface-variant)] border-[var(--outline-variant)]': profile()?.tier !== 'PRO' && profile()?.tier !== 'PREMIUM'
                    }"
                  >
                    {{ profile()?.tier === 'PRO' || profile()?.tier === 'PREMIUM' ? 'Gói Premium' : 'Gói Miễn phí' }}
                  </span>
                </div>
              </div>

              <!-- Metadata Divider -->
              <div class="border-t border-[#EAE8E7] pt-4 space-y-2 text-xs">
                <div class="flex justify-between items-center text-[#656464]">
                  <span>Múi giờ:</span>
                  <span class="font-sans text-[#1B1C1C] font-medium">{{ profile()?.timezone || 'Asia/Ho_Chi_Minh' }}</span>
                </div>
                <div class="flex justify-between items-center text-[#656464]">
                  <span>Ngày tham gia:</span>
                  <span class="font-sans text-[#1B1C1C] tabular-nums">{{ profile()?.created_at | date: 'dd/MM/yyyy' }}</span>
                </div>
              </div>
            </div>

            <div
              class="grid gap-1 rounded-2xl border border-[#EAE8E7] bg-white p-4 shadow-xs"
              role="tablist"
              aria-label="Nội dung hồ sơ"
              aria-orientation="vertical"
            >
              @for (tab of profileTabs; track tab.id; let index = $index) {
                <button
                  #profileTabButton
                  type="button"
                  role="tab"
                  [id]="'profile-tab-' + tab.id"
                  [attr.aria-controls]="tab.panelId"
                  [attr.aria-selected]="activeTab() === tab.id"
                  [attr.tabindex]="activeTab() === tab.id ? 0 : -1"
                  class="flex w-full cursor-pointer items-center rounded-lg px-3 py-2 text-left text-sm font-medium transition-colors focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-[var(--primary)] aria-selected:font-semibold"
                  [class]="tab.id === 'reset'
                    ? 'text-[#BA1A1A] hover:bg-rose-50 aria-selected:bg-rose-50'
                    : 'text-[#1B1C1C] hover:bg-[#FBF9F8] hover:text-[#246B4A] aria-selected:bg-[#FBF9F8] aria-selected:text-[#246B4A]'"
                  (click)="activeTab.set(tab.id)"
                  (keydown)="onTabKeydown($event, index)"
                >
                  {{ tab.label }}
                </button>
              }
            </div>
          </aside>

          <div class="min-w-0">
            <!-- Section 1: Thông tin cá nhân & Múi giờ -->
            <section
              id="profile-panel-personal"
              role="tabpanel"
              aria-labelledby="profile-tab-personal"
              [hidden]="activeTab() !== 'personal'"
              class="space-y-5 rounded-2xl border border-[#EAE8E7] bg-white p-6 shadow-xs sm:p-7"
            >
              <div class="border-b border-[#EAE8E7] pb-4">
                <h2 class="text-xl font-sans font-bold text-[#1B1C1C] tracking-tight">
                  Thông tin cá nhân &amp; múi giờ
                </h2>
                <p class="text-xs sm:text-sm text-[#656464] mt-1">
                  Múi giờ dùng để tính đúng khung giờ học và nhắc nhiệm vụ quá hạn.
                </p>
              </div>

              <form [formGroup]="profileForm" (ngSubmit)="onSaveProfile()" class="grid grid-cols-1 gap-4 lg:grid-cols-2">
                <!-- Full Name Field -->
                <div>
                  <label for="full_name" class="block text-xs font-semibold text-[#1B1C1C] mb-1.5">
                    Họ và tên
                  </label>
                  <input
                    id="full_name"
                    type="text"
                    formControlName="full_name"
                    class="w-full px-3.5 py-2.5 rounded-xl border border-[#EAE8E7] bg-white text-sm text-[#1B1C1C] focus:outline-none focus:border-[#246B4A] transition-colors"
                    placeholder="Nhập họ và tên"
                  />
                  @if (profileForm.get('full_name')?.invalid && profileForm.get('full_name')?.touched) {
                    <p class="text-xs text-[var(--error)] mt-1.5 flex items-center gap-1">
                      <lucide-icon name="alert-triangle" [size]="14" aria-hidden="true"></lucide-icon>
                      <span>Họ và tên phải có từ 2 đến 100 ký tự.</span>
                    </p>
                  }
                </div>

                <!-- Timezone Field -->
                <div class="min-w-0">
                  <label for="timezone" class="block text-xs font-semibold text-[var(--on-surface)] mb-1.5">
                    Múi giờ
                  </label>
                  <div class="relative">
                    <select
                      id="timezone"
                      formControlName="timezone"
                      class="ff-native-select w-full px-3.5 py-2.5 pr-10 rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] text-sm text-[var(--on-surface)] font-sans focus:outline-none focus:border-[var(--primary)] transition-colors cursor-pointer"
                    >
                      @for (tz of timezoneOptions; track tz.value) {
                        <option [value]="tz.value">
                          {{ tz.label }} ({{ tz.offset }})
                        </option>
                      }
                    </select>
                    <span class="pointer-events-none absolute inset-y-0 right-3 inline-flex items-center justify-center text-[var(--on-surface-variant)]">
                      <lucide-icon name="chevron-down" [size]="16" aria-hidden="true"></lucide-icon>
                    </span>
                  </div>
                </div>

                <!-- Readonly Email Field -->
                <div class="min-w-0 lg:col-span-full">
                  <label for="profile-login-email" class="block text-xs font-semibold text-[var(--on-surface-variant)] mb-1.5">
                    Email đăng nhập
                  </label>
                  <div class="relative">
                    <input
                      id="profile-login-email"
                      type="email"
                      [value]="profile()?.email || ''"
                      readonly
                      aria-describedby="profile-login-email-hint"
                      class="w-full px-3.5 py-2.5 pl-9 rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-low)] text-sm text-[var(--on-surface-variant)] font-sans cursor-not-allowed select-all"
                    />
                    <span class="pointer-events-none absolute inset-y-0 left-3 inline-flex items-center justify-center text-[var(--on-surface-variant)]">
                      <lucide-icon name="lock" [size]="14" aria-hidden="true"></lucide-icon>
                    </span>
                  </div>
                  <span id="profile-login-email-hint" class="text-[11px] text-[var(--on-surface-variant)] mt-1 block">
                    Email đăng nhập không thể thay đổi để đảm bảo an toàn tài khoản.
                  </span>
                </div>

                <!-- Action Bar -->
                <div class="flex items-center justify-end gap-3 border-t border-[var(--outline-variant)] pt-3 lg:col-span-full">
                  <button
                    type="submit"
                    [disabled]="profileForm.invalid || profileForm.pristine || profileService.profileSaving()"
                    class="inline-flex items-center gap-2 px-5 py-2.5 rounded-full text-xs font-semibold text-[var(--on-primary)] bg-[var(--primary)] hover:bg-[var(--primary-container)] transition-colors disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer"
                  >
                    @if (profileService.profileSaving()) {
                      <div class="w-3.5 h-3.5 border-2 border-white/30 border-t-white rounded-full animate-spin"></div>
                      <span>Đang lưu...</span>
                    } @else {
                      <lucide-icon name="check" [size]="14" aria-hidden="true"></lucide-icon>
                      <span>Lưu thay đổi</span>
                    }
                  </button>
                </div>
              </form>
            </section>

            <!-- Section 2: Thói quen học tập -->
            <section
              id="profile-panel-learning"
              role="tabpanel"
              aria-labelledby="profile-tab-learning"
              [hidden]="activeTab() !== 'learning'"
              tabindex="0"
              class="space-y-5 rounded-2xl border border-[#EAE8E7] bg-white p-6 shadow-xs focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-[var(--primary)] sm:p-7"
            >
              <div class="border-b border-[#EAE8E7] pb-4">
                <h2 class="text-xl font-sans font-bold text-[#1B1C1C] tracking-tight">
                  Thói quen học tập
                </h2>
                <p class="text-xs sm:text-sm text-[#656464] mt-1">
                  Tổng hợp tự động từ lịch sử các phiên Pomodoro bạn đã hoàn thành.
                </p>
              </div>

              @if (isSrlColdStart()) {
                <div
                  data-testid="srl-insufficient-data-banner"
                  class="p-4 rounded-xl bg-[var(--warning-soft)] border border-[var(--warning)]/30 text-xs text-[var(--on-surface)] flex items-start gap-3"
                >
                  <lucide-icon name="alert-triangle" [size]="16" class="text-[var(--warning)] shrink-0 mt-0.5" aria-hidden="true"></lucide-icon>
                  <p class="leading-relaxed">
                    Chưa đủ dữ liệu học tập ({{ srlProfile()?.total_completed_sessions ?? 0 }}/{{ srlProfile()?.min_sessions_required ?? 3 }} phiên hoàn thành). Hãy hoàn thành thêm phiên học để hệ thống tính toán chỉ số cá nhân hóa.
                  </p>
                </div>
              }

              <!-- 3 Metrics Grid -->
              <div class="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <!-- Metric 1: Thời lượng tập trung tối ưu -->
                <div class="bg-[var(--surface-container-low)] rounded-xl border border-[var(--outline-variant)] p-4 space-y-1.5">
                  <div class="flex items-center justify-between text-[var(--on-surface-variant)]">
                    <span class="text-xs font-medium">Thời lượng tập trung tối ưu</span>
                    <lucide-icon name="clock" [size]="14" class="text-[var(--primary)] shrink-0" aria-hidden="true"></lucide-icon>
                  </div>
                  <div class="text-2xl font-bold font-sans text-[var(--on-surface)] tabular-nums" data-testid="srl-optimal-focus">
                    @if (!isSrlColdStart() && srlProfile()?.optimal_focus_duration_mins !== null && srlProfile()?.optimal_focus_duration_mins !== undefined) {
                      {{ srlProfile()?.optimal_focus_duration_mins }} <span class="text-sm font-sans font-normal text-[var(--on-surface-variant)]">phút / phiên</span>
                    } @else {
                      <span>—</span>
                    }
                  </div>
                  <p class="text-[11px] text-[var(--on-surface-variant)] leading-relaxed">
                    Độ dài phiên giúp bạn duy trì tập trung ổn định nhất.
                  </p>
                </div>

                <!-- Metric 2: Độ lệch ước lượng -->
                <div class="bg-[var(--surface-container-low)] rounded-xl border border-[var(--outline-variant)] p-4 space-y-1.5">
                  <div class="flex items-center justify-between text-[var(--on-surface-variant)]">
                    <span class="text-xs font-medium">Độ lệch ước lượng</span>
                    <lucide-icon name="compass" [size]="14" class="text-[var(--primary)] shrink-0" aria-hidden="true"></lucide-icon>
                  </div>
                  <div class="text-2xl font-bold font-sans text-[var(--on-surface)] tabular-nums" data-testid="srl-estimation-bias">
                    @if (!isSrlColdStart() && srlProfile()?.estimation_bias_factor !== null && srlProfile()?.estimation_bias_factor !== undefined) {
                      {{ srlProfile()?.estimation_bias_factor | number: '1.2-2' }}x
                    } @else {
                      <span>—</span>
                    }
                  </div>
                  <p class="text-[11px] text-[var(--on-surface-variant)] leading-relaxed">
                    Tỷ lệ thời gian thực tế so với dự kiến ban đầu.
                  </p>
                </div>

                <!-- Metric 3: Khung giờ hiệu quả nhất -->
                <div class="bg-[var(--surface-container-low)] rounded-xl border border-[var(--outline-variant)] p-4 space-y-1.5">
                  <div class="flex items-center justify-between text-[var(--on-surface-variant)]">
                    <span class="text-xs font-medium">Khung giờ hiệu quả nhất</span>
                    <lucide-icon name="brain" [size]="14" class="text-[var(--primary)] shrink-0" aria-hidden="true"></lucide-icon>
                  </div>
                  <div class="text-base font-semibold text-[#1B1C1C] leading-snug" data-testid="srl-peak-slots">
                    @if (!isSrlColdStart()) {
                      {{ peakProductivityLabel() }}
                    } @else {
                      <span>—</span>
                    }
                  </div>
                  <p class="text-[11px] text-[#656464] leading-relaxed">
                    Thời điểm trong ngày bạn hoàn thành phiên học tốt nhất.
                  </p>
                </div>
              </div>

              <p class="text-xs text-[#656464] bg-emerald-50/50 border border-emerald-200/70 rounded-xl px-4 py-3 leading-relaxed">
                Hệ thống tự cập nhật các chỉ số này sau mỗi chu trình <strong>đặt mục tiêu</strong>, <strong>học với Pomodoro</strong> và <strong>đánh giá cuối phiên</strong>.
              </p>
            </section>

            <!-- Section 3: Ghi nhớ thói quen học -->
            <section
              id="learner-memory"
              role="tabpanel"
              aria-labelledby="profile-tab-memory"
              [hidden]="activeTab() !== 'memory'"
              class="space-y-5 rounded-2xl border border-[#EAE8E7] bg-white p-6 shadow-xs sm:p-7"
            >
              <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 border-b border-[#EAE8E7] pb-4">
                <div>
                  <h2 class="text-xl font-sans font-bold text-[#1B1C1C] tracking-tight">
                    Ghi nhớ thói quen học
                  </h2>
                  <p class="text-xs sm:text-sm text-[#656464] mt-1">
                    Các nhận định AI rút ra xuyên suốt quá trình học. Bạn có thể xác nhận hoặc bỏ qua từng mục.
                  </p>
                </div>

                <button
                  type="button"
                  (click)="reloadMemory()"
                  class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-medium border border-[#EAE8E7] bg-[#FBF9F8] hover:bg-neutral-100 transition-colors self-start sm:self-auto cursor-pointer"
                  title="Tải lại danh sách"
                >
                  <lucide-icon name="rotate-ccw" [size]="14" aria-hidden="true"></lucide-icon>
                  <span>Làm mới</span>
                </button>
              </div>

              <!-- Category Filter Pills -->
              <div class="flex flex-wrap items-center gap-1.5">
                @for (cat of memoryCategories; track cat.id) {
                  <button
                    type="button"
                    (click)="selectedCategory.set(cat.id)"
                    [attr.aria-pressed]="selectedCategory() === cat.id"
                    class="px-3 py-1 rounded-full text-xs transition-colors border cursor-pointer"
                    [ngClass]="{
                      'bg-[#246B4A] text-white border-[#246B4A] font-semibold': selectedCategory() === cat.id,
                      'bg-white text-[#656464] border-[#EAE8E7] hover:border-neutral-400': selectedCategory() !== cat.id
                    }"
                  >
                    {{ cat.label }}
                  </button>
                }
              </div>

              <!-- Memory List / Empty States -->
              @if (profileService.memoryLoading()) {
                <div class="py-10 flex flex-col items-center justify-center space-y-3 text-center">
                  <div class="w-6 h-6 border-2 border-neutral-300 border-t-[#246B4A] rounded-full animate-spin"></div>
                  <span class="text-xs text-[#656464]">Đang tải ghi nhận thói quen...</span>
                </div>
              } @else if (profileService.memoryError(); as error) {
                <div class="p-4 rounded-xl border border-rose-200 bg-rose-50/70 text-xs text-rose-800 flex items-center justify-between">
                  <span>{{ error }}</span>
                  <button
                    type="button"
                    (click)="reloadMemory()"
                    class="font-semibold underline ml-3 cursor-pointer"
                  >
                    Thử lại
                  </button>
                </div>
              } @else if (filteredMemories().length === 0) {
                <div class="py-10 px-6 rounded-xl border border-dashed border-[#EAE8E7] bg-[#FBF9F8] text-center space-y-2">
                  <div class="w-10 h-10 rounded-full bg-neutral-200/60 mx-auto flex items-center justify-center text-[#656464]">
                    <lucide-icon name="layers" [size]="18" aria-hidden="true"></lucide-icon>
                  </div>
                  @if (profileService.learnerMemory().length === 0) {
                    <h3 class="text-sm font-semibold text-[var(--on-surface)]">Chưa có ghi nhận nào</h3>
                    <p class="mx-auto max-w-md text-xs text-[var(--on-surface-variant)]">
                      Hệ thống tổng hợp thói quen sau khi bạn hoàn thành các phiên học.
                    </p>
                  } @else {
                    <h3 class="text-sm font-semibold text-[var(--on-surface)]">Chưa có ghi nhận trong nhóm này</h3>
                  }
                </div>
              } @else {
                <div class="divide-y divide-[var(--outline-variant)] rounded-xl border border-[var(--outline-variant)]">
                  @for (item of visibleMemories(); track item.id) {
                    <article class="grid items-start gap-3 px-4 py-4 lg:grid-cols-[minmax(0,1fr)_auto]">
                      <div class="min-w-0 space-y-2">
                        <h3 class="break-words font-sans text-sm font-semibold text-[var(--on-surface)]">
                          {{ memoryTitle(item.memory_key) }}
                        </h3>
                        <p class="text-xs text-[var(--on-surface-variant)]">
                          {{ memoryCategoryLabel(item.category) }} · {{ memoryOrigin(item.epistemic_level) }}
                        </p>
                        @if (memorySummary(item.value); as summary) {
                          <p class="line-clamp-2 break-words text-sm leading-relaxed text-[var(--on-surface)]">
                            {{ summary }}
                          </p>
                        }
                        <details class="text-xs text-[var(--on-surface-variant)]">
                          <summary class="w-fit cursor-pointer rounded-sm py-1 font-medium text-[var(--primary)] focus-visible:outline-2 focus-visible:outline-[var(--primary)]">
                            Xem chi tiết ghi nhận
                          </summary>
                          <p class="mt-1 tabular-nums">
                            Độ tin cậy {{ item.confidence * 100 | number: '1.0-0' }}% · {{ item.sample_size }} lượt ghi nhận
                          </p>
                          <code class="mt-2 block [overflow-wrap:anywhere]">{{ item.memory_key }}</code>
                          <pre class="mt-2 max-w-full whitespace-pre-wrap [overflow-wrap:anywhere]">{{ formatValue(item.value) }}</pre>
                        </details>
                      </div>

                      <div class="flex flex-wrap items-center gap-2 lg:justify-end">
                        <button
                          type="button"
                          (click)="onConfirmMemory(item.id)"
                          class="inline-flex min-h-9 items-center gap-1 rounded-lg border border-[var(--outline-variant)] px-3 text-xs font-medium text-[var(--primary)] hover:bg-[var(--surface-container-low)] focus-visible:outline-2 focus-visible:outline-[var(--primary)]"
                        >
                          <lucide-icon name="check" [size]="14" aria-hidden="true" />
                          <span>Xác nhận</span>
                        </button>
                        <button
                          type="button"
                          (click)="onRejectMemory(item.id)"
                          class="inline-flex min-h-9 items-center rounded-lg px-3 text-xs font-medium text-[var(--on-surface-variant)] hover:bg-[var(--surface-container-low)] focus-visible:outline-2 focus-visible:outline-[var(--primary)]"
                        >
                          Không chính xác
                        </button>
                      </div>
                    </article>
                  }

                  @if (memoryLastPage() > 0) {
                    <div class="flex flex-wrap items-center justify-between gap-2 px-4 py-2" role="group" aria-label="Phân trang ghi nhận thói quen">
                      <span class="text-xs tabular-nums text-[var(--on-surface-variant)]" aria-live="polite">
                        {{ memoryOffset() + 1 }}–{{ memoryOffset() + visibleMemories().length }} / {{ filteredMemories().length }}
                      </span>
                      <div class="flex gap-1">
                        <button type="button" class="min-h-9 rounded-md px-3 text-xs font-medium hover:bg-[var(--surface-container-low)] focus-visible:outline-2 focus-visible:outline-[var(--primary)] disabled:opacity-50" [disabled]="currentMemoryPage() === 0" (click)="memoryPage.set(currentMemoryPage() - 1)">
                          Trước
                        </button>
                        <button type="button" class="min-h-9 rounded-md px-3 text-xs font-medium hover:bg-[var(--surface-container-low)] focus-visible:outline-2 focus-visible:outline-[var(--primary)] disabled:opacity-50" [disabled]="currentMemoryPage() === memoryLastPage()" (click)="memoryPage.set(currentMemoryPage() + 1)">
                          Tiếp theo
                        </button>
                      </div>
                    </div>
                  }
                </div>
              }
            </section>

            <!-- Section 4: Đặt lại dữ liệu thói quen -->
            <section
              id="danger-reset"
              role="tabpanel"
              aria-labelledby="profile-tab-reset"
              [hidden]="activeTab() !== 'reset'"
              class="space-y-5 rounded-2xl border border-rose-200 bg-white p-6 shadow-xs sm:p-7"
            >
              <div class="border-b border-rose-100 pb-4">
                <h2 class="text-xl font-sans font-bold text-[#1B1C1C] tracking-tight">
                  Đặt lại dữ liệu thói quen
                </h2>
                <p class="text-xs sm:text-sm text-[#656464] mt-1">
                  Xóa toàn bộ ghi nhận thói quen học để AI học lại từ đầu. Lộ trình, nhiệm vụ và lịch sử phiên Pomodoro của bạn vẫn được giữ nguyên.
                </p>
              </div>

              <div class="flex justify-end">
                <button
                  type="button"
                  (click)="onRequestReset()"
                  class="inline-flex items-center gap-2 px-5 py-2.5 rounded-full text-xs font-semibold text-[var(--error)] border border-[var(--error)]/35 bg-[var(--error-soft)] hover:opacity-90 transition-colors cursor-pointer"
                >
                  <lucide-icon name="rotate-ccw" [size]="14" aria-hidden="true"></lucide-icon>
                  <span>Xóa dữ liệu thói quen</span>
                </button>
              </div>
            </section>
          </div>
        </div>
      </div>
    </div>
  `,
})
export class ProfilePageComponent implements OnInit, HasPendingChanges {
  readonly profileService = inject(ProfileService);
  private readonly fb = inject(FormBuilder);
  private readonly appToast = inject(AppToastService);
  private readonly confirmationService = inject(ConfirmationService, { optional: true });

  readonly profile = this.profileService.profile;
  readonly srlProfile = this.profileService.srlProfile;
  protected readonly profileTabs: readonly { id: ProfileTab; panelId: string; label: string }[] = [
    { id: 'personal', panelId: 'profile-panel-personal', label: 'Thông tin cá nhân & múi giờ' },
    { id: 'learning', panelId: 'profile-panel-learning', label: 'Thói quen học tập' },
    { id: 'memory', panelId: 'learner-memory', label: 'Ghi nhớ thói quen học' },
    { id: 'reset', panelId: 'danger-reset', label: 'Đặt lại dữ liệu thói quen' },
  ];
  protected readonly activeTab = signal<ProfileTab>('personal');
  private readonly tabButtons = viewChildren<ElementRef<HTMLButtonElement>>('profileTabButton');
  readonly isSrlColdStart = this.profileService.isSrlColdStart;
  readonly selectedCategory = signal<string>('ALL');

  readonly peakProductivityLabel = computed<string>(() => {
    const slots = this.srlProfile()?.peak_productivity_slots ?? [];
    if (slots.length === 0) {
      return 'Chưa xác định';
    }
    const slotLabels: Record<string, string> = {
      MORNING: 'Buổi sáng',
      AFTERNOON: 'Buổi chiều',
      EVENING: 'Buổi tối',
      NIGHT: 'Đêm khuya',
    };
    return slots.map((slot) => slotLabels[slot.toUpperCase()] ?? slot).join(', ');
  });

  readonly timezoneOptions: TimezoneOption[] = [
    { value: 'Asia/Ho_Chi_Minh', label: 'Asia/Ho_Chi_Minh (Việt Nam)', offset: 'GMT+07:00' },
    { value: 'Asia/Bangkok', label: 'Asia/Bangkok (Thái Lan)', offset: 'GMT+07:00' },
    { value: 'Asia/Singapore', label: 'Asia/Singapore', offset: 'GMT+08:00' },
    { value: 'Asia/Tokyo', label: 'Asia/Tokyo (Nhật Bản)', offset: 'GMT+09:00' },
    { value: 'Asia/Seoul', label: 'Asia/Seoul (Hàn Quốc)', offset: 'GMT+09:00' },
    { value: 'Asia/Shanghai', label: 'Asia/Shanghai (Trung Quốc)', offset: 'GMT+08:00' },
    { value: 'Asia/Hong_Kong', label: 'Asia/Hong_Kong', offset: 'GMT+08:00' },
    { value: 'Europe/London', label: 'Europe/London (Anh Quốc)', offset: 'GMT+00:00' },
    { value: 'Europe/Paris', label: 'Europe/Paris (Pháp)', offset: 'GMT+01:00' },
    { value: 'Europe/Berlin', label: 'Europe/Berlin (Đức)', offset: 'GMT+01:00' },
    { value: 'America/New_York', label: 'America/New_York (Miền Đông Mỹ)', offset: 'GMT-05:00' },
    { value: 'America/Chicago', label: 'America/Chicago (Miền Trung Mỹ)', offset: 'GMT-06:00' },
    { value: 'America/Los_Angeles', label: 'America/Los_Angeles (Thái Bình Dương)', offset: 'GMT-08:00' },
    { value: 'Australia/Sydney', label: 'Australia/Sydney (Úc)', offset: 'GMT+10:00' },
    { value: 'UTC', label: 'UTC (Giờ phối hợp quốc tế)', offset: 'GMT+00:00' },
  ];

  readonly memoryCategories = [
    { id: 'ALL', label: 'Tất cả' },
    { id: 'PROFILE', label: 'Hồ sơ' },
    { id: 'BEHAVIORAL', label: 'Hành vi' },
    { id: 'KNOWLEDGE', label: 'Kiến thức' },
    { id: 'INTERACTION', label: 'Tương tác' },
  ];

  readonly userInitials = computed<string>(() => {
    const name = this.profile()?.full_name?.trim() || '';
    if (!name) return 'FF';
    const parts = name.split(/\s+/);
    if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
    return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
  });

  readonly filteredMemories = computed<readonly LearnerMemoryResponseDTO[]>(() => {
    const list = this.profileService.learnerMemory();
    const cat = this.selectedCategory();
    if (cat === 'ALL') return list;
    return list.filter((item) => this.memoryCategory(item.category) === cat);
  });

  protected readonly memoryPageSize = 4;
  protected readonly memoryPage = linkedSignal({ source: this.selectedCategory, computation: () => 0 });
  protected readonly memoryLastPage = computed(() =>
    Math.floor(Math.max(0, this.filteredMemories().length - 1) / this.memoryPageSize),
  );
  protected readonly currentMemoryPage = computed(() => Math.min(this.memoryPage(), this.memoryLastPage()));
  protected readonly memoryOffset = computed(() => this.currentMemoryPage() * this.memoryPageSize);
  protected readonly visibleMemories = computed(() =>
    this.filteredMemories().slice(this.memoryOffset(), this.memoryOffset() + this.memoryPageSize),
  );

  profileForm: FormGroup = this.fb.group({
    full_name: ['', [Validators.required, Validators.minLength(2), Validators.maxLength(100)]],
    timezone: ['Asia/Ho_Chi_Minh', [Validators.required]],
  });

  async ngOnInit(): Promise<void> {
    await this.profileService.loadProfile();
    const current = this.profile();
    if (current) {
      this.profileForm.patchValue({
        full_name: current.full_name,
        timezone: current.timezone || 'Asia/Ho_Chi_Minh',
      });
      this.profileForm.markAsPristine();
    }
    void this.profileService.loadLearnerMemory();
  }

  protected onTabKeydown(event: KeyboardEvent, index: number): void {
    const count = this.profileTabs.length;
    let nextIndex: number;

    switch (event.key) {
      case 'ArrowDown':
        nextIndex = (index + 1) % count;
        break;
      case 'ArrowUp':
        nextIndex = (index + count - 1) % count;
        break;
      case 'Home':
        nextIndex = 0;
        break;
      case 'End':
        nextIndex = count - 1;
        break;
      default:
        return;
    }

    event.preventDefault();
    this.activeTab.set(this.profileTabs[nextIndex].id);
    this.tabButtons()[nextIndex]?.nativeElement.focus({ preventScroll: true });
  }

  hasPendingChanges(): boolean {
    return this.profileForm.dirty;
  }

  async onSaveProfile(): Promise<void> {
    if (this.profileForm.invalid) return;
    const { full_name, timezone } = this.profileForm.value;
    try {
      await this.profileService.updateProfile({
        full_name: full_name.trim(),
        timezone,
      });
      this.profileForm.markAsPristine();
      this.appToast.success(
        'Cập nhật thành công',
        'Thông tin hồ sơ và múi giờ đã được lưu trữ an toàn.',
        { life: 4000 },
      );
    } catch {
      this.appToast.error(
        'Lỗi cập nhật',
        'Không thể lưu hồ sơ. Vui lòng kiểm tra lại thông tin và kết nối.',
        { life: 5000 },
      );
    }
  }

  reloadMemory(): void {
    void this.profileService.loadLearnerMemory();
  }

  async onConfirmMemory(id: string): Promise<void> {
    try {
      await this.profileService.updateMemory(id, { action: 'confirm', value: null });
      this.appToast.success(
        'Đã xác nhận',
        'Nhận định học tập đã được xác nhận chính thức.',
        { life: 3000 },
      );
    } catch {
      this.appToast.error('Lỗi', 'Không thể xác nhận nhận định học tập.', { life: 4000 });
    }
  }

  async onRejectMemory(id: string): Promise<void> {
    try {
      await this.profileService.updateMemory(id, { action: 'reject', value: null });
      this.appToast.info(
        'Đã từ chối',
        'Nhận định này sẽ không được dùng để sắp xếp lịch học.',
        { life: 3000 },
      );
    } catch {
      this.appToast.error('Lỗi', 'Không thể từ chối nhận định học tập.', { life: 4000 });
    }
  }

  onRequestReset(): void {
    const runReset = (): void => {
      void this.executeReset();
    };

    if (this.confirmationService) {
      this.confirmationService.confirm({
        message: 'Bạn có chắc chắn muốn đặt lại hồ sơ về trạng thái ban đầu? Toàn bộ ghi nhớ thói quen và mức độ nắm vững kiến thức sẽ bị xóa bỏ.',
        header: 'Xác nhận đặt lại hồ sơ',
        acceptLabel: 'Xác nhận xóa',
        rejectLabel: 'Hủy',
        acceptButtonStyleClass: 'p-button-danger',
        accept: runReset,
      });
      return;
    }

    runReset();
  }

  private async executeReset(): Promise<void> {
    try {
      await this.profileService.resetLearnerMemory();
      this.appToast.success(
        'Đã hoàn tất',
        'Hồ sơ học tập đã được đưa về trạng thái ban đầu.',
        { life: 4000 },
      );
    } catch {
      this.appToast.error('Lỗi', 'Không thể đặt lại hồ sơ.', { life: 4000 });
    }
  }

  protected memoryTitle(key: string): string {
    const base = key.split(':goal:')[0];
    const prefix = base.split(':')[0];
    if (Object.hasOwn(MEMORY_TITLES, base)) return MEMORY_TITLES[base];
    if (Object.hasOwn(MEMORY_TITLES, prefix)) return MEMORY_TITLES[prefix];
    return 'Ghi nhận thói quen học';
  }

  private memoryCategory(category: string): string {
    const normalized = category.toUpperCase();
    return Object.hasOwn(MEMORY_CATEGORY_ALIASES, normalized)
      ? MEMORY_CATEGORY_ALIASES[normalized]
      : normalized;
  }

  protected memoryCategoryLabel(category: string): string {
    const id = this.memoryCategory(category);
    return this.memoryCategories.find((item) => item.id === id)?.label ?? 'Ghi nhận học tập';
  }

  protected memoryOrigin(level: string): string {
    return Object.hasOwn(MEMORY_ORIGINS, level) ? MEMORY_ORIGINS[level] : 'Nguồn chưa xác định';
  }

  protected memorySummary(value: unknown): string {
    if (typeof value === 'string') return value.trim();
    if (value === null || typeof value !== 'object') return '';
    if ('summary' in value && typeof value.summary === 'string') return value.summary.trim();
    if ('capacity_minutes' in value && typeof value.capacity_minutes === 'number') {
      return `${value.capacity_minutes} phút mỗi phiên`;
    }
    return '';
  }

  protected formatValue(value: unknown): string {
    if (value === null || value === undefined) return 'Chưa có dữ liệu chi tiết';
    if (typeof value === 'object') {
      try {
        return JSON.stringify(value, null, 2);
      } catch {
        return String(value);
      }
    }
    return String(value);
  }
}
