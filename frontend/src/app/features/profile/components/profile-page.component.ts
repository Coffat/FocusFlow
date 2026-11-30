import {
  Component,
  ChangeDetectionStrategy,
  inject,
  signal,
  computed,
  OnInit,
} from '@angular/core';
import { CommonModule, DatePipe, DecimalPipe } from '@angular/common';
import { FormBuilder, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import {
  LucideAngularModule,
  LUCIDE_ICONS,
  LucideIconProvider,
  User,
  Check,
  Lock,
  Shield,
  RotateCcw,
  Sparkles,
  Clock,
  Brain,
  Compass,
  Filter,
  CheckCircle2,
  XCircle,
  AlertTriangle,
  Layers,
  ArrowRight,
  ChevronDown,
  Target,
} from 'lucide-angular';
import { ConfirmationService } from 'primeng/api';
import { AppToastService } from '../../../core/services/app-toast.service';
import { HasPendingChanges } from '../../../core/guards/pending-changes.guard';
import { ProfileService } from '../services/profile.service';
import type { LearnerMemoryResponseDTO } from '../models/profile.model';

interface TimezoneOption {
  value: string;
  label: string;
  offset: string;
}

interface MemoryCategoryFilter {
  readonly id: 'ALL' | 'PREFERENCE' | 'BEHAVIOR' | 'KNOWLEDGE' | 'INTERACTION';
  readonly label: string;
}

export interface GoalClarificationPresentation {
  readonly kind: 'GOAL_CLARIFICATION';
  readonly summary: string;
  readonly questionText: string | null;
}

export interface ProveModePresentation {
  readonly kind: 'PROVE_MODE';
  readonly score: number | null;
  readonly confidencePct: number | null;
  readonly calibrationError: number | null;
  readonly requiredConcepts: readonly string[];
  readonly correctiveAction: string | null;
  readonly summary: string | null;
}

export interface ConceptMasteryPresentation {
  readonly kind: 'CONCEPT_MASTERY';
  readonly conceptName: string;
  readonly masteryPct: number | null;
  readonly confidencePct: number | null;
  readonly masteryLevel: 'MASTERED' | 'DEVELOPING' | 'NEEDS_WORK' | null;
  readonly masteryStatusLabel: string | null;
  readonly overconfidenceGap: number | null;
  readonly summary: string | null;
}

export interface WeeklyReviewPresentation {
  readonly kind: 'WEEKLY_REVIEW';
  readonly periodEndLabel: string | null;
  readonly completedMinutes: number | null;
  readonly completedDurationLabel: string | null;
  readonly adherenceRatePct: number | null;
  readonly summary: string | null;
  readonly bottleneck: string | null;
  readonly actionRecommendations: readonly string[];
}

export interface GenericMemoryRow {
  readonly label: string;
  readonly value: string;
}

export interface GenericMemoryPresentation {
  readonly kind: 'GENERIC';
  readonly summary: string | null;
  readonly rows: readonly GenericMemoryRow[];
}

export type MemoryPresentation =
  | GoalClarificationPresentation
  | ProveModePresentation
  | ConceptMasteryPresentation
  | WeeklyReviewPresentation
  | GenericMemoryPresentation;

export interface MemoryCardViewModel {
  readonly item: LearnerMemoryResponseDTO;
  readonly title: string;
  readonly categoryLabel: string;
  readonly epistemicLabel: string;
  readonly statusLabel: string;
  readonly presentation: MemoryPresentation;
  readonly updatedAtLabel: string | null;
  readonly hasExpandableText: boolean;
  readonly showConfirmAction: boolean;
  readonly showRejectAction: boolean;
}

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
  ],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        User,
        Check,
        Lock,
        Shield,
        RotateCcw,
        Sparkles,
        Clock,
        Brain,
        Compass,
        Filter,
        CheckCircle2,
        XCircle,
        AlertTriangle,
        Layers,
        ArrowRight,
        ChevronDown,
        Target,
      }),
    },
  ],
  template: `
    <div class="min-h-screen bg-[#FBF9F8] text-[#1B1C1C] py-8 px-4 sm:px-6 lg:px-8">
      <div class="max-w-7xl mx-auto space-y-8">
        <!-- Top Editorial Header -->
        <header class="border-b border-[#EAE8E7] pb-6">
          <div class="flex flex-col md:flex-row md:items-end justify-between gap-4">
            <div>
              <span class="text-[11px] font-semibold tracking-widest uppercase text-[#246B4A] font-mono">
                Hệ Thống Nhận Thức & Danh Tính Cá Nhân
              </span>
              <h1 class="text-3xl sm:text-4xl font-serif font-bold text-[#1B1C1C] tracking-tight mt-1">
                Hồ Sơ Người Học
              </h1>
              <p class="text-sm text-[#656464] mt-1.5 max-w-2xl font-sans">
                Định danh tài khoản, quy chuẩn múi giờ IANA và hệ thống nhận thức Zimmerman SRL giúp mô hình AI thấu hiểu phong cách học tập của bạn.
              </p>
            </div>
            <div
              data-testid="srl-state-badge"
              class="flex items-center gap-2 text-xs font-mono text-[#656464] bg-white border border-[#EAE8E7] px-3 py-1.5 rounded-full shadow-2xs self-start md:self-auto"
            >
              <span
                class="w-2 h-2 rounded-full"
                [ngClass]="isSrlColdStart() ? 'bg-amber-500' : 'bg-[#246B4A] animate-pulse'"
              ></span>
              <span>{{ isSrlColdStart() ? 'SRL: Chưa đủ dữ liệu' : 'SRL: Đang thích ứng' }}</span>
            </div>
          </div>
        </header>

        <!-- 2-Column Master-Detail Layout -->
        <div class="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
          <!-- Left Column (lg:col-span-4): Identity Card & Sticky Index -->
          <aside class="lg:col-span-4 space-y-6 lg:sticky lg:top-24">
            <!-- Identity Hero Card -->
            <div class="bg-white rounded-xl border border-[#EAE8E7] p-6 shadow-2xs space-y-6">
              <div class="flex flex-col items-center text-center">
                <!-- Monogram Avatar -->
                <div class="w-[72px] h-[72px] rounded-full bg-[#246B4A]/10 text-[#246B4A] border border-[#246B4A]/25 font-bold text-2xl flex items-center justify-center font-serif shadow-2xs">
                  {{ userInitials() }}
                </div>

                <!-- Full Name & Badges -->
                <h2 class="text-xl font-bold font-serif text-[#1B1C1C] tracking-tight mt-3">
                  {{ profile()?.full_name || 'Đang tải...' }}
                </h2>

                <!-- Email with verified check -->
                <div class="flex items-center gap-1.5 text-xs text-[#656464] mt-1 font-mono">
                  <span>{{ profile()?.email || '' }}</span>
                  <span class="inline-flex items-center text-[#246B4A]" title="Email đã xác thực">
                    <lucide-icon name="check-circle-2" [size]="13" class="shrink-0"></lucide-icon>
                  </span>
                </div>

                <!-- Tier & Role Pills -->
                <div class="flex items-center gap-2 mt-3">
                  <span
                    class="px-2.5 py-0.5 rounded-full text-[11px] font-mono font-bold tracking-wide uppercase border"
                    [ngClass]="{
                      'bg-emerald-50 text-[#246B4A] border-emerald-200': profile()?.tier === 'PRO' || profile()?.tier === 'PREMIUM',
                      'bg-neutral-100 text-[#555555] border-neutral-200': profile()?.tier !== 'PRO' && profile()?.tier !== 'PREMIUM'
                    }"
                  >
                    Gói {{ profile()?.tier || 'FREE' }}
                  </span>
                  <span class="px-2.5 py-0.5 rounded-full text-[11px] font-mono font-medium tracking-wide uppercase bg-neutral-50 text-[#656464] border border-[#EAE8E7]">
                    Vai trò: {{ profile()?.role || 'user' }}
                  </span>
                </div>
              </div>

              <!-- Metadata Divider -->
              <div class="border-t border-[#EAE8E7] pt-4 space-y-2.5 text-xs">
                <div class="flex justify-between items-center text-[#656464]">
                  <span>Múi giờ quy chuẩn:</span>
                  <span class="font-mono text-[#1B1C1C] font-medium">{{ profile()?.timezone || 'Asia/Ho_Chi_Minh' }}</span>
                </div>
                <div class="flex justify-between items-center text-[#656464]">
                  <span>Ngày khởi tạo:</span>
                  <span class="font-mono text-[#1B1C1C]">{{ profile()?.created_at | date: 'dd/MM/yyyy' }}</span>
                </div>
              </div>
            </div>

            <!-- Sticky Section Navigation Index -->
            <nav class="bg-white rounded-xl border border-[#EAE8E7] p-5 shadow-2xs space-y-2" aria-label="Chỉ mục hồ sơ">
              <span class="text-[11px] font-mono uppercase tracking-widest text-[#656464] font-semibold block mb-3">
                Chỉ mục điều hướng
              </span>
              <ul class="space-y-1 text-sm font-medium">
                <li>
                  <a
                    href="#personal-info"
                    (click)="scrollToSection($event, 'personal-info')"
                    class="flex items-center gap-2 px-3 py-2 rounded-lg text-[#1B1C1C] hover:bg-[#FBF9F8] hover:text-[#246B4A] transition-colors"
                  >
                    <span class="font-mono text-xs text-[#246B4A]">01</span>
                    <span>Thông tin cá nhân & Múi giờ</span>
                  </a>
                </li>
                <li>
                  <a
                    href="#srl-insights"
                    (click)="scrollToSection($event, 'srl-insights')"
                    class="flex items-center gap-2 px-3 py-2 rounded-lg text-[#1B1C1C] hover:bg-[#FBF9F8] hover:text-[#246B4A] transition-colors"
                  >
                    <span class="font-mono text-xs text-[#246B4A]">02</span>
                    <span>Thói quen học tập Zimmerman SRL</span>
                  </a>
                </li>
                <li>
                  <a
                    href="#learner-memory"
                    (click)="scrollToSection($event, 'learner-memory')"
                    class="flex items-center gap-2 px-3 py-2 rounded-lg text-[#1B1C1C] hover:bg-[#FBF9F8] hover:text-[#246B4A] transition-colors"
                  >
                    <span class="font-mono text-xs text-[#246B4A]">03</span>
                    <span>Bộ nhớ Learner Memory (4×3)</span>
                  </a>
                </li>
                <li>
                  <a
                    href="#danger-reset"
                    (click)="scrollToSection($event, 'danger-reset')"
                    class="flex items-center gap-2 px-3 py-2 rounded-lg text-[#BA1A1A] hover:bg-rose-50 transition-colors"
                  >
                    <span class="font-mono text-xs text-[#BA1A1A]">04</span>
                    <span>Đặt lại Cold Start</span>
                  </a>
                </li>
              </ul>
            </nav>
          </aside>

          <!-- Right Column (lg:col-span-8): Content Sections -->
          <main class="lg:col-span-8 space-y-8">
            <!-- Section 1: Thông tin cá nhân & Múi giờ -->
            <section id="personal-info" class="bg-white rounded-xl border border-[#EAE8E7] p-6 sm:p-8 shadow-2xs space-y-6 scroll-mt-24">
              <div class="border-b border-[#EAE8E7] pb-4">
                <span class="text-[11px] font-mono uppercase tracking-widest text-[#246B4A] font-semibold">
                  Mục 01 / Cấu hình danh tính
                </span>
                <h3 class="text-xl sm:text-2xl font-serif font-bold text-[#1B1C1C] tracking-tight mt-1">
                  Thông tin cơ bản & Quy chuẩn thời gian
                </h3>
                <p class="text-xs sm:text-sm text-[#656464] mt-1">
                  Múi giờ IANA được dùng làm mốc quy chiếu tính toán khung giờ học tập và quét nhiệm vụ quá hạn (FR-AUTH-003).
                </p>
              </div>

              <form [formGroup]="profileForm" (ngSubmit)="onSaveProfile()" class="space-y-5">
                <!-- Full Name Field -->
                <div>
                  <label for="full_name" class="block text-xs font-semibold uppercase tracking-wider text-[#1B1C1C] font-mono mb-1.5">
                    Họ và tên người học
                  </label>
                  <input
                    id="full_name"
                    type="text"
                    formControlName="full_name"
                    class="w-full px-3.5 py-2.5 rounded-lg border border-[#EAE8E7] bg-white text-sm text-[#1B1C1C] focus:outline-none focus:border-[#111111] transition-colors"
                    placeholder="Nhập họ và tên đầy đủ..."
                  />
                  @if (profileForm.get('full_name')?.invalid && profileForm.get('full_name')?.touched) {
                    <p class="text-xs text-[#BA1A1A] mt-1.5 flex items-center gap-1">
                      <lucide-icon name="alert-triangle" [size]="12"></lucide-icon>
                      <span>Họ và tên phải có độ dài từ 2 đến 100 ký tự.</span>
                    </p>
                  }
                </div>

                <!-- Timezone Field -->
                <div>
                  <label for="timezone" class="block text-xs font-semibold uppercase tracking-wider text-[#1B1C1C] font-mono mb-1.5">
                    Múi giờ IANA (Chuẩn quốc tế)
                  </label>
                  <div class="relative">
                    <select
                      id="timezone"
                      formControlName="timezone"
                      class="w-full appearance-none px-3.5 py-2.5 pr-10 rounded-lg border border-[#EAE8E7] bg-white text-sm text-[#1B1C1C] font-mono focus:outline-none focus:border-[#111111] transition-colors"
                    >
                      @for (tz of timezoneOptions; track tz.value) {
                        <option [value]="tz.value">
                          {{ tz.label }} ({{ tz.offset }})
                        </option>
                      }
                    </select>
                    <div class="pointer-events-none absolute inset-y-0 right-0 flex items-center px-3 text-[#656464]">
                      <lucide-icon name="clock" [size]="14"></lucide-icon>
                    </div>
                  </div>
                  <p class="text-[11px] text-[#656464] mt-1.5">
                    Tất cả các cảnh báo quá hạn và slot học trong tuần được căn chỉnh chính xác theo múi giờ này.
                  </p>
                </div>

                <!-- Readonly Email Field -->
                <div>
                  <label class="block text-xs font-semibold uppercase tracking-wider text-[#656464] font-mono mb-1.5">
                    Địa chỉ Email (Định danh đăng nhập)
                  </label>
                  <div class="relative">
                    <input
                      type="email"
                      [value]="profile()?.email || ''"
                      readonly
                      class="w-full px-3.5 py-2.5 pl-9 rounded-lg border border-[#EAE8E7] bg-[#F5F3F3] text-sm text-[#656464] font-mono cursor-not-allowed select-all"
                    />
                    <div class="pointer-events-none absolute inset-y-0 left-0 flex items-center pl-3 text-[#656464]">
                      <lucide-icon name="lock" [size]="13"></lucide-icon>
                    </div>
                  </div>
                  <span class="text-[11px] text-[#656464] mt-1 block">
                    Không thể thay đổi vì lý do an toàn phiên làm việc và xác thực JWT.
                  </span>
                </div>

                <!-- Action Bar -->
                <div class="pt-3 flex items-center justify-end gap-3 border-t border-[#EAE8E7]">
                  <button
                    type="submit"
                    [disabled]="profileForm.invalid || profileForm.pristine || profileService.profileSaving()"
                    class="inline-flex items-center gap-2 px-5 py-2.5 rounded-full text-xs font-semibold text-white bg-[#246B4A] hover:bg-[#1B5338] transition-colors disabled:opacity-40 disabled:cursor-not-allowed shadow-2xs"
                  >
                    @if (profileService.profileSaving()) {
                      <div class="w-3.5 h-3.5 border-2 border-white/30 border-t-white rounded-full animate-spin"></div>
                      <span>Đang lưu thay đổi...</span>
                    } @else {
                      <lucide-icon name="check" [size]="13"></lucide-icon>
                      <span>Lưu thay đổi hồ sơ</span>
                    }
                  </button>
                </div>
              </form>
            </section>

            <!-- Section 2: Nhận thức Người học Zimmerman SRL -->
            <section id="srl-insights" class="bg-white rounded-xl border border-[#EAE8E7] p-6 sm:p-8 shadow-2xs space-y-6 scroll-mt-24">
              <div class="border-b border-[#EAE8E7] pb-4">
                <span class="text-[11px] font-mono uppercase tracking-widest text-[#246B4A] font-semibold">
                  Mục 02 / Mô hình học tập tự điều chỉnh
                </span>
                <h3 class="text-xl sm:text-2xl font-serif font-bold text-[#1B1C1C] tracking-tight mt-1">
                  Hồ sơ Thói quen Học tập Zimmerman SRL
                </h3>
                <p class="text-xs sm:text-sm text-[#656464] mt-1">
                  Các chỉ số thực chứng theo mô hình 3 pha Zimmerman được tổng hợp qua lịch sử phiên Pomodoro (FR-PROFILE-001).
                </p>
              </div>

              @if (isSrlColdStart()) {
                <div
                  data-testid="srl-insufficient-data-banner"
                  class="p-4 rounded-xl bg-amber-50/80 border border-amber-200 text-xs text-amber-900 flex items-start gap-3"
                >
                  <lucide-icon name="alert-triangle" [size]="16" class="text-amber-700 shrink-0 mt-0.5"></lucide-icon>
                  <p class="leading-relaxed">
                    Chưa đủ dữ liệu học tập ({{ srlProfile()?.total_completed_sessions ?? 0 }}/{{ srlProfile()?.min_sessions_required ?? 3 }} phiên hoàn thành). Hãy hoàn thành thêm phiên học để hệ thống tính toán chỉ số cá nhân hóa.
                  </p>
                </div>
              }

              <!-- 3 Metrics Grid -->
              <div class="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <!-- Metric 1: Thời lượng học tối ưu -->
                <div class="bg-[#FBF9F8] rounded-xl border border-[#EAE8E7] p-4 space-y-2">
                  <div class="flex items-center justify-between text-[#656464]">
                    <span class="text-[11px] font-mono font-semibold uppercase tracking-wider">Thời lượng tối ưu</span>
                    <lucide-icon name="clock" [size]="14" class="text-[#246B4A]"></lucide-icon>
                  </div>
                  <div class="text-2xl font-bold font-serif text-[#1B1C1C]" data-testid="srl-optimal-focus">
                    @if (!isSrlColdStart() && srlProfile()?.optimal_focus_duration_mins !== null && srlProfile()?.optimal_focus_duration_mins !== undefined) {
                      {{ srlProfile()?.optimal_focus_duration_mins }} <span class="text-sm font-sans font-normal text-[#656464]">phút / phiên</span>
                    } @else {
                      <span>—</span>
                    }
                  </div>
                  <p class="text-[11px] text-[#656464] leading-relaxed">
                    Khung thời gian tập trung cao độ đạt hiệu quả hấp thụ kiến thức tốt nhất.
                  </p>
                </div>

                <!-- Metric 2: Thiên kiến hoàn thành kế hoạch -->
                <div class="bg-[#FBF9F8] rounded-xl border border-[#EAE8E7] p-4 space-y-2">
                  <div class="flex items-center justify-between text-[#656464]">
                    <span class="text-[11px] font-mono font-semibold uppercase tracking-wider">Thiên kiến hoàn thành</span>
                    <lucide-icon name="compass" [size]="14" class="text-[#246B4A]"></lucide-icon>
                  </div>
                  <div class="text-2xl font-bold font-serif text-[#1B1C1C]" data-testid="srl-estimation-bias">
                    @if (!isSrlColdStart() && srlProfile()?.estimation_bias_factor !== null && srlProfile()?.estimation_bias_factor !== undefined) {
                      {{ srlProfile()?.estimation_bias_factor | number: '1.2-2' }}x
                    } @else {
                      <span>—</span>
                    }
                  </div>
                  <p class="text-[11px] text-[#656464] leading-relaxed">
                    Hệ số hiệu chỉnh tốc độ thực tế so với dự toán ban đầu của kế hoạch.
                  </p>
                </div>

                <!-- Metric 3: Khung giờ hiệu suất cao -->
                <div class="bg-[#FBF9F8] rounded-xl border border-[#EAE8E7] p-4 space-y-2">
                  <div class="flex items-center justify-between text-[#656464]">
                    <span class="text-[11px] font-mono font-semibold uppercase tracking-wider">Khung giờ hiệu suất cao</span>
                    <lucide-icon name="brain" [size]="14" class="text-[#246B4A]"></lucide-icon>
                  </div>
                  <div class="text-base font-bold font-serif text-[#1B1C1C] leading-snug" data-testid="srl-peak-slots">
                    @if (!isSrlColdStart()) {
                      {{ peakProductivityLabel() }}
                    } @else {
                      <span>—</span>
                    }
                  </div>
                  <p class="text-[11px] text-[#656464] leading-relaxed">
                    Khung giờ trong ngày bạn duy trì độ tập trung và tỷ lệ hoàn thành phiên học tốt nhất.
                  </p>
                </div>
              </div>

              <div class="p-4 rounded-xl bg-emerald-50/60 border border-emerald-200/70 text-xs text-neutral-700 space-y-1">
                <span class="font-semibold text-[#246B4A] block">Ghi chú về vòng lặp SRL 3 Pha:</span>
                <p class="text-[11px] leading-relaxed text-neutral-600">
                  Chu trình <strong>Forethought (Đặt mục tiêu)</strong> &rarr; <strong>Performance (Tập trung với Pomodoro)</strong> &rarr; <strong>Self-Reflection (Đánh giá sau phiên)</strong> được tự động tích lũy và cập nhật liên tục vào hồ sơ học viên.
                </p>
              </div>
            </section>

            <!-- Section 3: Bộ nhớ Cấu trúc hóa 4×3 -->
            <section id="learner-memory" class="bg-white rounded-xl border border-[#EAE8E7] p-6 sm:p-8 shadow-2xs space-y-6 scroll-mt-24">
              <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 border-b border-[#EAE8E7] pb-4">
                <div>
                  <span class="text-[11px] font-mono uppercase tracking-widest text-[#246B4A] font-semibold">
                    Mục 03 / Bộ nhớ nhận thức 4×3
                  </span>
                  <h3 class="text-xl sm:text-2xl font-serif font-bold text-[#1B1C1C] tracking-tight mt-1">
                    Bộ nhớ Học tập Cấu trúc hóa (Learner Memory)
                  </h3>
                  <p class="text-xs sm:text-sm text-[#656464] mt-1">
                    Duy trì độc lập xuyên suốt nhiều Roadmap. Bạn có toàn quyền xác nhận hoặc từ chối các suy luận tự động của AI.
                  </p>
                </div>

                <button
                  type="button"
                  (click)="reloadMemory()"
                  class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-mono border border-[#EAE8E7] bg-[#FBF9F8] hover:bg-neutral-100 transition-colors self-start sm:self-auto cursor-pointer"
                  title="Tải lại danh sách"
                >
                  <lucide-icon name="rotate-ccw" [size]="12"></lucide-icon>
                  <span>Làm mới</span>
                </button>
              </div>

              <!-- Category Filter Pills -->
              <div class="flex flex-wrap items-center gap-1.5" role="group" aria-label="Lọc danh mục bộ nhớ học tập">
                @for (cat of memoryCategories; track cat.id) {
                  <button
                    type="button"
                    [attr.data-testid]="'memory-filter-' + cat.id.toLowerCase()"
                    [attr.aria-pressed]="selectedCategory() === cat.id"
                    (click)="selectedCategory.set(cat.id)"
                    class="px-3 py-1 rounded-full text-xs font-medium transition-colors border cursor-pointer"
                    [ngClass]="{
                      'bg-[#246B4A] text-white border-[#246B4A] font-semibold': selectedCategory() === cat.id,
                      'bg-white dark:bg-neutral-900 text-[#656464] dark:text-neutral-300 border-[#EAE8E7] dark:border-neutral-700 hover:border-neutral-400': selectedCategory() !== cat.id
                    }"
                  >
                    {{ cat.label }}
                  </button>
                }
              </div>

              <!-- Memory List / Empty States -->
              @if (profileService.memoryLoading()) {
                <div class="py-12 flex flex-col items-center justify-center space-y-3 text-center">
                  <div class="w-6 h-6 border-2 border-neutral-300 border-t-[#246B4A] rounded-full animate-spin"></div>
                  <span class="text-xs text-[#656464] font-mono">Đang truy xuất Learner Memory...</span>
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
              } @else if (memoryViewModels().length === 0) {
                <div class="py-12 px-6 rounded-xl border border-dashed border-[#EAE8E7] bg-[#FBF9F8] dark:bg-neutral-900/50 dark:border-neutral-800 text-center space-y-2">
                  <div class="w-10 h-10 rounded-full bg-neutral-200/60 mx-auto flex items-center justify-center text-[#656464]">
                    <lucide-icon name="layers" [size]="18"></lucide-icon>
                  </div>
                  <h4 class="text-sm font-semibold font-serif text-[#1B1C1C] dark:text-neutral-100">Chưa có bản ghi ký ức nào</h4>
                  <p class="text-xs text-[#656464] dark:text-neutral-400 max-w-md mx-auto">
                    Hệ thống sẽ tự động tổng hợp thói quen và kỹ năng sau khi bạn hoàn thành các phiên học Pomodoro hoặc xác nhận trực tiếp.
                  </p>
                </div>
              } @else {
                <div class="space-y-4">
                  @for (vm of memoryViewModels(); track vm.item.id) {
                    <article
                      data-testid="memory-card"
                      [attr.data-memory-id]="vm.item.id"
                      class="p-4 sm:p-5 rounded-xl border border-[#EAE8E7] dark:border-neutral-800 bg-[#FBF9F8] dark:bg-neutral-900/70 hover:bg-white dark:hover:bg-neutral-900 transition-colors space-y-3.5"
                    >
                      <!-- Header: Vietnamese Title + Badges + Confidence -->
                      <div class="flex flex-col sm:flex-row sm:items-start justify-between gap-3">
                        <div class="space-y-2 min-w-0">
                          <h4
                            data-testid="memory-card-title"
                            class="text-sm sm:text-base font-serif font-bold text-[#1B1C1C] dark:text-neutral-100 leading-snug break-words"
                          >
                            {{ vm.title }}
                          </h4>
                          <div class="flex items-center gap-1.5 flex-wrap">
                            <span
                              data-testid="memory-category-badge"
                              class="px-2 py-0.5 rounded-full text-[11px] font-medium bg-neutral-200/70 dark:bg-neutral-800 text-[#1B1C1C] dark:text-neutral-200"
                            >
                              {{ vm.categoryLabel }}
                            </span>
                            <span
                              data-testid="memory-epistemic-badge"
                              class="px-2 py-0.5 rounded-full text-[11px] font-medium border"
                              [ngClass]="{
                                'bg-emerald-50 text-[#246B4A] border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-emerald-800': vm.item.epistemic_level.toUpperCase() === 'EXPLICIT',
                                'bg-blue-50 text-blue-700 border-blue-200 dark:bg-blue-950/40 dark:text-blue-300 dark:border-blue-800': vm.item.epistemic_level.toUpperCase() === 'OBSERVED',
                                'bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/40 dark:text-amber-300 dark:border-amber-800': vm.item.epistemic_level.toUpperCase() === 'INFERRED'
                              }"
                            >
                              {{ vm.epistemicLabel }}
                            </span>
                            <span
                              data-testid="memory-status-badge"
                              class="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-medium border"
                              [ngClass]="{
                                'bg-emerald-50/80 text-[#246B4A] border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-emerald-800': vm.item.status.toUpperCase() === 'CONFIRMED',
                                'bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/40 dark:text-amber-300 dark:border-amber-800': vm.item.status.toUpperCase() === 'PENDING',
                                'bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-950/40 dark:text-rose-300 dark:border-rose-800': vm.item.status.toUpperCase() === 'REJECTED'
                              }"
                            >
                              @switch (vm.item.status.toUpperCase()) {
                                @case ('CONFIRMED') {
                                  <lucide-icon name="check-circle-2" [size]="11" class="shrink-0"></lucide-icon>
                                }
                                @case ('REJECTED') {
                                  <lucide-icon name="x-circle" [size]="11" class="shrink-0"></lucide-icon>
                                }
                                @default {
                                  <lucide-icon name="clock" [size]="11" class="shrink-0"></lucide-icon>
                                }
                              }
                              <span>{{ vm.statusLabel }}</span>
                            </span>
                          </div>
                        </div>

                        <!-- Confidence Bar -->
                        <div class="flex items-center gap-2 text-xs font-mono text-[#656464] dark:text-neutral-400 shrink-0">
                          <span>Độ tin cậy:</span>
                          <div class="w-16 h-1.5 rounded-full bg-neutral-200 dark:bg-neutral-700 overflow-hidden">
                            <div
                              class="h-full bg-[#246B4A]"
                              [style.width.%]="vm.item.confidence * 100"
                            ></div>
                          </div>
                          <span class="font-bold text-[#1B1C1C] dark:text-neutral-100">{{ vm.item.confidence * 100 | number: '1.0-0' }}%</span>
                        </div>
                      </div>

                      <!-- Structured Human-Readable Body -->
                      <div
                        data-testid="memory-card-body"
                        class="bg-white dark:bg-neutral-950/60 p-3.5 rounded-lg border border-[#EAE8E7] dark:border-neutral-800 space-y-3"
                      >
                        @switch (vm.presentation.kind) {
                          @case ('GOAL_CLARIFICATION') {
                            @if (vm.presentation.summary) {
                              <p
                                data-testid="memory-goal-summary"
                                class="text-sm font-medium text-[#1B1C1C] dark:text-neutral-100 leading-relaxed"
                                [class.line-clamp-3]="isLongText(vm.presentation.summary) && !isExpanded(vm.item.id)"
                              >
                                {{ vm.presentation.summary }}
                              </p>
                            }
                            @if (vm.presentation.questionText) {
                              <p
                                data-testid="memory-goal-question"
                                class="text-xs text-[#656464] dark:text-neutral-400 leading-relaxed border-t border-[#EAE8E7]/80 dark:border-neutral-800 pt-2"
                                [class.line-clamp-3]="isLongText(vm.presentation.questionText) && !isExpanded(vm.item.id)"
                              >
                                <span class="font-medium text-[#656464] dark:text-neutral-300">Câu hỏi làm rõ:</span>
                                {{ vm.presentation.questionText }}
                              </p>
                            }
                          }

                          @case ('PROVE_MODE') {
                            @if (
                              vm.presentation.score !== null ||
                              vm.presentation.confidencePct !== null ||
                              vm.presentation.calibrationError !== null
                            ) {
                              <div data-testid="memory-prove-metrics" class="flex flex-wrap items-center gap-2">
                                @if (vm.presentation.score !== null) {
                                  <span
                                    class="inline-flex items-center px-2.5 py-1 rounded-full text-xs font-semibold border"
                                    [ngClass]="{
                                      'bg-emerald-50 text-[#246B4A] border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-emerald-800': vm.presentation.score >= 70,
                                      'bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/40 dark:text-amber-300 dark:border-amber-800': vm.presentation.score < 70
                                    }"
                                  >
                                    Điểm: {{ vm.presentation.score | number: '1.0-0' }}/100
                                  </span>
                                }
                                @if (vm.presentation.confidencePct !== null) {
                                  <span class="inline-flex items-center px-2.5 py-1 rounded-full text-xs font-medium bg-neutral-100 dark:bg-neutral-800 text-[#1B1C1C] dark:text-neutral-200 border border-[#EAE8E7] dark:border-neutral-700">
                                    Tự tin: {{ vm.presentation.confidencePct | number: '1.0-0' }}%
                                  </span>
                                }
                                @if (vm.presentation.calibrationError !== null) {
                                  <span class="inline-flex items-center px-2.5 py-1 rounded-full text-xs font-medium bg-neutral-100 dark:bg-neutral-800 text-[#656464] dark:text-neutral-300 border border-[#EAE8E7] dark:border-neutral-700">
                                    Độ lệch: {{ formatCalibrationError(vm.presentation.calibrationError) }}
                                  </span>
                                }
                              </div>
                            }

                            @if (vm.presentation.requiredConcepts.length > 0) {
                              <div class="space-y-1.5">
                                <span class="block text-[11px] font-medium text-[#656464] dark:text-neutral-400">
                                  Khái niệm liên quan
                                </span>
                                <div data-testid="memory-prove-concepts" class="flex flex-wrap gap-1.5">
                                  @for (concept of vm.presentation.requiredConcepts; track concept) {
                                    <span class="px-2.5 py-0.5 rounded-md text-xs font-medium bg-[#FBF9F8] dark:bg-neutral-900 text-[#1B1C1C] dark:text-neutral-200 border border-[#EAE8E7] dark:border-neutral-700">
                                      {{ concept }}
                                    </span>
                                  }
                                </div>
                              </div>
                            }

                            @if (vm.presentation.correctiveAction) {
                              <div
                                data-testid="memory-prove-corrective-action"
                                class="rounded-lg border border-amber-200/90 dark:border-amber-800/70 bg-amber-50/70 dark:bg-amber-950/30 p-3 space-y-1"
                              >
                                <div class="flex items-center gap-1.5 text-xs font-semibold text-amber-900 dark:text-amber-200">
                                  <lucide-icon name="target" [size]="13" class="shrink-0"></lucide-icon>
                                  <span>Gợi ý hành động</span>
                                </div>
                                <p
                                  class="text-xs text-amber-950/90 dark:text-amber-100 leading-relaxed"
                                  [class.line-clamp-3]="isLongText(vm.presentation.correctiveAction) && !isExpanded(vm.item.id)"
                                >
                                  {{ vm.presentation.correctiveAction }}
                                </p>
                              </div>
                            }

                            @if (
                              vm.presentation.score === null &&
                              vm.presentation.confidencePct === null &&
                              vm.presentation.requiredConcepts.length === 0 &&
                              !vm.presentation.correctiveAction &&
                              vm.presentation.summary
                            ) {
                              <p
                                data-testid="memory-prove-summary"
                                class="text-sm text-[#1B1C1C] dark:text-neutral-100 leading-relaxed"
                                [class.line-clamp-3]="isLongText(vm.presentation.summary) && !isExpanded(vm.item.id)"
                              >
                                {{ vm.presentation.summary }}
                              </p>
                            }
                          }

                          @case ('CONCEPT_MASTERY') {
                            @if (vm.presentation.masteryStatusLabel) {
                              <div class="flex flex-wrap items-center gap-2">
                                <span
                                  data-testid="memory-concept-status"
                                  class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold border"
                                  [ngClass]="{
                                    'bg-emerald-50 text-[#246B4A] border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-emerald-800': vm.presentation.masteryLevel === 'MASTERED',
                                    'bg-blue-50 text-blue-700 border-blue-200 dark:bg-blue-950/40 dark:text-blue-300 dark:border-blue-800': vm.presentation.masteryLevel === 'DEVELOPING',
                                    'bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/40 dark:text-amber-300 dark:border-amber-800': vm.presentation.masteryLevel === 'NEEDS_WORK'
                                  }"
                                >
                                  @switch (vm.presentation.masteryLevel) {
                                    @case ('MASTERED') {
                                      <lucide-icon name="check-circle-2" [size]="12" class="shrink-0"></lucide-icon>
                                    }
                                    @case ('DEVELOPING') {
                                      <lucide-icon name="compass" [size]="12" class="shrink-0"></lucide-icon>
                                    }
                                    @default {
                                      <lucide-icon name="alert-triangle" [size]="12" class="shrink-0"></lucide-icon>
                                    }
                                  }
                                  <span>{{ vm.presentation.masteryStatusLabel }}</span>
                                </span>
                              </div>
                            }

                            @if (vm.presentation.masteryPct !== null || vm.presentation.confidencePct !== null) {
                              <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
                                @if (vm.presentation.masteryPct !== null) {
                                  <div
                                    data-testid="memory-concept-mastery"
                                    class="rounded-lg border border-[#EAE8E7] dark:border-neutral-800 bg-[#FBF9F8] dark:bg-neutral-900/70 p-3 space-y-2"
                                  >
                                    <div class="flex items-center justify-between gap-2 text-xs">
                                      <span class="font-medium text-[#656464] dark:text-neutral-400">Mức độ làm chủ</span>
                                      <span class="font-bold font-mono text-[#1B1C1C] dark:text-neutral-100">
                                        {{ vm.presentation.masteryPct }}%
                                      </span>
                                    </div>
                                    <div
                                      role="progressbar"
                                      aria-label="Mức độ làm chủ"
                                      aria-valuemin="0"
                                      aria-valuemax="100"
                                      [attr.aria-valuenow]="vm.presentation.masteryPct"
                                      class="w-full h-2 rounded-full bg-neutral-200 dark:bg-neutral-800 overflow-hidden"
                                    >
                                      <div
                                        class="h-full rounded-full transition-all"
                                        [ngClass]="{
                                          'bg-[#246B4A]': vm.presentation.masteryLevel === 'MASTERED',
                                          'bg-blue-600': vm.presentation.masteryLevel === 'DEVELOPING',
                                          'bg-amber-500': vm.presentation.masteryLevel === 'NEEDS_WORK'
                                        }"
                                        [style.width.%]="vm.presentation.masteryPct"
                                      ></div>
                                    </div>
                                  </div>
                                }

                                @if (vm.presentation.confidencePct !== null) {
                                  <div
                                    data-testid="memory-concept-confidence"
                                    class="rounded-lg border border-[#EAE8E7] dark:border-neutral-800 bg-[#FBF9F8] dark:bg-neutral-900/70 p-3 space-y-2"
                                  >
                                    <div class="flex items-center justify-between gap-2 text-xs">
                                      <span class="font-medium text-[#656464] dark:text-neutral-400">Độ tự tin</span>
                                      <span class="font-bold font-mono text-[#1B1C1C] dark:text-neutral-100">
                                        {{ vm.presentation.confidencePct }}%
                                      </span>
                                    </div>
                                    <div
                                      role="progressbar"
                                      aria-label="Độ tự tin"
                                      aria-valuemin="0"
                                      aria-valuemax="100"
                                      [attr.aria-valuenow]="vm.presentation.confidencePct"
                                      class="w-full h-2 rounded-full bg-neutral-200 dark:bg-neutral-800 overflow-hidden"
                                    >
                                      <div
                                        class="h-full rounded-full bg-neutral-700 dark:bg-neutral-300 transition-all"
                                        [style.width.%]="vm.presentation.confidencePct"
                                      ></div>
                                    </div>
                                  </div>
                                }
                              </div>
                            }

                            @if (vm.presentation.overconfidenceGap !== null) {
                              <div
                                data-testid="memory-concept-overconfidence"
                                class="rounded-lg border border-amber-200/90 dark:border-amber-800/70 bg-amber-50/70 dark:bg-amber-950/30 p-3 flex items-start gap-2 text-xs text-amber-900 dark:text-amber-200"
                              >
                                <lucide-icon name="alert-triangle" [size]="14" class="shrink-0 mt-0.5 text-amber-700 dark:text-amber-300"></lucide-icon>
                                <p class="leading-relaxed">
                                  Độ tự tin đang cao hơn mức độ làm chủ thực tế (+{{ vm.presentation.overconfidenceGap }}%). Nên ôn tập và thực hành thêm để củng cố vững kiến thức này.
                                </p>
                              </div>
                            }

                            @if (vm.presentation.summary) {
                              <p
                                data-testid="memory-concept-summary"
                                class="text-xs text-[#656464] dark:text-neutral-300 leading-relaxed"
                                [class.line-clamp-3]="isLongText(vm.presentation.summary) && !isExpanded(vm.item.id)"
                              >
                                {{ vm.presentation.summary }}
                              </p>
                            }
                          }

                          @case ('WEEKLY_REVIEW') {
                            @if (
                              vm.presentation.periodEndLabel ||
                              vm.presentation.completedDurationLabel ||
                              vm.presentation.adherenceRatePct !== null
                            ) {
                              <div
                                data-testid="memory-weekly-metrics"
                                class="grid grid-cols-1 sm:grid-cols-3 gap-2.5"
                              >
                                @if (vm.presentation.periodEndLabel) {
                                  <div
                                    data-testid="memory-weekly-period"
                                    class="rounded-lg border border-[#EAE8E7] dark:border-neutral-800 bg-[#FBF9F8] dark:bg-neutral-900/70 p-3 space-y-1"
                                  >
                                    <span class="block text-[11px] font-medium text-[#656464] dark:text-neutral-400">
                                      Kỳ đánh giá
                                    </span>
                                    <span class="block text-sm font-bold font-mono text-[#1B1C1C] dark:text-neutral-100">
                                      {{ vm.presentation.periodEndLabel }}
                                    </span>
                                  </div>
                                }

                                @if (vm.presentation.completedDurationLabel) {
                                  <div
                                    data-testid="memory-weekly-duration"
                                    class="rounded-lg border border-[#EAE8E7] dark:border-neutral-800 bg-[#FBF9F8] dark:bg-neutral-900/70 p-3 space-y-1"
                                  >
                                    <span class="block text-[11px] font-medium text-[#656464] dark:text-neutral-400">
                                      Thời lượng hoàn thành
                                    </span>
                                    <span class="block text-sm font-bold text-[#1B1C1C] dark:text-neutral-100">
                                      {{ vm.presentation.completedDurationLabel }}
                                    </span>
                                  </div>
                                }

                                @if (vm.presentation.adherenceRatePct !== null) {
                                  <div
                                    data-testid="memory-weekly-adherence"
                                    class="rounded-lg border border-[#EAE8E7] dark:border-neutral-800 bg-[#FBF9F8] dark:bg-neutral-900/70 p-3 space-y-1.5"
                                  >
                                    <div class="flex items-center justify-between gap-2">
                                      <span class="text-[11px] font-medium text-[#656464] dark:text-neutral-400">
                                        Bám sát lịch học
                                      </span>
                                      <span class="text-sm font-bold font-mono text-[#246B4A] dark:text-emerald-400">
                                        {{ vm.presentation.adherenceRatePct | number: '1.0-1' }}%
                                      </span>
                                    </div>
                                    <div
                                      role="progressbar"
                                      aria-label="Bám sát lịch học"
                                      aria-valuemin="0"
                                      aria-valuemax="100"
                                      [attr.aria-valuenow]="vm.presentation.adherenceRatePct"
                                      class="w-full h-1.5 rounded-full bg-neutral-200 dark:bg-neutral-800 overflow-hidden"
                                    >
                                      <div
                                        class="h-full rounded-full bg-[#246B4A] transition-all"
                                        [style.width.%]="vm.presentation.adherenceRatePct"
                                      ></div>
                                    </div>
                                  </div>
                                }
                              </div>
                            }

                            @if (vm.presentation.summary) {
                              <div data-testid="memory-weekly-strengths" class="space-y-1">
                                <span class="block text-[11px] font-semibold uppercase tracking-wider text-[#246B4A]">
                                  Điểm nổi bật
                                </span>
                                <p
                                  class="text-sm text-[#1B1C1C] dark:text-neutral-100 leading-relaxed"
                                  [class.line-clamp-3]="isLongText(vm.presentation.summary) && !isExpanded(vm.item.id)"
                                >
                                  {{ vm.presentation.summary }}
                                </p>
                              </div>
                            }

                            @if (vm.presentation.bottleneck) {
                              <div
                                data-testid="memory-weekly-bottleneck"
                                class="rounded-lg border border-amber-200/80 dark:border-amber-800/70 bg-amber-50/60 dark:bg-amber-950/30 p-3 space-y-1"
                              >
                                <span class="block text-[11px] font-semibold uppercase tracking-wider text-amber-800 dark:text-amber-200">
                                  Điểm nghẽn cần lưu ý
                                </span>
                                <p
                                  class="text-xs text-amber-950/90 dark:text-amber-100 leading-relaxed"
                                  [class.line-clamp-3]="isLongText(vm.presentation.bottleneck) && !isExpanded(vm.item.id)"
                                >
                                  {{ vm.presentation.bottleneck }}
                                </p>
                              </div>
                            }

                            @if (vm.presentation.actionRecommendations.length > 0) {
                              <div data-testid="memory-weekly-recommendations" class="space-y-1.5">
                                <span class="block text-[11px] font-semibold uppercase tracking-wider text-[#656464] dark:text-neutral-400">
                                  Gợi ý hành động
                                </span>
                                <ul class="list-disc pl-4 space-y-1 text-xs text-[#1B1C1C] dark:text-neutral-200 leading-relaxed">
                                  @for (rec of vm.presentation.actionRecommendations; track $index) {
                                    <li>{{ rec }}</li>
                                  }
                                </ul>
                              </div>
                            }

                            @if (
                              !vm.presentation.periodEndLabel &&
                              !vm.presentation.completedDurationLabel &&
                              vm.presentation.adherenceRatePct === null &&
                              !vm.presentation.summary &&
                              !vm.presentation.bottleneck &&
                              vm.presentation.actionRecommendations.length === 0
                            ) {
                              <p class="text-xs text-[#656464] dark:text-neutral-400 italic">
                                Đã ghi nhận dữ liệu đánh giá tiến độ tuần này.
                              </p>
                            }
                          }

                          @case ('GENERIC') {
                            @if (vm.presentation.summary) {
                              <p
                                data-testid="memory-generic-summary"
                                class="text-sm font-medium text-[#1B1C1C] dark:text-neutral-100 leading-relaxed"
                                [class.line-clamp-3]="isLongText(vm.presentation.summary) && !isExpanded(vm.item.id)"
                              >
                                {{ vm.presentation.summary }}
                              </p>
                            }

                            @if (vm.presentation.rows.length > 0) {
                              <dl
                                data-testid="memory-generic-rows"
                                class="grid grid-cols-1 sm:grid-cols-2 gap-x-4 gap-y-2 text-xs"
                              >
                                @for (row of vm.presentation.rows; track row.label) {
                                  <div class="flex flex-col gap-0.5 rounded-md bg-[#FBF9F8] dark:bg-neutral-900/60 px-2.5 py-2 border border-[#EAE8E7]/70 dark:border-neutral-800">
                                    <dt class="text-[11px] text-[#656464] dark:text-neutral-400">{{ row.label }}</dt>
                                    <dd class="font-medium text-[#1B1C1C] dark:text-neutral-100 break-words">
                                      {{ row.value }}
                                    </dd>
                                  </div>
                                }
                              </dl>
                            }

                            @if (!vm.presentation.summary && vm.presentation.rows.length === 0) {
                              <p class="text-xs text-[#656464] dark:text-neutral-400 italic">
                                Chưa có mô tả chi tiết cho bản ghi này.
                              </p>
                            }
                          }
                        }

                        @if (vm.hasExpandableText) {
                          <div class="pt-1">
                            <button
                              type="button"
                              data-testid="memory-expand-btn"
                              [attr.aria-expanded]="isExpanded(vm.item.id)"
                              (click)="toggleExpand(vm.item.id)"
                              class="inline-flex items-center gap-1 text-xs font-medium text-[#246B4A] dark:text-emerald-400 hover:underline cursor-pointer"
                            >
                              <span>{{ isExpanded(vm.item.id) ? 'Thu gọn' : 'Xem thêm' }}</span>
                              <lucide-icon
                                name="chevron-down"
                                [size]="13"
                                class="shrink-0 transition-transform"
                                [class.rotate-180]="isExpanded(vm.item.id)"
                              ></lucide-icon>
                            </button>
                          </div>
                        }
                      </div>

                      <!-- Metadata & Actions -->
                      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pt-1 text-xs">
                        <div
                          data-testid="memory-card-footer-meta"
                          class="flex flex-wrap items-center gap-x-2 gap-y-1 text-[11px] text-[#656464] dark:text-neutral-400"
                        >
                          <span>Quan sát {{ vm.item.sample_size }} lần</span>
                          @if (vm.updatedAtLabel) {
                            <span aria-hidden="true">·</span>
                            <span data-testid="memory-updated-at">Cập nhật {{ vm.updatedAtLabel }}</span>
                          }
                        </div>

                        @if (vm.showConfirmAction || vm.showRejectAction) {
                          <div class="flex flex-wrap items-center gap-2">
                            @if (vm.showConfirmAction) {
                              <button
                                type="button"
                                data-testid="memory-confirm-btn"
                                (click)="onConfirmMemory(vm.item.id)"
                                class="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium border border-emerald-300 bg-emerald-50 text-[#246B4A] hover:bg-emerald-100 transition-colors cursor-pointer"
                              >
                                <lucide-icon name="check" [size]="12"></lucide-icon>
                                <span>Xác nhận</span>
                              </button>
                            }
                            @if (vm.showRejectAction) {
                              <button
                                type="button"
                                data-testid="memory-reject-btn"
                                (click)="onRejectMemory(vm.item.id)"
                                class="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium border border-rose-200 bg-rose-50 text-rose-700 hover:bg-rose-100 transition-colors cursor-pointer"
                              >
                                <lucide-icon name="x-circle" [size]="12"></lucide-icon>
                                <span>Không chính xác</span>
                              </button>
                            }
                          </div>
                        }
                      </div>
                    </article>
                  }
                </div>
              }
            </section>

            <!-- Section 4: Đặt lại Hồ sơ (Cold Start) -->
            <section id="danger-reset" class="bg-white rounded-xl border border-rose-200 p-6 sm:p-8 shadow-2xs space-y-6 scroll-mt-24">
              <div class="border-b border-rose-100 pb-4">
                <span class="text-[11px] font-mono uppercase tracking-widest text-[#BA1A1A] font-semibold">
                  Mục 04 / Quản trị dữ liệu nhận thức
                </span>
                <h3 class="text-xl sm:text-2xl font-serif font-bold text-[#1B1C1C] tracking-tight mt-1">
                  Đặt Lại Hồ Sơ (Cold Start)
                </h3>
                <p class="text-xs sm:text-sm text-[#656464] mt-1">
                  Đưa Learner Profile về trạng thái Cold Start (xóa toàn bộ memory & mastery, giữ nguyên lịch sử phiên học Pomodoro).
                </p>
              </div>

              <div class="rounded-xl border border-amber-200 bg-amber-50/70 p-4 text-xs text-amber-900 space-y-1">
                <div class="flex items-center gap-2 font-semibold">
                  <lucide-icon name="alert-triangle" [size]="14" class="text-amber-700"></lucide-icon>
                  <span>Lưu ý về cơ chế Cold Start:</span>
                </div>
                <p class="leading-relaxed">
                  Hành động này sẽ xóa sạch các mô hình thói quen đã huấn luyện. Trợ lý AI sẽ thu thập lại dữ liệu từ đầu như một học viên mới, nhưng dữ liệu Roadmap và Task của bạn hoàn toàn không bị ảnh hưởng.
                </p>
              </div>

              <div class="flex justify-end pt-2">
                <button
                  type="button"
                  (click)="onRequestReset()"
                  class="inline-flex items-center gap-2 px-5 py-2.5 rounded-full text-xs font-semibold text-rose-700 border border-rose-300 bg-rose-50 hover:bg-rose-100 transition-colors shadow-2xs cursor-pointer"
                >
                  <lucide-icon name="rotate-ccw" [size]="13"></lucide-icon>
                  <span>Đặt lại hồ sơ về Cold Start</span>
                </button>
              </div>
            </section>
          </main>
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
  readonly isSrlColdStart = this.profileService.isSrlColdStart;
  readonly selectedCategory = signal<string>('ALL');
  readonly expandedMemoryIds = signal<ReadonlySet<string>>(new Set());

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

  private static readonly LONG_TEXT_THRESHOLD = 220;

  private static readonly CONCEPT_ACRONYMS: Readonly<Record<string, string>> = {
    sql: 'SQL',
    nosql: 'NoSQL',
    api: 'API',
    apis: 'APIs',
    rest: 'REST',
    restful: 'RESTful',
    jwt: 'JWT',
    http: 'HTTP',
    https: 'HTTPS',
    asyncio: 'AsyncIO',
    btree: 'B-Tree',
    'b-tree': 'B-Tree',
    cli: 'CLI',
    k8s: 'K8s',
    orm: 'ORM',
    rbac: 'RBAC',
    'ci/cd': 'CI/CD',
    cicd: 'CI/CD',
    fastapi: 'FastAPI',
    graphql: 'GraphQL',
    postgresql: 'PostgreSQL',
    json: 'JSON',
    html: 'HTML',
    css: 'CSS',
    dom: 'DOM',
    oauth: 'OAuth',
    oidc: 'OIDC',
    grpc: 'gRPC',
    url: 'URL',
    uri: 'URI',
    uuid: 'UUID',
    crud: 'CRUD',
    acid: 'ACID',
    ssr: 'SSR',
    ssrf: 'SSRF',
    csrf: 'CSRF',
    xss: 'XSS',
    ai: 'AI',
    llm: 'LLM',
    rag: 'RAG',
    srl: 'SRL',
    dag: 'DAG',
    sse: 'SSE',
    tcp: 'TCP',
    udp: 'UDP',
    dns: 'DNS',
    tls: 'TLS',
    ssl: 'SSL',
    sdk: 'SDK',
    ui: 'UI',
    ux: 'UX',
    cpu: 'CPU',
    ram: 'RAM',
    gpu: 'GPU',
    io: 'I/O',
  };

  private static readonly KNOWN_MEMORY_TITLES: Readonly<Record<string, string>> = {
    'background:prior_knowledge': 'Nền tảng kiến thức ban đầu',
    'background:practical_experience': 'Kinh nghiệm thực tế',
    'preference:learning_style': 'Phong cách học ưa thích',
    'preference:desired_depth': 'Độ sâu kiến thức mong muốn',
    'constraint:learning_pace': 'Nhịp độ & quỹ thời gian',
    session_capacity: 'Thời lượng phiên học phù hợp',
  };

  private static readonly GENERIC_FIELD_LABELS: Readonly<Record<string, string>> = {
    capacity_minutes: 'Thời lượng phiên tối ưu',
    optimal_focus_duration_mins: 'Thời lượng tập trung tối ưu',
    estimation_bias_factor: 'Hệ số thiên kiến ước lượng',
    preferred_time_of_day: 'Khung giờ học ưa thích',
    peak_productivity_slots: 'Khung giờ hiệu suất cao',
    weekly_completion_rate: 'Tỷ lệ hoàn thành tuần',
    period_end: 'Kỳ đánh giá',
    completed_minutes: 'Thời lượng hoàn thành',
    adherence_rate_pct: 'Bám sát lịch học',
    mastery_score: 'Mức độ làm chủ',
    confidence: 'Độ tự tin',
    concept_key: 'Khái niệm',
    learning_style: 'Phong cách học',
    desired_depth: 'Độ sâu kiến thức',
    learning_pace: 'Nhịp độ học tập',
    prior_knowledge: 'Kiến thức nền',
    practical_experience: 'Kinh nghiệm thực tế',
    dimension: 'Khía cạnh',
    notes: 'Ghi chú',
  };

  private static readonly HIDDEN_GENERIC_KEYS: ReadonlySet<string> = new Set([
    'summary',
    'source_workflow',
    'goal_id',
    'proof_id',
    'roadmap_id',
    'milestone_id',
    'model_used',
    'quantitative_summary',
  ]);

  private static readonly UUID_SEGMENT_PATTERN =
    /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

  readonly memoryCategories: readonly MemoryCategoryFilter[] = [
    { id: 'ALL', label: 'Tất cả' },
    { id: 'PREFERENCE', label: 'Sở thích & Mục tiêu' },
    { id: 'BEHAVIOR', label: 'Thói quen học' },
    { id: 'KNOWLEDGE', label: 'Kiến thức & Năng lực' },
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
    return list.filter((item) => item.category.toUpperCase() === cat);
  });

  readonly memoryViewModels = computed<readonly MemoryCardViewModel[]>(() =>
    this.filteredMemories().map((item) => {
      const normalizedStatus = item.status.toUpperCase();
      const normalizedEpistemic = item.epistemic_level.toUpperCase();
      const presentation = this.parseMemoryPresentation(item);
      return {
        item,
        title: this.getMemoryTitle(item),
        categoryLabel: this.getCategoryLabel(item.category),
        epistemicLabel: this.getEpistemicLabel(item.epistemic_level),
        statusLabel: this.getStatusLabel(item.status),
        presentation,
        updatedAtLabel: this.formatDisplayDate(item.updated_at),
        hasExpandableText: this.hasLongNarrativeText(presentation),
        showConfirmAction:
          normalizedStatus !== 'CONFIRMED' && normalizedEpistemic !== 'EXPLICIT',
        showRejectAction: normalizedStatus !== 'REJECTED',
      };
    }),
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

  scrollToSection(event: Event, sectionId: string): void {
    event.preventDefault();
    const el = document.getElementById(sectionId);
    if (el) {
      el.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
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
        'Nhận định học tập đã được đánh dấu tường minh (EXPLICIT).',
        { life: 3000 },
      );
    } catch {
      this.appToast.error('Lỗi', 'Không thể xác nhận memory item.', { life: 4000 });
    }
  }

  async onRejectMemory(id: string): Promise<void> {
    try {
      await this.profileService.updateMemory(id, { action: 'reject', value: null });
      this.appToast.info(
        'Đã từ chối',
        'Suy luận AI này sẽ không được đưa vào việc lập lịch học.',
        { life: 3000 },
      );
    } catch {
      this.appToast.error('Lỗi', 'Không thể từ chối inference.', { life: 4000 });
    }
  }

  onRequestReset(): void {
    const runReset = (): void => {
      void this.executeReset();
    };

    if (this.confirmationService) {
      this.confirmationService.confirm({
        message: 'Bạn có chắc chắn muốn đưa hồ sơ về Cold Start? Tất cả memory và mastery sẽ bị xóa bỏ.',
        header: 'Xác nhận Đặt lại Cold Start',
        icon: 'pi pi-exclamation-triangle',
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
        'Hồ sơ nhận thức đã được đưa về trạng thái Cold Start.',
        { life: 4000 },
      );
    } catch {
      this.appToast.error('Lỗi', 'Không thể đặt lại hồ sơ.', { life: 4000 });
    }
  }

  getCategoryLabel(category: string): string {
    switch (category.trim().toUpperCase()) {
      case 'PREFERENCE':
        return 'Sở thích học tập';
      case 'BEHAVIOR':
        return 'Thói quen & Nhịp độ';
      case 'KNOWLEDGE':
        return 'Kiến thức & Năng lực';
      case 'INTERACTION':
        return 'Tương tác';
      default:
        return this.humanizeKey(category);
    }
  }

  getEpistemicLabel(level: string): string {
    switch (level.trim().toUpperCase()) {
      case 'EXPLICIT':
        return 'Bạn khai báo';
      case 'OBSERVED':
        return 'Hệ thống quan sát';
      case 'INFERRED':
        return 'AI suy luận';
      default:
        return level;
    }
  }

  getStatusLabel(status: string): string {
    switch (status.trim().toUpperCase()) {
      case 'CONFIRMED':
        return 'Đã xác nhận';
      case 'PENDING':
        return 'Chờ xác nhận';
      case 'REJECTED':
        return 'Đã từ chối';
      default:
        return status;
    }
  }

  isExpanded(id: string): boolean {
    return this.expandedMemoryIds().has(id);
  }

  toggleExpand(id: string): void {
    this.expandedMemoryIds.update((current) => {
      const next = new Set(current);
      if (next.has(id)) {
        next.delete(id);
      } else {
        next.add(id);
      }
      return next;
    });
  }

  isLongText(text: string | null | undefined): boolean {
    return typeof text === 'string' && text.length > ProfilePageComponent.LONG_TEXT_THRESHOLD;
  }

  getMemoryTitle(item: LearnerMemoryResponseDTO): string {
    const key = item.memory_key.trim();
    const normalizedKey = key.toLowerCase();
    const knownTitle = ProfilePageComponent.KNOWN_MEMORY_TITLES[normalizedKey];
    if (knownTitle) {
      return knownTitle;
    }

    const record = this.asRecord(item.value);
    const sourceWorkflow = this.readString(record, 'source_workflow')?.toUpperCase() ?? '';

    if (this.isConceptMasteryMemory(normalizedKey, record)) {
      const rawConcept =
        this.readString(record, 'concept_name') ??
        this.readString(record, 'concept_key') ??
        (normalizedKey.startsWith('prove_mode:') ? key.slice('prove_mode:'.length) : key);
      return `Kiến thức: ${this.humanizeConceptName(rawConcept)}`;
    }

    if (normalizedKey.startsWith('prove_mode:milestone:') || sourceWorkflow === 'PROVE_MODE') {
      const milestoneTitle = this.readString(record, 'milestone_title');
      return milestoneTitle ? `Kiểm chứng cột mốc: ${milestoneTitle}` : 'Kiểm chứng cột mốc';
    }

    if (normalizedKey.startsWith('weekly_review:') || sourceWorkflow === 'WEEKLY_REVIEW') {
      return 'Đánh giá tiến độ tuần';
    }

    return this.humanizeKey(key);
  }

  parseMemoryPresentation(item: LearnerMemoryResponseDTO): MemoryPresentation {
    const record = this.asRecord(item.value);
    const sourceWorkflow = this.readString(record, 'source_workflow')?.toUpperCase() ?? '';
    const normalizedKey = item.memory_key.trim().toLowerCase();

    if (sourceWorkflow === 'GOAL_CLARIFICATION') {
      return {
        kind: 'GOAL_CLARIFICATION',
        summary: this.readString(record, 'summary') ?? '',
        questionText: this.readString(record, 'question_text'),
      };
    }

    if (this.isConceptMasteryMemory(normalizedKey, record)) {
      const rawConcept =
        this.readString(record, 'concept_name') ??
        this.readString(record, 'concept_key') ??
        (normalizedKey.startsWith('prove_mode:')
          ? item.memory_key.trim().slice('prove_mode:'.length)
          : item.memory_key.trim());
      const masteryPct = this.toPercentage(
        this.readNumber(record, 'mastery_score') ?? this.readNumber(record, 'mastery_pct'),
      );
      const confidencePct = this.toPercentage(
        this.readNumber(record, 'confidence_pct') ?? this.readNumber(record, 'confidence'),
      );

      let masteryLevel: ConceptMasteryPresentation['masteryLevel'] = null;
      let masteryStatusLabel: string | null = null;
      if (masteryPct !== null) {
        if (masteryPct >= 80) {
          masteryLevel = 'MASTERED';
          masteryStatusLabel = 'Thành thạo';
        } else if (masteryPct >= 50) {
          masteryLevel = 'DEVELOPING';
          masteryStatusLabel = 'Đang phát triển';
        } else {
          masteryLevel = 'NEEDS_WORK';
          masteryStatusLabel = 'Cần củng cố';
        }
      }

      const overconfidenceGap =
        masteryPct !== null && confidencePct !== null && confidencePct - masteryPct >= 20
          ? confidencePct - masteryPct
          : null;

      return {
        kind: 'CONCEPT_MASTERY',
        conceptName: this.humanizeConceptName(rawConcept),
        masteryPct,
        confidencePct,
        masteryLevel,
        masteryStatusLabel,
        overconfidenceGap,
        summary: this.readString(record, 'summary'),
      };
    }

    if (sourceWorkflow === 'PROVE_MODE' || normalizedKey.startsWith('prove_mode:milestone:')) {
      const score = this.readNumber(record, 'score');
      const directConfidencePct = this.readNumber(record, 'confidence_pct');
      const rawConfidence = this.readNumber(record, 'confidence');
      const confidencePct =
        directConfidencePct !== null
          ? Math.round(directConfidencePct)
          : this.toPercentage(rawConfidence);
      return {
        kind: 'PROVE_MODE',
        score,
        confidencePct,
        calibrationError: this.readNumber(record, 'calibration_error'),
        requiredConcepts: this.readStringArray(record, 'required_concepts').map((concept) =>
          this.humanizeConceptName(concept),
        ),
        correctiveAction: this.readString(record, 'corrective_action'),
        summary: this.readString(record, 'summary'),
      };
    }

    if (sourceWorkflow === 'WEEKLY_REVIEW' || normalizedKey.startsWith('weekly_review:')) {
      const quantRecord = this.asRecord(record['quantitative_summary']);
      const rawPeriodEnd =
        this.readString(record, 'period_end') ?? this.readString(quantRecord, 'period_end');
      const completedMinutes =
        this.readNumber(record, 'completed_minutes') ??
        this.readNumber(quantRecord, 'completed_minutes');
      const rawAdherence =
        this.readNumber(record, 'adherence_rate_pct') ??
        this.readNumber(quantRecord, 'adherence_rate_pct');
      const adherenceRatePct =
        rawAdherence !== null ? Math.min(100, Math.max(0, rawAdherence)) : null;

      return {
        kind: 'WEEKLY_REVIEW',
        periodEndLabel: this.formatDisplayDate(rawPeriodEnd),
        completedMinutes,
        completedDurationLabel:
          completedMinutes !== null ? this.formatDurationMinutes(completedMinutes) : null,
        adherenceRatePct,
        summary: this.readString(record, 'summary'),
        bottleneck: this.readString(record, 'bottleneck'),
        actionRecommendations: this.readStringArray(record, 'action_recommendations'),
      };
    }

    const summary = this.readString(record, 'summary');
    const rows: GenericMemoryRow[] = [];
    for (const [key, rawVal] of Object.entries(record)) {
      if (ProfilePageComponent.HIDDEN_GENERIC_KEYS.has(key)) {
        continue;
      }
      const formattedVal = this.formatGenericFieldValue(key, rawVal);
      if (formattedVal) {
        rows.push({
          label: ProfilePageComponent.GENERIC_FIELD_LABELS[key] ?? this.humanizeKey(key),
          value: formattedVal,
        });
      }
    }

    return {
      kind: 'GENERIC',
      summary,
      rows,
    };
  }

  formatCalibrationError(error: number): string {
    if (error === 0) {
      return '0';
    }
    const fixed = Number(error.toFixed(2)).toString();
    return error > 0 ? `+${fixed}` : fixed;
  }

  formatDisplayDate(raw: string | null | undefined): string | null {
    if (!raw) {
      return null;
    }
    const trimmed = raw.trim();
    if (!trimmed) {
      return null;
    }
    const dateOnlyMatch = /^(\d{4})-(\d{2})-(\d{2})$/.exec(trimmed);
    if (dateOnlyMatch) {
      const [, year, month, day] = dateOnlyMatch;
      return `${day}/${month}/${year}`;
    }
    const parsed = new Date(trimmed);
    if (Number.isNaN(parsed.getTime())) {
      return null;
    }
    const tz = this.profile()?.timezone || 'Asia/Ho_Chi_Minh';
    try {
      return new Intl.DateTimeFormat('en-GB', {
        day: '2-digit',
        month: '2-digit',
        year: 'numeric',
        timeZone: tz,
      }).format(parsed);
    } catch {
      const dd = String(parsed.getUTCDate()).padStart(2, '0');
      const mm = String(parsed.getUTCMonth() + 1).padStart(2, '0');
      const yyyy = parsed.getUTCFullYear();
      return `${dd}/${mm}/${yyyy}`;
    }
  }

  formatDurationMinutes(minutes: number): string {
    const total = Math.max(0, Math.round(minutes));
    if (total >= 60) {
      const hours = Math.floor(total / 60);
      const mins = total % 60;
      return mins > 0 ? `${hours}g ${mins}p (${total} phút)` : `${hours}g (${total} phút)`;
    }
    return `${total} phút`;
  }

  humanizeConceptName(raw: string): string {
    const cleanedSegments = raw
      .split(':')
      .map((part) => part.trim())
      .filter(
        (part) => part.length > 0 && !ProfilePageComponent.UUID_SEGMENT_PATTERN.test(part),
      );
    const target =
      cleanedSegments.length > 0 ? cleanedSegments[cleanedSegments.length - 1] : raw.trim();
    const tokens = target
      .replace(/[_-]+/g, ' ')
      .trim()
      .split(/\s+/)
      .filter((token) => token.length > 0);

    if (tokens.length === 0) {
      return 'Kiến thức cốt lõi';
    }

    const formatted: string[] = [];
    for (let i = 0; i < tokens.length; i++) {
      const currentLower = tokens[i].toLowerCase();
      const nextLower = tokens[i + 1]?.toLowerCase();

      if (currentLower === 'b' && nextLower === 'tree') {
        formatted.push('B-Tree');
        i += 1;
        continue;
      }
      if (currentLower === 'ci' && nextLower === 'cd') {
        formatted.push('CI/CD');
        i += 1;
        continue;
      }

      const mapped = ProfilePageComponent.CONCEPT_ACRONYMS[currentLower];
      if (mapped) {
        formatted.push(mapped);
        continue;
      }

      const token = tokens[i];
      const hasInternalUpper = /[A-Z]/.test(token.slice(1));
      if (hasInternalUpper && token !== token.toUpperCase()) {
        formatted.push(token.charAt(0).toUpperCase() + token.slice(1));
      } else {
        formatted.push(token.charAt(0).toUpperCase() + token.slice(1).toLowerCase());
      }
    }

    return formatted.join(' ');
  }

  private isConceptMasteryMemory(
    normalizedKey: string,
    record: Readonly<Record<string, unknown>>,
  ): boolean {
    if (normalizedKey.startsWith('prove_mode:milestone:')) {
      return false;
    }
    if (normalizedKey.startsWith('prove_mode:')) {
      return true;
    }
    return (
      this.readNumber(record, 'mastery_score') !== null &&
      this.readNumber(record, 'score') === null
    );
  }

  private hasLongNarrativeText(presentation: MemoryPresentation): boolean {
    switch (presentation.kind) {
      case 'GOAL_CLARIFICATION':
        return (
          this.isLongText(presentation.summary) ||
          this.isLongText(presentation.questionText)
        );
      case 'PROVE_MODE':
        return (
          this.isLongText(presentation.correctiveAction) ||
          this.isLongText(presentation.summary)
        );
      case 'CONCEPT_MASTERY':
        return this.isLongText(presentation.summary);
      case 'WEEKLY_REVIEW':
        return (
          this.isLongText(presentation.summary) ||
          this.isLongText(presentation.bottleneck)
        );
      case 'GENERIC':
        return this.isLongText(presentation.summary);
    }
  }

  private toPercentage(value: number | null): number | null {
    if (value === null) {
      return null;
    }
    const pct = value <= 1 ? value * 100 : value;
    return Math.min(100, Math.max(0, Math.round(pct)));
  }

  private asRecord(value: unknown): Readonly<Record<string, unknown>> {
    if (value !== null && typeof value === 'object' && !Array.isArray(value)) {
      return value as Record<string, unknown>;
    }
    return {};
  }

  private readString(record: Readonly<Record<string, unknown>>, key: string): string | null {
    const val = record[key];
    if (typeof val !== 'string') {
      return null;
    }
    const trimmed = val.trim();
    return trimmed.length > 0 ? trimmed : null;
  }

  private readNumber(record: Readonly<Record<string, unknown>>, key: string): number | null {
    const val = record[key];
    if (typeof val === 'number' && Number.isFinite(val)) {
      return val;
    }
    if (typeof val === 'string' && val.trim().length > 0) {
      const parsed = Number(val);
      return Number.isFinite(parsed) ? parsed : null;
    }
    return null;
  }

  private readStringArray(
    record: Readonly<Record<string, unknown>>,
    key: string,
  ): readonly string[] {
    const val = record[key];
    if (Array.isArray(val)) {
      return val
        .filter((entry): entry is string => typeof entry === 'string')
        .map((entry) => entry.trim())
        .filter((entry) => entry.length > 0);
    }
    if (typeof val === 'string' && val.trim().length > 0) {
      return val
        .replace(/;/g, '\n')
        .split('\n')
        .map((line) => line.replace(/^[-•*\s]+/, '').trim())
        .filter((line) => line.length > 0);
    }
    return [];
  }

  private formatGenericFieldValue(key: string, val: unknown): string | null {
    if (val === null || val === undefined) {
      return null;
    }
    if (typeof val === 'string') {
      const trimmed = val.trim();
      if (!trimmed) {
        return null;
      }
      if (key === 'period_end' || key.endsWith('_date')) {
        return this.formatDisplayDate(trimmed) ?? trimmed;
      }
      if (key === 'concept_key') {
        return this.humanizeConceptName(trimmed);
      }
      return trimmed;
    }
    if (typeof val === 'number' && Number.isFinite(val)) {
      if (key.endsWith('_minutes') || key.endsWith('_mins')) {
        return this.formatDurationMinutes(val);
      }
      if (key.endsWith('_pct') || key.endsWith('_rate_pct')) {
        return `${Number(val.toFixed(1))}%`;
      }
      return String(val);
    }
    if (typeof val === 'boolean') {
      return val ? 'Có' : 'Không';
    }
    if (Array.isArray(val)) {
      const items = val
        .map((entry) =>
          typeof entry === 'string' || typeof entry === 'number' ? String(entry).trim() : '',
        )
        .filter((entry) => entry.length > 0);
      return items.length > 0 ? items.join(', ') : null;
    }
    return null;
  }

  private humanizeKey(raw: string): string {
    const cleanedSegments = raw
      .split(':')
      .map((part) => part.trim())
      .filter(
        (part) => part.length > 0 && !ProfilePageComponent.UUID_SEGMENT_PATTERN.test(part),
      );

    const target = cleanedSegments.length > 0 ? cleanedSegments[cleanedSegments.length - 1] : raw;
    const words = target
      .replace(/[_-]+/g, ' ')
      .trim()
      .split(/\s+/)
      .filter((word) => word.length > 0);

    if (words.length === 0) {
      return 'Ghi nhận học tập';
    }

    const sentence = words.join(' ');
    return sentence.charAt(0).toUpperCase() + sentence.slice(1);
  }
}
