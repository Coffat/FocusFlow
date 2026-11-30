import {
  Component,
  ChangeDetectionStrategy,
  DestroyRef,
  inject,
  signal,
  computed,
  OnInit,
  OnDestroy,
} from '@angular/core';
import { CommonModule, DatePipe, DecimalPipe } from '@angular/common';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { FormBuilder, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Subscription } from 'rxjs';
import {
  LucideAngularModule,
  LUCIDE_ICONS,
  LucideIconProvider,
  Settings,
  Sparkles,
  Clock,
  Calendar,
  Shield,
  AlertTriangle,
  Check,
  Copy,
  Lock,
  Trash2,
  ArrowRight,
  Volume2,
  VolumeX,
  Sun,
  Moon,
  Monitor,
  RefreshCw,
  Zap,
  Download,
  CalendarClock,
  Sliders,
  CheckCircle2,
  RotateCcw,
  ExternalLink,
  CreditCard,
  Crown,
  XCircle,
  Mail,
} from 'lucide-angular';
import { ConfirmationService } from 'primeng/api';
import { AppToastService } from '../../../core/services/app-toast.service';
import { TagModule } from 'primeng/tag';
import { SettingsService } from '../services/settings.service';
import type { NotificationPreferencesDTO } from '../models/settings.model';
import { AuthService } from '../../../core/services/auth.service';
import {
  BillingConfigResponseDTO,
  BillingPaymentMethod,
  BillingService,
  PaymentTransactionDTO,
} from '../../../core/services/billing.service';
import { CalendarIntegrationService } from '../../../core/services/calendar-integration.service';

export type SettingsTab = 'general' | 'ai' | 'calendar' | 'security';

@Component({
  selector: 'app-settings-page',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    CommonModule,
    RouterLink,
    ReactiveFormsModule,
    DatePipe,
    DecimalPipe,
    LucideAngularModule,
    TagModule,
  ],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        Settings,
        Sparkles,
        Clock,
        Calendar,
        Shield,
        AlertTriangle,
        Check,
        Copy,
        Lock,
        Trash2,
        ArrowRight,
        Volume2,
        VolumeX,
        Sun,
        Moon,
        Monitor,
        RefreshCw,
        Zap,
        Download,
        CalendarClock,
        Sliders,
        CheckCircle2,
        RotateCcw,
        ExternalLink,
        CreditCard,
        Crown,
        XCircle,
        Mail,
      }),
    },
  ],
  template: `
    <div class="min-h-screen bg-[#FBF9F8] text-[#1B1C1C] py-8 px-4 sm:px-6 lg:px-8">
      <div class="max-w-6xl mx-auto space-y-8">

        <!-- Top Editorial Header -->
        <header class="border-b border-[#EAE8E7] pb-6">
          <div class="flex flex-col md:flex-row md:items-end justify-between gap-4">
            <div>
              <span class="text-[11px] font-semibold tracking-widest uppercase text-[#246B4A] font-mono">
                Cài Đặt & Quản Trị Hệ Thống
              </span>
              <h1 class="text-3xl sm:text-4xl font-serif font-bold text-[#1B1C1C] tracking-tight mt-1">
                Cài Đặt FocusFlow
              </h1>
              <p class="text-sm text-[#656464] mt-1.5 max-w-2xl font-sans leading-relaxed">
                Tùy chỉnh không gian học Pomodoro, giám sát hạn ngạch AI Credits, đồng bộ Google Calendar và quản trị an toàn tài khoản.
              </p>
            </div>
            <div class="flex items-center gap-2">
              @if (returnUrl()) {
                <a
                  [routerLink]="returnUrl()"
                  data-testid="header-back-to-roadmap-link"
                  class="inline-flex items-center gap-1.5 px-4 py-2 rounded-full text-xs font-semibold bg-white border border-[#EAE8E7] text-[#246B4A] hover:bg-emerald-50/50 hover:border-[#246B4A]/40 transition-colors shadow-2xs no-underline"
                >
                  <span>&larr; Quay lại Lộ trình</span>
                </a>
              }
              <a
                routerLink="/availability"
                class="inline-flex items-center gap-1.5 px-4 py-2 rounded-full text-xs font-semibold bg-white border border-[#EAE8E7] text-[#1B1C1C] hover:text-[#246B4A] hover:border-[#246B4A]/40 hover:bg-[#FBF9F8] transition-colors shadow-2xs no-underline"
              >
                <lucide-icon name="calendar-clock" [size]="13" class="text-[#246B4A]"></lucide-icon>
                <span>Cấu hình Thời Gian Rảnh &rarr;</span>
              </a>
            </div>
          </div>
        </header>

        <!-- 4 Clean Horizontal Tabs Navigation (Swiss Modernism Layout) -->
        <nav
          role="tablist"
          aria-label="Cài đặt FocusFlow"
          class="flex items-center gap-2 p-1.5 bg-white border border-[#EAE8E7] rounded-2xl shadow-xs overflow-x-auto"
        >
          <!-- Tab 1: General -->
          <button
            type="button"
            role="tab"
            id="tab-general"
            data-testid="tab-general"
            aria-controls="panel-general"
            [attr.aria-selected]="activeTab() === 'general'"
            [attr.tabindex]="activeTab() === 'general' ? 0 : -1"
            (keydown)="onTabKeydown($event, 'general')"
            (click)="setTab('general')"
            class="flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs sm:text-sm font-semibold transition-all cursor-pointer shrink-0"
            [ngClass]="{
              'bg-[#246B4A] text-white shadow-xs': activeTab() === 'general',
              'text-[#656464] hover:text-[#1B1C1C] hover:bg-[#FBF9F8]': activeTab() !== 'general'
            }"
          >
            <lucide-icon name="clock" [size]="15"></lucide-icon>
            <span>Chung & Không gian học</span>
          </button>

          <!-- Tab 2: AI -->
          <button
            type="button"
            role="tab"
            id="tab-ai"
            data-testid="tab-ai"
            aria-controls="panel-ai"
            [attr.aria-selected]="activeTab() === 'ai'"
            [attr.tabindex]="activeTab() === 'ai' ? 0 : -1"
            (keydown)="onTabKeydown($event, 'ai')"
            (click)="setTab('ai')"
            class="flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs sm:text-sm font-semibold transition-all cursor-pointer shrink-0"
            [ngClass]="{
              'bg-[#246B4A] text-white shadow-xs': activeTab() === 'ai',
              'text-[#656464] hover:text-[#1B1C1C] hover:bg-[#FBF9F8]': activeTab() !== 'ai'
            }"
          >
            <lucide-icon name="sparkles" [size]="15"></lucide-icon>
            <span>Gói, AI &amp; Thanh toán</span>
          </button>

          <!-- Tab 3: Calendar -->
          <button
            type="button"
            role="tab"
            id="tab-calendar"
            data-testid="tab-calendar"
            aria-controls="panel-calendar"
            [attr.aria-selected]="activeTab() === 'calendar'"
            [attr.tabindex]="activeTab() === 'calendar' ? 0 : -1"
            (keydown)="onTabKeydown($event, 'calendar')"
            (click)="setTab('calendar')"
            class="flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs sm:text-sm font-semibold transition-all cursor-pointer shrink-0"
            [ngClass]="{
              'bg-[#246B4A] text-white shadow-xs': activeTab() === 'calendar',
              'text-[#656464] hover:text-[#1B1C1C] hover:bg-[#FBF9F8]': activeTab() !== 'calendar'
            }"
          >
            <lucide-icon name="calendar" [size]="15"></lucide-icon>
            <span>Lịch & Tích hợp</span>
          </button>

          <!-- Tab 4: Security -->
          <button
            type="button"
            role="tab"
            id="tab-security"
            data-testid="tab-security"
            aria-controls="panel-security"
            [attr.aria-selected]="activeTab() === 'security'"
            [attr.tabindex]="activeTab() === 'security' ? 0 : -1"
            (keydown)="onTabKeydown($event, 'security')"
            (click)="setTab('security')"
            class="flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs sm:text-sm font-semibold transition-all cursor-pointer shrink-0"
            [ngClass]="{
              'bg-[#246B4A] text-white shadow-xs': activeTab() === 'security',
              'text-[#656464] hover:text-[#1B1C1C] hover:bg-[#FBF9F8]': activeTab() !== 'security'
            }"
          >
            <lucide-icon name="shield" [size]="15"></lucide-icon>
            <span>Tài khoản & Bảo mật</span>
          </button>
        </nav>

        <!-- Main Tab Panels -->
        <main class="space-y-6">

          <!-- ================= TAB 1: CHUNG & KHÔNG GIAN HỌC ================= -->
          @if (activeTab() === 'general') {
            <div role="tabpanel" id="panel-general" aria-labelledby="tab-general" class="space-y-6">

              <!-- Pomodoro Workspace Preferences Card -->
              <section class="bg-white rounded-2xl border border-[#EAE8E7] p-6 sm:p-8 shadow-xs space-y-6">
                <div class="border-b border-[#EAE8E7] pb-4">
                  <span class="text-[11px] font-mono uppercase tracking-widest text-[#246B4A] font-semibold">
                    Không Gian Tập Trung
                  </span>
                  <h2 class="text-xl sm:text-2xl font-serif font-bold text-[#1B1C1C] tracking-tight mt-1">
                    Thời Lượng Pomodoro & Phiên Học
                  </h2>
                  <p class="text-xs sm:text-sm text-[#656464] mt-1">
                    Thiết lập chu kỳ tập trung phù hợp với khả năng duy trì chú ý và mục tiêu học tập của bạn.
                  </p>
                </div>

                <div class="space-y-6">
                  <!-- Focus Duration Selector: 25m, 45m, 90m -->
                  <div>
                    <label class="block text-xs font-semibold uppercase tracking-wider text-[#1B1C1C] font-mono mb-2">
                      Thời lượng phiên tập trung (Focus Duration)
                    </label>
                    <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
                      @for (dur of [25, 45, 90]; track dur) {
                        <button
                          type="button"
                          [attr.data-testid]="'pomodoro-dur-' + dur"
                          [attr.aria-pressed]="preferences().defaultPomodoroDuration === dur"
                          (click)="updatePreference('defaultPomodoroDuration', dur)"
                          class="p-4 rounded-xl border text-left transition-all cursor-pointer flex flex-col justify-between"
                          [ngClass]="{
                            'border-[#246B4A] bg-emerald-50/50 text-[#1B1C1C] shadow-xs ring-1 ring-[#246B4A]': preferences().defaultPomodoroDuration === dur,
                            'border-[#EAE8E7] bg-white text-[#1B1C1C] hover:border-neutral-400': preferences().defaultPomodoroDuration !== dur
                          }"
                        >
                          <div class="flex items-center justify-between">
                            <span class="text-xl font-bold font-serif">{{ dur }} phút</span>
                            @if (preferences().defaultPomodoroDuration === dur) {
                              <span class="w-5 h-5 rounded-full bg-[#246B4A] text-white flex items-center justify-center">
                                <lucide-icon name="check" [size]="12"></lucide-icon>
                              </span>
                            }
                          </div>
                          <span class="text-xs text-[#656464] mt-2 block font-sans">
                            {{ dur === 25 ? 'Tiêu chuẩn Pomodoro kinh điển' : dur === 45 ? 'Tối ưu hóa tập trung cao độ' : 'Phiên học sâu chuyên đề (Deep Work)' }}
                          </span>
                        </button>
                      }
                    </div>
                  </div>

                  <!-- Break Durations -->
                  <div class="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-2">
                    <!-- Short Break -->
                    <div class="p-4 rounded-xl border border-[#EAE8E7] bg-[#FBF9F8] space-y-2">
                      <label class="block text-xs font-semibold uppercase tracking-wider text-[#1B1C1C] font-mono">
                        Giải lao ngắn (Short Break)
                      </label>
                      <div class="grid grid-cols-2 gap-2">
                        @for (sDur of [5, 10]; track sDur) {
                          <button
                            type="button"
                            (click)="updatePreference('shortBreakDuration', sDur)"
                            class="py-2.5 px-3 rounded-lg border text-center text-xs font-mono font-medium transition-colors cursor-pointer"
                            [ngClass]="{
                              'bg-[#246B4A] text-white border-[#246B4A] shadow-xs': preferences().shortBreakDuration === sDur,
                              'bg-white text-[#1B1C1C] border-[#EAE8E7] hover:border-neutral-400': preferences().shortBreakDuration !== sDur
                            }"
                          >
                            {{ sDur }} phút
                          </button>
                        }
                      </div>
                    </div>

                    <!-- Long Break -->
                    <div class="p-4 rounded-xl border border-[#EAE8E7] bg-[#FBF9F8] space-y-2">
                      <label class="block text-xs font-semibold uppercase tracking-wider text-[#1B1C1C] font-mono">
                        Giải lao dài (Long Break)
                      </label>
                      <div class="grid grid-cols-2 gap-2">
                        @for (lDur of [15, 30]; track lDur) {
                          <button
                            type="button"
                            (click)="updatePreference('longBreakDuration', lDur)"
                            class="py-2.5 px-3 rounded-lg border text-center text-xs font-mono font-medium transition-colors cursor-pointer"
                            [ngClass]="{
                              'bg-[#246B4A] text-white border-[#246B4A] shadow-xs': preferences().longBreakDuration === lDur,
                              'bg-white text-[#1B1C1C] border-[#EAE8E7] hover:border-neutral-400': preferences().longBreakDuration !== lDur
                            }"
                          >
                            {{ lDur }} phút
                          </button>
                        }
                      </div>
                    </div>
                  </div>

                  <!-- Audio Chime Toggle -->
                  <div class="flex items-center justify-between p-4 rounded-xl border border-[#EAE8E7] bg-[#FBF9F8]">
                    <div class="space-y-0.5">
                      <div class="flex items-center gap-2 text-sm font-semibold text-[#1B1C1C]">
                        <lucide-icon [name]="preferences().soundEnabled ? 'volume-2' : 'volume-x'" [size]="16" class="text-[#246B4A]"></lucide-icon>
                        <span>Âm thanh chuông báo chu kỳ</span>
                      </div>
                      <p class="text-xs text-[#656464]">
                        Phát âm thanh nhẹ nhàng (Tibetan bell) khi kết thúc phiên học hoặc hết giờ nghỉ.
                      </p>
                    </div>
                    <button
                      type="button"
                      (click)="updatePreference('soundEnabled', !preferences().soundEnabled)"
                      class="relative inline-flex h-6 w-11 items-center rounded-full transition-colors cursor-pointer"
                      [ngClass]="preferences().soundEnabled ? 'bg-[#246B4A]' : 'bg-neutral-300'"
                      role="switch"
                      [attr.aria-checked]="preferences().soundEnabled"
                    >
                      <span
                        class="inline-block h-4 w-4 transform rounded-full bg-white transition-transform shadow-xs"
                        [ngClass]="preferences().soundEnabled ? 'translate-x-6' : 'translate-x-1'"
                      ></span>
                    </button>
                  </div>

                  <!-- Theme Selection (No Black #111111 Buttons) -->
                  <div>
                    <label class="block text-xs font-semibold uppercase tracking-wider text-[#1B1C1C] font-mono mb-2">
                      Giao diện hiển thị (Theme)
                    </label>
                    <div class="grid grid-cols-3 gap-3">
                      <button
                        type="button"
                        data-testid="theme-light"
                        [attr.aria-pressed]="preferences().theme === 'light'"
                        (click)="updatePreference('theme', 'light')"
                        class="flex items-center justify-center gap-2 p-3 rounded-xl border text-xs font-medium transition-all cursor-pointer"
                        [ngClass]="{
                          'border-[#246B4A] bg-emerald-50/50 text-[#246B4A] font-bold ring-1 ring-[#246B4A]': preferences().theme === 'light',
                          'border-[#EAE8E7] bg-white text-[#1B1C1C] hover:border-neutral-400': preferences().theme !== 'light'
                        }"
                      >
                        <lucide-icon name="sun" [size]="14"></lucide-icon>
                        <span>Sáng (Light)</span>
                      </button>

                      <button
                        type="button"
                        data-testid="theme-dark"
                        [attr.aria-pressed]="preferences().theme === 'dark'"
                        (click)="updatePreference('theme', 'dark')"
                        class="flex items-center justify-center gap-2 p-3 rounded-xl border text-xs font-medium transition-all cursor-pointer"
                        [ngClass]="{
                          'border-[#246B4A] bg-emerald-50/50 text-[#246B4A] font-bold ring-1 ring-[#246B4A]': preferences().theme === 'dark',
                          'border-[#EAE8E7] bg-white text-[#1B1C1C] hover:border-neutral-400': preferences().theme !== 'dark'
                        }"
                      >
                        <lucide-icon name="moon" [size]="14"></lucide-icon>
                        <span>Tối (Dark)</span>
                      </button>

                      <button
                        type="button"
                        data-testid="theme-system"
                        [attr.aria-pressed]="preferences().theme === 'system'"
                        (click)="updatePreference('theme', 'system')"
                        class="flex items-center justify-center gap-2 p-3 rounded-xl border text-xs font-medium transition-all cursor-pointer"
                        [ngClass]="{
                          'border-[#246B4A] bg-emerald-50/50 text-[#246B4A] font-bold ring-1 ring-[#246B4A]': preferences().theme === 'system',
                          'border-[#EAE8E7] bg-white text-[#1B1C1C] hover:border-neutral-400': preferences().theme !== 'system'
                        }"
                      >
                        <lucide-icon name="monitor" [size]="14"></lucide-icon>
                        <span>Hệ thống</span>
                      </button>
                    </div>
                  </div>
                </div>
              </section>

              <!-- Email Notification Preferences Card -->
              <section
                data-testid="email-notifications-section"
                class="bg-[var(--surface-container-lowest)] rounded-2xl border border-[var(--outline-variant)] p-6 sm:p-8 shadow-xs space-y-6"
              >
                <div class="flex flex-col sm:flex-row sm:items-start justify-between gap-3 border-b border-[var(--outline-variant)] pb-4">
                  <div>
                    <span class="text-[11px] font-mono uppercase tracking-widest text-[var(--primary)] font-semibold">
                      Email &amp; Nhắc Nhở
                    </span>
                    <h2 class="text-xl sm:text-2xl font-serif font-bold text-[var(--on-surface)] tracking-tight mt-1">
                      Thông báo qua Email
                    </h2>
                    <p class="text-xs sm:text-sm text-[var(--on-surface-variant)] mt-1">
                      Chọn các loại email nhắc nhở học tập bạn muốn nhận để duy trì nhịp độ mà không bị làm phiền.
                    </p>
                  </div>

                  <div class="flex items-center gap-2 shrink-0" aria-live="polite">
                    @if (notificationPrefsSaving()) {
                      <span
                        data-testid="email-prefs-saving"
                        class="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-[11px] font-mono bg-[var(--surface-container-low)] border border-[var(--outline-variant)] text-[var(--on-surface-variant)]"
                      >
                        <span class="w-3 h-3 border-2 border-[var(--outline-variant)] border-t-[var(--primary)] rounded-full animate-spin"></span>
                        <span>Đang lưu...</span>
                      </span>
                    } @else if (notificationPrefsSaved()) {
                      <span
                        data-testid="email-prefs-saved"
                        class="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-[11px] font-mono bg-[var(--primary-soft)] text-[var(--primary)] border border-[var(--primary)]/20"
                      >
                        <lucide-icon name="check" [size]="12" aria-hidden="true"></lucide-icon>
                        <span>Đã lưu</span>
                      </span>
                    }
                  </div>
                </div>

                @if (profileLoading() && !hasLoadedProfile()) {
                  <div
                    role="status"
                    aria-live="polite"
                    data-testid="email-prefs-loading"
                    class="p-5 rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-low)] flex items-center gap-3 text-xs text-[var(--on-surface-variant)]"
                  >
                    <span class="w-4 h-4 border-2 border-[var(--outline-variant)] border-t-[var(--primary)] rounded-full animate-spin shrink-0"></span>
                    <span>Đang tải tùy chọn thông báo email...</span>
                  </div>
                } @else {
                  @if (profileError(); as profErr) {
                    <div
                      role="alert"
                      data-testid="email-prefs-load-error"
                      class="p-4 rounded-xl border border-[var(--error)] bg-[var(--error-soft)] flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs"
                    >
                      <div class="flex items-start gap-2">
                        <lucide-icon name="alert-triangle" [size]="15" class="text-[var(--error)] shrink-0 mt-0.5" aria-hidden="true"></lucide-icon>
                        <span class="text-[var(--on-surface)]">{{ profErr }}</span>
                      </div>
                      <button
                        type="button"
                        data-testid="email-prefs-retry-btn"
                        (click)="reloadProfile()"
                        class="px-4 py-1.5 rounded-full text-xs font-semibold bg-[var(--primary)] text-[var(--on-primary)] cursor-pointer self-start sm:self-auto"
                      >
                        Thử lại
                      </button>
                    </div>
                  }

                  @if (notificationPrefsError(); as saveErr) {
                    <div
                      role="alert"
                      data-testid="email-prefs-save-error"
                      class="p-4 rounded-xl border border-[var(--error)] bg-[var(--error-soft)] flex items-start gap-2.5 text-xs text-[var(--on-surface)]"
                    >
                      <lucide-icon name="alert-triangle" [size]="15" class="text-[var(--error)] shrink-0 mt-0.5" aria-hidden="true"></lucide-icon>
                      <span>{{ saveErr }}</span>
                    </div>
                  }

                  <div class="space-y-3">
                    <!-- Switch 1: Overdue task alerts -->
                    <div class="flex items-center justify-between gap-4 p-4 rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-low)]">
                      <div class="space-y-0.5 min-w-0">
                        <div class="flex items-center gap-2 text-sm font-semibold text-[var(--on-surface)]">
                          <lucide-icon name="mail" [size]="15" class="text-[var(--primary)] shrink-0" aria-hidden="true"></lucide-icon>
                          <span id="label-overdue-task-alerts">Nhắc nhở nhiệm vụ quá hạn</span>
                        </div>
                        <p class="text-xs text-[var(--on-surface-variant)] leading-relaxed">
                          Gửi email tổng hợp khi có nhiệm vụ học tập đã quá hạn cần bạn xem lại hoặc dời lịch.
                        </p>
                      </div>
                      <button
                        type="button"
                        role="switch"
                        data-testid="toggle-overdue-task-alerts"
                        aria-labelledby="label-overdue-task-alerts"
                        [attr.aria-checked]="notificationPreferences().overdue_task_alerts"
                        [disabled]="notificationPrefsSaving()"
                        (click)="onToggleEmailNotification('overdue_task_alerts')"
                        class="relative inline-flex h-6 w-11 shrink-0 items-center rounded-full transition-colors cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--ring)] focus-visible:ring-offset-2 disabled:opacity-50 disabled:cursor-not-allowed"
                        [ngClass]="notificationPreferences().overdue_task_alerts ? 'bg-[var(--primary)]' : 'bg-[var(--outline-variant)]'"
                      >
                        <span
                          class="inline-block h-4 w-4 transform rounded-full bg-white transition-transform shadow-xs"
                          [ngClass]="notificationPreferences().overdue_task_alerts ? 'translate-x-6' : 'translate-x-1'"
                        ></span>
                      </button>
                    </div>

                    <!-- Switch 2: Dormant roadmap reminders -->
                    <div class="flex items-center justify-between gap-4 p-4 rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-low)]">
                      <div class="space-y-0.5 min-w-0">
                        <div class="flex items-center gap-2 text-sm font-semibold text-[var(--on-surface)]">
                          <lucide-icon name="mail" [size]="15" class="text-[var(--primary)] shrink-0" aria-hidden="true"></lucide-icon>
                          <span id="label-dormant-roadmap-reminders">Nhắc nhở lộ trình tạm lắng</span>
                        </div>
                        <p class="text-xs text-[var(--on-surface-variant)] leading-relaxed">
                          Gửi email khích lệ nhẹ nhàng khi lộ trình đang học chưa có hoạt động trong nhiều ngày.
                        </p>
                      </div>
                      <button
                        type="button"
                        role="switch"
                        data-testid="toggle-dormant-roadmap-reminders"
                        aria-labelledby="label-dormant-roadmap-reminders"
                        [attr.aria-checked]="notificationPreferences().dormant_roadmap_reminders"
                        [disabled]="notificationPrefsSaving()"
                        (click)="onToggleEmailNotification('dormant_roadmap_reminders')"
                        class="relative inline-flex h-6 w-11 shrink-0 items-center rounded-full transition-colors cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--ring)] focus-visible:ring-offset-2 disabled:opacity-50 disabled:cursor-not-allowed"
                        [ngClass]="notificationPreferences().dormant_roadmap_reminders ? 'bg-[var(--primary)]' : 'bg-[var(--outline-variant)]'"
                      >
                        <span
                          class="inline-block h-4 w-4 transform rounded-full bg-white transition-transform shadow-xs"
                          [ngClass]="notificationPreferences().dormant_roadmap_reminders ? 'translate-x-6' : 'translate-x-1'"
                        ></span>
                      </button>
                    </div>
                  </div>
                }

                <p
                  data-testid="email-prefs-mandatory-note"
                  class="text-xs text-[var(--on-surface-variant)] leading-relaxed pt-1"
                >
                  Các email bảo mật (mã OTP, xác nhận đổi mật khẩu) và hóa đơn gói Premium luôn được gửi tự động.
                </p>
              </section>

            </div>
          }

          <!-- ================= TAB 2: GÓI, AI & THANH TOÁN ================= -->
          @if (activeTab() === 'ai') {
            <div role="tabpanel" id="panel-ai" aria-labelledby="tab-ai" class="space-y-6">

              <!-- Plan Status & Upgrade CTA Card (always visible regardless of AI quota fetch state) -->
              <section
                data-testid="settings-plan-card"
                class="bg-[var(--surface-container-lowest)] rounded-2xl border border-[var(--outline-variant)] p-6 sm:p-8 shadow-xs"
              >
                <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                  <div class="space-y-1.5 min-w-0">
                    <div class="flex items-center flex-wrap gap-2">
                      <span class="text-[11px] font-mono uppercase tracking-widest text-[var(--primary)] font-semibold">
                        Gói Dịch Vụ Hiện Tại
                      </span>
                      <span
                        data-testid="settings-plan-tier-badge"
                        class="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[10px] font-mono font-bold tracking-wide uppercase border"
                        [ngClass]="{
                          'bg-[var(--primary-soft)] text-[var(--primary)] border-[var(--primary)]/30': isPremiumUser(),
                          'bg-[var(--surface-container-low)] text-[var(--on-surface-variant)] border-[var(--outline-variant)]': !isPremiumUser()
                        }"
                      >
                        <lucide-icon
                          name="crown"
                          [size]="11"
                          [ngClass]="isPremiumUser() ? 'text-[var(--warning)]' : 'text-[var(--on-surface-variant)]'"
                          aria-hidden="true"
                        ></lucide-icon>
                        <span>Gói {{ userTier() }}</span>
                      </span>
                    </div>

                    <h2 class="text-xl sm:text-2xl font-serif font-bold text-[var(--on-surface)] tracking-tight">
                      {{ isPremiumUser() ? 'FocusFlow Premium đang hoạt động' : 'FocusFlow Miễn Phí (Free)' }}
                    </h2>

                    <p class="text-xs sm:text-sm text-[var(--on-surface-variant)] leading-relaxed">
                      @if (isPremiumUser()) {
                        Tài khoản của bạn đang tận hưởng đầy đủ hạn ngạch AI nâng cao và các tính năng lập lịch thông minh.
                      } @else {
                        Nâng cấp lên Premium để mở rộng hạn ngạch AI mỗi tháng, lập lịch thích ứng không gián đoạn và ưu tiên xử lý.
                      }
                    </p>

                    @if (isPremiumUser() && formattedPremiumExpiry(); as expiryLabel) {
                      <div
                        data-testid="settings-premium-expires-at"
                        class="text-xs font-mono text-[var(--primary)] font-semibold pt-1"
                      >
                        <span>Hạn gói Premium ({{ userTimezone() }}): </span>
                        <strong>{{ expiryLabel }}</strong>
                      </div>
                    }
                  </div>

                  <button
                    type="button"
                    data-testid="settings-upgrade-btn"
                    (click)="onUpgradePlan()"
                    class="inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-full text-xs font-semibold bg-[var(--primary)] hover:bg-[var(--primary-container)] text-[var(--on-primary)] transition-colors shadow-2xs cursor-pointer self-start sm:self-auto shrink-0 whitespace-nowrap focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--ring)]"
                  >
                    <lucide-icon name="sparkles" [size]="13" class="text-[var(--on-primary-container)]" aria-hidden="true"></lucide-icon>
                    <span>{{ isPremiumUser() ? 'Gia hạn gói Premium' : 'Nâng cấp gói PRO / PREMIUM' }}</span>
                  </button>
                </div>
              </section>

              <section class="bg-white rounded-2xl border border-[#EAE8E7] p-6 sm:p-8 shadow-xs space-y-6">
                <!-- Header with Tier Badge and Refresh Button -->
                <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 border-b border-[#EAE8E7] pb-4">
                  <div>
                    <div class="flex items-center gap-2.5">
                      <span class="text-[11px] font-mono uppercase tracking-widest text-[#246B4A] font-semibold">
                        Tài Nguyên & Định Mức
                      </span>
                      <span
                        class="px-2.5 py-0.5 rounded-full text-[10px] font-mono font-bold tracking-wide uppercase border"
                        [ngClass]="{
                          'bg-emerald-50 text-[#246B4A] border-emerald-200': userTier() === 'PRO' || userTier() === 'PREMIUM',
                          'bg-neutral-100 text-[#555555] border-neutral-200': userTier() !== 'PRO' && userTier() !== 'PREMIUM'
                        }"
                      >
                        Gói {{ userTier() }}
                      </span>
                    </div>
                    <h2 class="text-xl sm:text-2xl font-serif font-bold text-[#1B1C1C] tracking-tight mt-1">
                      Hạn Ngạch Trí Tuệ Nhân Tạo (AI Credits)
                    </h2>
                    <p class="text-xs sm:text-sm text-[#656464] mt-1">
                      Bảo toàn hạn ngạch 2 pha (Reserve/Commit) đảm bảo tác vụ phân rã lộ trình và gợi ý học tập luôn minh bạch.
                    </p>
                  </div>

                  <button
                    type="button"
                    (click)="reloadQuota()"
                    [disabled]="quotaLoading()"
                    class="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-mono font-medium border border-[#EAE8E7] bg-[#FBF9F8] hover:bg-neutral-100 text-[#1B1C1C] transition-colors self-start sm:self-auto cursor-pointer disabled:opacity-50"
                    title="Làm mới số liệu hạn ngạch"
                  >
                    <lucide-icon name="refresh-cw" [size]="13"></lucide-icon>
                    <span>Cập nhật</span>
                  </button>
                </div>

                @if (quotaLoading()) {
                  <!-- Loading State -->
                  <div
                    data-testid="quota-loading-state"
                    role="status"
                    aria-live="polite"
                    class="p-6 rounded-xl border border-[#EAE8E7] bg-[#FBF9F8] flex items-center gap-3 text-xs font-mono text-[#656464]"
                  >
                    <div class="w-4 h-4 border-2 border-[#246B4A]/30 border-t-[#246B4A] rounded-full animate-spin shrink-0"></div>
                    <span>Đang tải thông tin hạn ngạch AI...</span>
                  </div>
                } @else if (quotaError(); as errMsg) {
                  <!-- Error State -->
                  <div
                    data-testid="quota-error-state"
                    role="alert"
                    class="p-5 rounded-xl border border-rose-200 bg-rose-50/70 flex flex-col sm:flex-row sm:items-center justify-between gap-4"
                  >
                    <div class="flex items-start gap-3">
                      <lucide-icon name="alert-triangle" [size]="18" class="text-[#BA1A1A] shrink-0 mt-0.5"></lucide-icon>
                      <div class="space-y-1">
                        <p class="text-sm font-semibold text-[#1B1C1C]">Không tải được hạn ngạch AI</p>
                        <p class="text-xs text-[#656464]">{{ errMsg }}</p>
                      </div>
                    </div>
                    <button
                      type="button"
                      data-testid="quota-retry-btn"
                      (click)="reloadQuota()"
                      class="inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-full text-xs font-semibold text-white bg-[#246B4A] hover:bg-[#1B5338] transition-colors cursor-pointer shrink-0 self-start sm:self-auto"
                    >
                      <lucide-icon name="refresh-cw" [size]="13"></lucide-icon>
                      <span>Thử lại</span>
                    </button>
                  </div>
                } @else if (quota(); as q) {
                  <!-- Success State -->
                  <div data-testid="quota-success-state" class="space-y-6">
                    <!-- Progress Bar -->
                    <div class="space-y-2">
                      <div class="flex justify-between items-center text-xs font-mono">
                        <span class="text-[#656464]">
                          Tiến độ sử dụng chu kỳ hiện tại ({{ q.used_calls }} / {{ q.monthly_limit }} lượt)
                        </span>
                        <span class="font-bold text-[#1B1C1C]">
                          {{ quotaUsagePercent() | number: '1.0-0' }}% đã sử dụng
                        </span>
                      </div>
                      <div class="w-full h-3 rounded-full bg-neutral-100 border border-[#EAE8E7] overflow-hidden p-0.5">
                        <div
                          class="h-full rounded-full bg-[#246B4A] transition-all duration-500"
                          [style.width.%]="quotaUsagePercent()"
                        ></div>
                      </div>
                    </div>

                    <!-- 4-Box Telemetry Grid -->
                    <div class="grid grid-cols-2 sm:grid-cols-4 gap-3">
                      <div class="p-4 rounded-xl border border-[#EAE8E7] bg-[#FBF9F8] space-y-1">
                        <span class="text-[10px] font-mono font-semibold uppercase tracking-wider text-[#656464] block">Đã cam kết</span>
                        <div class="text-2xl font-bold font-serif text-[#1B1C1C]" data-testid="quota-used-calls">
                          {{ q.used_calls }}
                        </div>
                        <span class="text-[11px] text-[#656464] block font-mono">/ {{ q.monthly_limit }} lượt gọi AI</span>
                      </div>

                      <div class="p-4 rounded-xl border border-[#EAE8E7] bg-[#FBF9F8] space-y-1">
                        <span class="text-[10px] font-mono font-semibold uppercase tracking-wider text-[#656464] block">Đang giữ chỗ</span>
                        <div class="text-2xl font-bold font-serif text-amber-600" data-testid="quota-reserved-calls">
                          {{ q.reserved_calls }}
                        </div>
                        <span class="text-[11px] text-[#656464] block font-mono">đang xử lý</span>
                      </div>

                      <div class="p-4 rounded-xl border border-[#EAE8E7] bg-[#FBF9F8] space-y-1">
                        <span class="text-[10px] font-mono font-semibold uppercase tracking-wider text-[#656464] block">Còn khả dụng</span>
                        <div class="text-2xl font-bold font-serif text-[#246B4A]" data-testid="quota-remaining-calls">
                          {{ q.remaining_calls }}
                        </div>
                        <span class="text-[11px] text-[#656464] block font-mono">lượt khả dụng</span>
                      </div>

                      <div class="p-4 rounded-xl border border-[#EAE8E7] bg-[#FBF9F8] space-y-1">
                        <span class="text-[10px] font-mono font-semibold uppercase tracking-wider text-[#656464] block">Tokens tiêu thụ</span>
                        <div class="text-2xl font-bold font-serif text-[#1B1C1C]" data-testid="quota-tokens-consumed">
                          {{ q.tokens_consumed | number }}
                        </div>
                        <span class="text-[11px] text-[#656464] block font-mono">LLM tokens</span>
                      </div>
                    </div>

                    <!-- Cycle Details -->
                    <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pt-4 border-t border-[#EAE8E7]">
                      <div class="text-xs text-[#656464] font-mono space-y-1">
                        <div>
                          <span>Ngày làm mới hạn ngạch chu kỳ: </span>
                          <strong class="text-[#1B1C1C]" data-testid="quota-cycle-end">
                            {{ q.cycle_end | date: 'dd/MM/yyyy' }}
                          </strong>
                        </div>
                        <span class="block text-[11px] text-neutral-400">
                          Định mức sẽ tự động được phục hồi đầy đủ vào đầu chu kỳ tiếp theo.
                        </span>
                      </div>
                    </div>
                  </div>
                } @else {
                  <!-- Empty State -->
                  <div
                    data-testid="quota-empty-state"
                    class="p-6 rounded-xl border border-dashed border-[#EAE8E7] bg-[#FBF9F8] flex flex-col sm:flex-row sm:items-center justify-between gap-4"
                  >
                    <div class="space-y-1">
                      <p class="text-sm font-semibold text-[#1B1C1C]">Chưa có dữ liệu hạn ngạch AI</p>
                      <p class="text-xs text-[#656464]">
                        Hệ thống chưa ghi nhận thông tin hạn ngạch cho chu kỳ hiện tại.
                      </p>
                    </div>
                    <button
                      type="button"
                      (click)="reloadQuota()"
                      class="inline-flex items-center gap-1.5 px-4 py-2 rounded-full text-xs font-semibold border border-[#EAE8E7] bg-white hover:bg-neutral-100 text-[#1B1C1C] transition-colors cursor-pointer self-start sm:self-auto"
                    >
                      <lucide-icon name="refresh-cw" [size]="13"></lucide-icon>
                      <span>Tải lại</span>
                    </button>
                  </div>
                }
              </section>

              <!-- Billing & Payment Transaction History Section -->
              <section
                data-testid="settings-billing-history"
                class="bg-[var(--surface-container-lowest)] rounded-2xl border border-[var(--outline-variant)] p-6 sm:p-8 shadow-xs space-y-5"
              >
                <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-[var(--outline-variant)] pb-4">
                  <div>
                    <span class="ff-eyebrow text-[var(--primary)]">Thanh Toán &amp; Gia Hạn</span>
                    <h2 class="text-xl sm:text-2xl font-serif font-bold text-[var(--on-surface)] tracking-tight mt-1">
                      Lịch Sử Thanh Toán
                    </h2>
                    <p class="text-xs sm:text-sm text-[var(--on-surface-variant)] mt-1">
                      Theo dõi toàn bộ giao dịch nâng cấp Premium qua VietQR, MoMo và VNPay. Thời gian hiển thị theo múi giờ {{ userTimezone() }}.
                    </p>
                  </div>

                  <button
                    type="button"
                    data-testid="settings-billing-refresh-btn"
                    [disabled]="transactionsLoading()"
                    (click)="loadBillingTransactions()"
                    class="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-mono font-medium border border-[var(--outline-variant)] bg-[var(--surface-container-low)] hover:border-[var(--primary)] text-[var(--on-surface)] transition-colors self-start sm:self-auto cursor-pointer disabled:opacity-50"
                  >
                    <lucide-icon name="refresh-cw" [size]="13" aria-hidden="true"></lucide-icon>
                    <span>Làm mới</span>
                  </button>
                </div>

                @if (transactionsLoading()) {
                  <div
                    role="status"
                    aria-live="polite"
                    data-testid="settings-billing-loading"
                    class="p-5 rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-low)] flex items-center gap-3 text-xs text-[var(--on-surface-variant)]"
                  >
                    <span class="w-4 h-4 border-2 border-[var(--outline-variant)] border-t-[var(--primary)] rounded-full animate-spin shrink-0"></span>
                    <span>Đang tải lịch sử giao dịch...</span>
                  </div>
                } @else if (transactionsError(); as txErr) {
                  <div
                    role="alert"
                    data-testid="settings-billing-error"
                    class="p-4 rounded-xl border border-[var(--error)] bg-[var(--error-soft)] flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs"
                  >
                    <div class="flex items-start gap-2">
                      <lucide-icon name="alert-triangle" [size]="16" class="text-[var(--error)] shrink-0 mt-0.5" aria-hidden="true"></lucide-icon>
                      <span class="text-[var(--on-surface)]">{{ txErr }}</span>
                    </div>
                    <button
                      type="button"
                      (click)="loadBillingTransactions()"
                      class="px-4 py-1.5 rounded-full text-xs font-semibold bg-[var(--primary)] text-[var(--on-primary)] cursor-pointer self-start sm:self-auto"
                    >
                      Thử lại
                    </button>
                  </div>
                } @else if (billingTransactions().length === 0) {
                  <div
                    data-testid="settings-billing-empty"
                    class="p-6 rounded-xl border border-dashed border-[var(--outline-variant)] bg-[var(--surface-container-low)] text-center space-y-2"
                  >
                    <lucide-icon name="credit-card" [size]="22" class="text-[var(--on-surface-variant)] mx-auto" aria-hidden="true"></lucide-icon>
                    <p class="text-sm font-semibold text-[var(--on-surface)]">Chưa có giao dịch thanh toán nào</p>
                    <p class="text-xs text-[var(--on-surface-variant)]">
                      Các đơn thanh toán nâng cấp hoặc gia hạn gói Premium của bạn sẽ xuất hiện tại đây.
                    </p>
                  </div>
                } @else {
                  <div class="overflow-x-auto rounded-xl border border-[var(--outline-variant)]">
                    <table class="w-full text-left border-collapse min-w-[640px] text-xs">
                      <thead>
                        <tr class="bg-[var(--surface-container-low)] border-b border-[var(--outline-variant)] text-[var(--on-surface-variant)] uppercase font-mono text-[11px]">
                          <th class="py-3 px-4">Mã giao dịch</th>
                          <th class="py-3 px-4">Gói dịch vụ</th>
                          <th class="py-3 px-4">Phương thức</th>
                          <th class="py-3 px-4">Số tiền</th>
                          <th class="py-3 px-4">Trạng thái</th>
                          <th class="py-3 px-4">Ngày tạo</th>
                          <th class="py-3 px-4 text-right">Thao tác</th>
                        </tr>
                      </thead>
                      <tbody class="divide-y divide-[var(--outline-variant)]/60">
                        @for (tx of billingTransactions(); track tx.id) {
                          <tr [attr.data-testid]="'settings-tx-row-' + tx.id" class="bg-[var(--surface-container-lowest)]">
                            <td class="py-3 px-4 font-mono font-semibold text-[var(--on-surface)]">
                              {{ tx.transaction_ref }}
                            </td>
                            <td class="py-3 px-4 text-[var(--on-surface)]">
                              {{ billingPlanLabel(tx.plan_code) }}
                            </td>
                            <td class="py-3 px-4 text-[var(--on-surface-variant)]">
                              {{ billingMethodLabel(tx.payment_method) }}
                            </td>
                            <td class="py-3 px-4 font-mono font-semibold text-[var(--on-surface)]">
                              {{ tx.amount_vnd | number }}đ
                            </td>
                            <td class="py-3 px-4">
                              <p-tag
                                [value]="txStatusLabel(tx.status)"
                                [severity]="txStatusSeverity(tx.status)"
                                [icon]="txStatusIcon(tx.status)"
                              />
                            </td>
                            <td class="py-3 px-4 font-mono text-[var(--on-surface-variant)]">
                              {{ formatDateInUserTimezone(tx.created_at) }}
                            </td>
                            <td class="py-3 px-4 text-right">
                              @if (tx.status === 'PENDING') {
                                <div class="inline-flex items-center justify-end gap-2">
                                  <a
                                    routerLink="/checkout"
                                    [queryParams]="{ tx: tx.id }"
                                    [attr.data-testid]="'settings-resume-tx-' + tx.id"
                                    class="inline-flex items-center gap-1 px-3 py-1.5 rounded-full text-[11px] font-semibold bg-[var(--primary)] text-[var(--on-primary)] hover:bg-[var(--primary-container)] no-underline whitespace-nowrap"
                                  >
                                    <span>Tiếp tục thanh toán</span>
                                  </a>
                                  <button
                                    type="button"
                                    [attr.data-testid]="'settings-cancel-tx-' + tx.id"
                                    [disabled]="cancellingTxId() === tx.id"
                                    (click)="onCancelPendingTransaction(tx)"
                                    class="inline-flex items-center gap-1 px-3 py-1.5 rounded-full text-[11px] font-semibold border border-[var(--error)] text-[var(--error)] bg-transparent hover:bg-[var(--error-soft)] cursor-pointer disabled:opacity-50 whitespace-nowrap"
                                  >
                                    <span>{{ cancellingTxId() === tx.id ? 'Đang hủy...' : 'Hủy đơn' }}</span>
                                  </button>
                                </div>
                              } @else {
                                <span class="text-[var(--on-surface-variant)]">—</span>
                              }
                            </td>
                          </tr>
                        }
                      </tbody>
                    </table>
                  </div>
                }
              </section>

            </div>
          }

          <!-- ================= TAB 3: LỊCH & TÍCH HỢP ================= -->
          @if (activeTab() === 'calendar') {
            <div role="tabpanel" id="panel-calendar" aria-labelledby="tab-calendar" class="space-y-6">

              @if (returnUrl()) {
                <!-- Back Link in Tab -->
                <div class="flex items-center justify-between">
                  <a
                    [routerLink]="returnUrl()"
                    data-testid="tab-back-to-roadmap-link"
                    class="inline-flex items-center gap-1.5 text-xs font-semibold text-[#246B4A] hover:underline cursor-pointer no-underline"
                  >
                    <span>&larr; Quay lại Lộ trình</span>
                  </a>
                </div>

                <!-- Architectural Focus Success Banner when Google Calendar is Connected -->
                @if (calendarService.isConnected()) {
                  <div
                    data-testid="calendar-success-banner"
                    class="p-5 rounded-2xl border border-emerald-300 bg-white/95 sm:bg-emerald-50/40 flex flex-col sm:flex-row sm:items-center justify-between gap-4 shadow-xs"
                  >
                    <div class="flex items-start gap-3.5">
                      <div class="w-10 h-10 rounded-xl bg-emerald-50 border border-emerald-200 flex items-center justify-center shrink-0 text-[#246B4A] shadow-2xs">
                        <lucide-icon name="check-circle-2" [size]="20"></lucide-icon>
                      </div>
                      <div>
                        <h4 class="text-sm font-bold text-[#1B1C1C]">Liên kết Google Calendar thành công</h4>
                        <p class="text-xs text-[#404942] mt-0.5 leading-relaxed">
                          Đã liên kết Google Calendar thành công! Bạn đã đủ điều kiện để AI lập lịch học tự động.
                        </p>
                      </div>
                    </div>
                    <button
                      type="button"
                      data-testid="continue-to-roadmap-btn"
                      (click)="continueToRoadmap()"
                      class="inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-full text-xs font-semibold text-white bg-[#246B4A] hover:bg-[#1B5338] transition-colors shadow-2xs whitespace-nowrap cursor-pointer shrink-0"
                    >
                      <span>Tiếp tục tạo Lộ trình &rarr;</span>
                    </button>
                  </div>
                }
              }

              <!-- Quick Link Card to /availability -->
              <div class="p-5 rounded-2xl border border-emerald-200 bg-emerald-50/50 flex flex-col sm:flex-row sm:items-center justify-between gap-4 shadow-xs">
                <div class="space-y-1">
                  <div class="flex items-center gap-2">
                    <span class="px-2.5 py-0.5 rounded text-[10px] font-mono font-bold uppercase bg-[#246B4A] text-white">
                      Cấu hình quỹ giờ
                    </span>
                    <h3 class="text-sm font-bold font-serif text-[#1B1C1C]">
                      Quản Lý Thời Gian Rảnh Lai (Mode A & Mode B)
                    </h3>
                  </div>
                  <p class="text-xs text-[#656464] max-w-xl">
                    Chuyển đổi giữa Mode A (phân bổ linh hoạt theo mục tiêu tuần) và Mode B (chọn nhanh các ca Sáng, Chiều, Tối). FocusFlow lập lịch học tự động theo cấu hình này.
                  </p>
                </div>
                <a
                  routerLink="/availability"
                  class="inline-flex items-center gap-1.5 px-4 py-2 rounded-full text-xs font-semibold text-white bg-[#246B4A] hover:bg-[#1B5338] transition-colors shadow-2xs whitespace-nowrap no-underline shrink-0"
                >
                  <span>Mở trang Lịch Rảnh &rarr;</span>
                </a>
              </div>

              <!-- Google Calendar 1-Click OAuth Integration Card -->
              <section id="google-calendar-section" class="bg-white rounded-2xl border border-[#EAE8E7] p-6 sm:p-8 shadow-xs space-y-6">
                <div class="border-b border-[#EAE8E7] pb-4">
                  <span class="text-[11px] font-mono uppercase tracking-widest text-[#246B4A] font-semibold">
                    Đồng Bộ Tự Động 2 Chiều
                  </span>
                  <h2 class="text-xl sm:text-2xl font-serif font-bold text-[#1B1C1C] tracking-tight mt-1">
                    Google Calendar 1-Click
                  </h2>
                  <p class="text-xs sm:text-sm text-[#656464] mt-1">
                    Liên kết tài khoản Google để đưa lịch học FocusFlow vào Google Calendar và bảo vệ các cuộc hẹn riêng của bạn khỏi xung đột.
                  </p>
                </div>

                @if (!calendarService.isConnected()) {
                  <!-- Disconnected State: 1-Click Connect Banner -->
                  <div class="p-6 rounded-2xl border border-[#EAE8E7] bg-gradient-to-br from-white to-[#FBF9F8] flex flex-col sm:flex-row sm:items-center justify-between gap-4 shadow-2xs">
                    <div class="flex items-start gap-4">
                      <div class="w-12 h-12 rounded-xl bg-white border border-[#EAE8E7] shadow-2xs flex items-center justify-center shrink-0">
                        <svg class="w-6 h-6" viewBox="0 0 24 24">
                          <path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"/>
                          <path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"/>
                          <path fill="#FBBC05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.06H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.94l2.85-2.22.81-.63z"/>
                          <path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.06l3.66 2.84c.87-2.6 3.3-4.52 6.16-4.52z"/>
                        </svg>
                      </div>
                      <div>
                        <h3 class="text-sm font-bold text-[#1B1C1C]">Chưa kết nối Google Calendar</h3>
                        <p class="text-xs text-[#656464] mt-1 max-w-lg">
                          Cấp quyền qua tài khoản Google một lần duy nhất. FocusFlow tự động tạo lịch chuyên biệt "FocusFlow Study Schedule" trên Google Calendar.
                        </p>
                      </div>
                    </div>
                    <button
                      type="button"
                      (click)="onConnectGoogleCalendar()"
                      [disabled]="calendarService.isLoading()"
                      class="inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-full text-xs font-semibold text-white bg-[#1A73E8] hover:bg-[#1557B0] transition-colors shadow-2xs whitespace-nowrap cursor-pointer shrink-0 disabled:opacity-50"
                    >
                      <svg class="w-4 h-4" viewBox="0 0 24 24" fill="currentColor">
                        <path d="M19 4h-1V2h-2v2H8V2H6v2H5c-1.11 0-1.99.9-1.99 2L3 20a2 2 0 0 0 2 2h14c1.1 0 2-.9 2-2V6c0-1.1-.9-2-2-2zm0 16H5V10h14v10zM9 14H7v-2h2v2zm4 0h-2v-2h2v2zm4 0h-2v-2h2v2zm-8 4H7v-2h2v2zm4 0h-2v-2h2v2zm4 0h-2v-2h2v2z"/>
                      </svg>
                      <span>{{ calendarService.isLoading() ? 'Đang chuẩn bị...' : 'Kết nối Google Calendar' }}</span>
                    </button>
                  </div>
                } @else {
                  <!-- Connected State -->
                  <div class="p-5 rounded-2xl border border-emerald-200 bg-emerald-50/40 flex flex-col sm:flex-row sm:items-center justify-between gap-4 shadow-xs">
                    <div class="flex items-start gap-4">
                      <div class="w-12 h-12 rounded-xl bg-white border border-emerald-200 shadow-2xs flex items-center justify-center shrink-0">
                        <lucide-icon name="check" [size]="22" class="text-[#246B4A]"></lucide-icon>
                      </div>
                      <div class="space-y-1">
                        <div class="flex items-center gap-2">
                          <h3 class="text-sm font-bold text-[#1B1C1C]">Google Calendar: Đang hoạt động</h3>
                          <span class="px-2.5 py-0.5 rounded-full text-[10px] font-mono font-bold tracking-wide uppercase bg-emerald-100 text-[#246B4A] border border-emerald-200">
                            Đã kết nối
                          </span>
                        </div>
                        <p class="text-xs text-[#656464]">
                          Lịch học FocusFlow và Google Calendar đang được đồng bộ tự động 2 chiều.
                          @if (calendarService.connection()?.last_synced_at) {
                            <span class="ml-1 text-[11px] font-mono text-[#246B4A]">
                              (Lần đồng bộ gần nhất: {{ calendarService.connection()?.last_synced_at | date:'HH:mm dd/MM/yyyy' }})
                            </span>
                          }
                        </p>
                      </div>
                    </div>
                    <button
                      type="button"
                      (click)="onDisconnectGoogleCalendar()"
                      [disabled]="calendarService.isLoading()"
                      class="inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-full border border-red-200 bg-white hover:bg-red-50 text-xs font-semibold text-[#BA1A1A] transition-colors shadow-2xs cursor-pointer shrink-0 disabled:opacity-50"
                    >
                      <lucide-icon name="trash-2" [size]="13"></lucide-icon>
                      <span>{{ calendarService.isLoading() ? 'Đang xử lý...' : 'Ngắt kết nối' }}</span>
                    </button>
                  </div>
                }
              </section>

              <!-- WebCal Calendar Feed Card -->
              <section class="bg-white rounded-2xl border border-[#EAE8E7] p-6 sm:p-8 shadow-xs space-y-4">
                <div class="border-b border-[#EAE8E7] pb-4">
                  <span class="text-[11px] font-mono uppercase tracking-widest text-[#246B4A] font-semibold">
                    Đồng Bộ Qua URL (iCalendar / WebCal)
                  </span>
                  <h2 class="text-xl sm:text-2xl font-serif font-bold text-[#1B1C1C] tracking-tight mt-1">
                    Liên Kết Nguồn Cấp Lịch (WebCal Feed)
                  </h2>
                  <p class="text-xs sm:text-sm text-[#656464] mt-1">
                    Dành cho Apple Calendar, Microsoft Outlook hoặc các ứng dụng hỗ trợ chuẩn URL .ics.
                  </p>
                </div>

                @if (webcalError(); as errMsg) {
                  <div
                    role="alert"
                    data-testid="webcal-error-banner"
                    class="p-4 rounded-xl border border-rose-200 bg-rose-50/70 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                  >
                    <div class="flex items-start gap-2.5">
                      <lucide-icon name="alert-triangle" [size]="16" class="text-[#BA1A1A] shrink-0 mt-0.5"></lucide-icon>
                      <p class="text-xs text-[#1B1C1C]">{{ errMsg }}</p>
                    </div>
                    <button
                      type="button"
                      data-testid="webcal-retry-btn"
                      (click)="reloadWebcalStatus()"
                      class="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full text-xs font-semibold text-white bg-[#246B4A] hover:bg-[#1B5338] transition-colors cursor-pointer shrink-0 self-start sm:self-auto"
                    >
                      <lucide-icon name="refresh-cw" [size]="12"></lucide-icon>
                      <span>Thử lại</span>
                    </button>
                  </div>
                }

                <div class="space-y-3">
                  @if (webcalUrl(); as oneTimeUrl) {
                    <div class="flex flex-col sm:flex-row sm:items-center gap-2">
                      <input
                        type="text"
                        [value]="oneTimeUrl"
                        readonly
                        aria-label="Địa chỉ nguồn cấp lịch WebCal"
                        data-testid="webcal-url-input"
                        class="w-full px-3.5 py-2.5 rounded-xl border border-emerald-200 bg-emerald-50/30 text-xs font-mono text-[#1B1C1C] focus:outline-none"
                      />
                      <div class="flex flex-wrap items-center gap-2 shrink-0">
                        <button
                          type="button"
                          data-testid="webcal-copy-btn"
                          (click)="onCopyWebcalUrl()"
                          class="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl text-xs font-semibold bg-[#246B4A] text-white hover:bg-[#1B5338] transition-colors shadow-2xs cursor-pointer"
                        >
                          <lucide-icon name="copy" [size]="13"></lucide-icon>
                          <span>Sao chép</span>
                        </button>
                        <button
                          type="button"
                          data-testid="webcal-rotate-btn"
                          [disabled]="webcalLoading()"
                          (click)="onResetWebcalToken()"
                          class="inline-flex items-center gap-1.5 px-3 py-2.5 rounded-xl text-xs font-semibold border border-[#EAE8E7] bg-white text-[#656464] hover:text-[#1B1C1C] hover:bg-neutral-100 transition-colors shadow-2xs cursor-pointer disabled:opacity-50"
                          title="Tạo lại liên kết mới nếu bị lộ"
                        >
                          <lucide-icon name="rotate-ccw" [size]="13"></lucide-icon>
                          <span>Tạo lại liên kết mới</span>
                        </button>
                        <button
                          type="button"
                          data-testid="webcal-revoke-btn"
                          [disabled]="webcalLoading()"
                          (click)="onRevokeWebcalToken()"
                          class="inline-flex items-center gap-1.5 px-3 py-2.5 rounded-xl text-xs font-semibold border border-rose-200 bg-white text-[#BA1A1A] hover:bg-rose-50 transition-colors shadow-2xs cursor-pointer disabled:opacity-50"
                        >
                          <lucide-icon name="trash-2" [size]="13"></lucide-icon>
                          <span>Thu hồi liên kết</span>
                        </button>
                      </div>
                    </div>
                    <div
                      data-testid="webcal-onetime-warning"
                      class="p-3 rounded-xl border border-amber-200 bg-amber-50/70 text-xs text-amber-900 flex items-start gap-2"
                    >
                      <lucide-icon name="alert-triangle" [size]="14" class="text-amber-700 shrink-0 mt-0.5"></lucide-icon>
                      <span>
                        Liên kết chỉ hiển thị một lần vì lý do bảo mật. Hãy sao chép và dán vào ứng dụng lịch của bạn ngay bây giờ.
                      </span>
                    </div>
                  } @else if (webcalStatus()?.has_active_token) {
                    <div
                      data-testid="webcal-active-status"
                      class="p-4 rounded-xl border border-emerald-200 bg-emerald-50/40 flex flex-col sm:flex-row sm:items-center justify-between gap-4"
                    >
                      <div class="space-y-1">
                        <div class="flex items-center gap-2 text-sm font-semibold text-[#1B1C1C]">
                          <lucide-icon name="check-circle-2" [size]="16" class="text-[#246B4A]"></lucide-icon>
                          <span>Liên kết WebCal đang hoạt động — token đã được băm SHA-256</span>
                        </div>
                        <p class="text-xs text-[#656464]">
                          Vì lý do bảo mật, hệ thống không lưu trữ hay hiển thị lại URL gốc sau khi rời trang. Bạn có thể tạo lại liên kết mới bất cứ lúc nào.
                        </p>
                      </div>
                      <div class="flex flex-wrap items-center gap-2 shrink-0">
                        <button
                          type="button"
                          data-testid="webcal-rotate-btn"
                          [disabled]="webcalLoading()"
                          (click)="onResetWebcalToken()"
                          class="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-semibold border border-[#EAE8E7] bg-white text-[#1B1C1C] hover:border-[#246B4A] hover:text-[#246B4A] transition-colors cursor-pointer disabled:opacity-50"
                        >
                          <lucide-icon name="rotate-ccw" [size]="13"></lucide-icon>
                          <span>Tạo lại liên kết mới</span>
                        </button>
                        <button
                          type="button"
                          data-testid="webcal-revoke-btn"
                          [disabled]="webcalLoading()"
                          (click)="onRevokeWebcalToken()"
                          class="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-semibold border border-rose-200 bg-white text-[#BA1A1A] hover:bg-rose-50 transition-colors cursor-pointer disabled:opacity-50"
                        >
                          <lucide-icon name="trash-2" [size]="13"></lucide-icon>
                          <span>Thu hồi liên kết</span>
                        </button>
                      </div>
                    </div>
                  } @else {
                    <div
                      data-testid="webcal-inactive-status"
                      class="p-4 rounded-xl border border-dashed border-[#EAE8E7] bg-[#FBF9F8] flex flex-col sm:flex-row sm:items-center justify-between gap-4"
                    >
                      <div class="space-y-0.5">
                        <div class="text-sm font-semibold text-[#1B1C1C]">Chưa tạo liên kết WebCal</div>
                        <p class="text-xs text-[#656464]">
                          Tạo một URL bảo mật riêng để đăng ký lịch học FocusFlow trên Apple Calendar hoặc Outlook.
                        </p>
                      </div>
                      <button
                        type="button"
                        data-testid="webcal-create-btn"
                        [disabled]="webcalLoading()"
                        (click)="onCreateWebcalToken()"
                        class="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-full text-xs font-semibold text-white bg-[#246B4A] hover:bg-[#1B5338] transition-colors shadow-2xs cursor-pointer shrink-0 self-start sm:self-auto disabled:opacity-50"
                      >
                        <lucide-icon name="sparkles" [size]="13"></lucide-icon>
                        <span>{{ webcalLoading() ? 'Đang tạo...' : 'Tạo liên kết WebCal' }}</span>
                      </button>
                    </div>
                  }
                </div>
              </section>

            </div>
          }

          <!-- ================= TAB 4: TÀI KHOẢN & BẢO MẬT ================= -->
          @if (activeTab() === 'security') {
            <div role="tabpanel" id="panel-security" aria-labelledby="tab-security" class="space-y-6">

              <!-- Change Password Form Card (Argon2id) -->
              <section class="bg-white rounded-2xl border border-[#EAE8E7] p-6 sm:p-8 shadow-xs space-y-6">
                <div class="border-b border-[#EAE8E7] pb-4">
                  <span class="text-[11px] font-mono uppercase tracking-widest text-[#246B4A] font-semibold">
                    An Toàn Mật Khẩu
                  </span>
                  <h2 class="text-xl sm:text-2xl font-serif font-bold text-[#1B1C1C] tracking-tight mt-1">
                    Đổi Mật Khẩu Tài Khoản
                  </h2>
                  <p class="text-xs sm:text-sm text-[#656464] mt-1">
                    Mật khẩu được băm và mã hóa an toàn bằng thuật toán Argon2id. Đổi mật khẩu sẽ tự động thu hồi tất cả các phiên đăng nhập khác.
                  </p>
                </div>

                <form [formGroup]="passwordForm" (ngSubmit)="onChangePassword()" class="space-y-4 max-w-xl">
                  <!-- Current Password -->
                  <div>
                    <label for="current_password" class="block text-xs font-semibold uppercase tracking-wider text-[#1B1C1C] font-mono mb-1.5">
                      Mật khẩu hiện tại
                    </label>
                    <input
                      id="current_password"
                      type="password"
                      formControlName="current_password"
                      class="w-full px-3.5 py-2.5 rounded-xl border border-[#EAE8E7] bg-white text-sm text-[#1B1C1C] focus:outline-none focus:border-[#246B4A] focus:ring-1 focus:ring-[#246B4A] transition-colors"
                      placeholder="Nhập mật khẩu đang sử dụng..."
                    />
                    @if (passwordForm.get('current_password')?.invalid && passwordForm.get('current_password')?.touched) {
                      <p class="text-xs text-[#BA1A1A] mt-1">Vui lòng cung cấp mật khẩu hiện tại.</p>
                    }
                  </div>

                  <!-- New Password -->
                  <div>
                    <label for="new_password" class="block text-xs font-semibold uppercase tracking-wider text-[#1B1C1C] font-mono mb-1.5">
                      Mật khẩu mới
                    </label>
                    <input
                      id="new_password"
                      type="password"
                      formControlName="new_password"
                      (input)="checkPasswordStrength()"
                      class="w-full px-3.5 py-2.5 rounded-xl border border-[#EAE8E7] bg-white text-sm text-[#1B1C1C] focus:outline-none focus:border-[#246B4A] focus:ring-1 focus:ring-[#246B4A] transition-colors"
                      placeholder="Nhập mật khẩu mới..."
                    />

                    <!-- Password Requirements Checklist -->
                    <div class="mt-2.5 p-3.5 rounded-xl bg-[#FBF9F8] border border-[#EAE8E7] space-y-1.5 text-xs font-mono">
                      <span class="text-[10px] text-[#656464] uppercase font-bold block mb-1">Tiêu chuẩn mật khẩu an toàn:</span>
                      <div class="grid grid-cols-1 sm:grid-cols-2 gap-2">
                        <div class="flex items-center gap-1.5" [class.text-[#246B4A]]="hasMinLength()" [class.text-[#656464]]="!hasMinLength()">
                          <lucide-icon [name]="hasMinLength() ? 'check' : 'alert-triangle'" [size]="12"></lucide-icon>
                          <span>Tối thiểu 8 ký tự</span>
                        </div>
                        <div class="flex items-center gap-1.5" [class.text-[#246B4A]]="hasUpper()" [class.text-[#656464]]="!hasUpper()">
                          <lucide-icon [name]="hasUpper() ? 'check' : 'alert-triangle'" [size]="12"></lucide-icon>
                          <span>Chứa chữ hoa (A-Z)</span>
                        </div>
                        <div class="flex items-center gap-1.5" [class.text-[#246B4A]]="hasLower()" [class.text-[#656464]]="!hasLower()">
                          <lucide-icon [name]="hasLower() ? 'check' : 'alert-triangle'" [size]="12"></lucide-icon>
                          <span>Chứa chữ thường (a-z)</span>
                        </div>
                        <div class="flex items-center gap-1.5" [class.text-[#246B4A]]="hasNumberOrSpecial()" [class.text-[#656464]]="!hasNumberOrSpecial()">
                          <lucide-icon [name]="hasNumberOrSpecial() ? 'check' : 'alert-triangle'" [size]="12"></lucide-icon>
                          <span>Chứa số hoặc ký tự đặc biệt</span>
                        </div>
                      </div>
                    </div>
                  </div>

                  <!-- Confirm New Password -->
                  <div>
                    <label for="confirm_password" class="block text-xs font-semibold uppercase tracking-wider text-[#1B1C1C] font-mono mb-1.5">
                      Xác nhận mật khẩu mới
                    </label>
                    <input
                      id="confirm_password"
                      type="password"
                      formControlName="confirm_password"
                      class="w-full px-3.5 py-2.5 rounded-xl border border-[#EAE8E7] bg-white text-sm text-[#1B1C1C] focus:outline-none focus:border-[#246B4A] focus:ring-1 focus:ring-[#246B4A] transition-colors"
                      placeholder="Nhập lại mật khẩu mới..."
                    />
                    @if (passwordsMismatch()) {
                      <p class="text-xs text-[#BA1A1A] mt-1 flex items-center gap-1">
                        <lucide-icon name="alert-triangle" [size]="12"></lucide-icon>
                        <span>Mật khẩu xác nhận không khớp.</span>
                      </p>
                    }
                  </div>

                  <!-- Action Button -->
                  <div class="pt-3">
                    <button
                      type="submit"
                      [disabled]="passwordForm.invalid || passwordsMismatch() || !isPasswordStrong() || settingsService.passwordSaving()"
                      class="inline-flex items-center gap-2 px-6 py-2.5 rounded-full text-xs font-semibold text-white bg-[#246B4A] hover:bg-[#1B5338] transition-colors disabled:opacity-40 disabled:cursor-not-allowed shadow-2xs cursor-pointer"
                    >
                      @if (settingsService.passwordSaving()) {
                        <div class="w-3.5 h-3.5 border-2 border-white/30 border-t-white rounded-full animate-spin"></div>
                        <span>Đang cập nhật...</span>
                      } @else {
                        <lucide-icon name="lock" [size]="13"></lucide-icon>
                        <span>Cập nhật mật khẩu mới</span>
                      }
                    </button>
                  </div>
                </form>
              </section>

              <!-- GDPR Data Export Card -->
              <section class="bg-white rounded-2xl border border-[#EAE8E7] p-6 sm:p-8 shadow-xs space-y-4">
                <div class="border-b border-[#EAE8E7] pb-4">
                  <span class="text-[11px] font-mono uppercase tracking-widest text-[#246B4A] font-semibold">
                    Quyền Chuyển Đổi Dữ Liệu
                  </span>
                  <h2 class="text-xl sm:text-2xl font-serif font-bold text-[#1B1C1C] tracking-tight mt-1">
                    Xuất Dữ Liệu Cá Nhân (GDPR Điều 20)
                  </h2>
                  <p class="text-xs sm:text-sm text-[#656464] mt-1">
                    Tải về toàn bộ hồ sơ người học, lịch sử phiên tập trung Pomodoro và cấu hình thời gian rảnh dưới định dạng tệp JSON mở.
                  </p>
                </div>

                @if (exportError(); as errMsg) {
                  <div
                    role="alert"
                    data-testid="gdpr-export-error"
                    class="p-3.5 rounded-xl border border-rose-200 bg-rose-50/70 flex items-start gap-2.5 text-xs text-rose-900"
                  >
                    <lucide-icon name="alert-triangle" [size]="15" class="text-[#BA1A1A] shrink-0 mt-0.5"></lucide-icon>
                    <span>{{ errMsg }}</span>
                  </div>
                }

                <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-4 p-4 rounded-xl border border-[#EAE8E7] bg-[#FBF9F8]">
                  <div class="space-y-0.5">
                    <div class="text-xs font-semibold text-[#1B1C1C]">Gói dữ liệu hoàn chỉnh (JSON format)</div>
                    <p class="text-[11px] text-[#656464]">Bao gồm thông tin hồ sơ, lộ trình học tập, phiên học và thống kê từ máy chủ.</p>
                  </div>
                  <button
                    type="button"
                    data-testid="gdpr-export-btn"
                    [disabled]="exportLoading()"
                    (click)="onExportData()"
                    class="inline-flex items-center gap-2 px-4 py-2.5 rounded-full text-xs font-semibold bg-white border border-[#EAE8E7] text-[#1B1C1C] hover:border-[#246B4A] hover:text-[#246B4A] transition-colors shadow-2xs cursor-pointer self-start sm:self-auto shrink-0 disabled:opacity-50 disabled:cursor-not-allowed"
                  >
                    @if (exportLoading()) {
                      <div class="w-3.5 h-3.5 border-2 border-[#246B4A]/30 border-t-[#246B4A] rounded-full animate-spin"></div>
                      <span>Đang xuất dữ liệu...</span>
                    } @else {
                      <lucide-icon name="download" [size]="13"></lucide-icon>
                      <span>Tải xuống dữ liệu (JSON)</span>
                    }
                  </button>
                </div>
              </section>

              <!-- Account Deletion Danger Zone -->
              <section class="bg-white rounded-2xl border border-rose-200 p-6 sm:p-8 shadow-xs space-y-6">
                <div class="border-b border-rose-100 pb-4">
                  <span class="text-[11px] font-mono uppercase tracking-widest text-[#BA1A1A] font-semibold">
                    Khu Vực Nguy Hiểm
                  </span>
                  <h2 class="text-xl sm:text-2xl font-serif font-bold text-[#1B1C1C] tracking-tight mt-1">
                    Đóng & Xóa Vĩnh Viễn Tài Khoản (GDPR Điều 17)
                  </h2>
                  <p class="text-xs sm:text-sm text-[#656464] mt-1">
                    Thực thi quyền được lãng quên. Toàn bộ thông tin định danh (PII), tiến trình học tập và liên kết WebCal sẽ bị hủy vĩnh viễn.
                  </p>
                </div>

                <div class="rounded-xl border border-rose-200 bg-rose-50/60 p-4 text-xs text-rose-900 space-y-1">
                  <div class="flex items-center gap-2 font-semibold">
                    <lucide-icon name="alert-triangle" [size]="14" class="text-rose-700"></lucide-icon>
                    <span>Cảnh báo hành động không thể hoàn tác:</span>
                  </div>
                  <p class="leading-relaxed">
                    Khi tài khoản bị xóa, toàn bộ dữ liệu lộ trình học, số liệu Pomodoro và lịch rảnh sẽ bị xóa vĩnh viễn khỏi máy chủ.
                  </p>
                </div>

                <div
                  data-testid="delete-account-unavailable-notice"
                  role="status"
                  class="rounded-xl border border-amber-200 bg-amber-50/70 p-4 text-xs text-amber-900 space-y-1"
                >
                  <div class="font-semibold">Tính năng đang được phát triển (FR-PROFILE-002)</div>
                  <p class="leading-relaxed">
                    Chức năng xóa tài khoản tự động theo GDPR Điều 17 hiện đang được hoàn thiện ở phía máy chủ và chưa khả dụng. Vui lòng quay lại sau khi dịch vụ hỗ trợ chính thức.
                  </p>
                </div>

                <div class="flex justify-end pt-2">
                  <button
                    type="button"
                    data-testid="delete-account-btn"
                    [disabled]="true"
                    aria-disabled="true"
                    (click)="onRequestDeleteAccount()"
                    class="inline-flex items-center gap-2 px-5 py-2.5 rounded-full text-xs font-semibold text-white bg-[#BA1A1A] transition-colors shadow-2xs disabled:opacity-50 disabled:cursor-not-allowed"
                  >
                    <lucide-icon name="trash-2" [size]="13"></lucide-icon>
                    <span>Yêu cầu xóa tài khoản vĩnh viễn (Chưa khả dụng)</span>
                  </button>
                </div>
              </section>

            </div>
          }

        </main>

      </div>
    </div>
  `,
})
export class SettingsPageComponent implements OnInit, OnDestroy {
  readonly settingsService = inject(SettingsService);
  readonly calendarService = inject(CalendarIntegrationService);
  private readonly billingService = inject(BillingService);
  private readonly authService = inject(AuthService);
  private readonly destroyRef = inject(DestroyRef);
  private readonly fb = inject(FormBuilder);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly appToast = inject(AppToastService);
  private readonly confirmationService = inject(ConfirmationService, { optional: true });

  readonly preferences = this.settingsService.preferences;
  readonly quota = this.settingsService.quota;
  readonly quotaLoading = this.settingsService.quotaLoading;
  readonly quotaError = this.settingsService.quotaError;
  readonly webcalStatus = this.settingsService.webcalStatus;
  readonly webcalUrl = this.settingsService.webcalUrl;
  readonly webcalLoading = this.settingsService.webcalLoading;
  readonly webcalError = this.settingsService.webcalError;
  readonly exportLoading = this.settingsService.exportLoading;
  readonly exportError = this.settingsService.exportError;

  readonly hasLoadedProfile = computed<boolean>(() => Boolean(this.settingsService.profile?.()));
  readonly profileLoading = computed<boolean>(() => this.settingsService.profileLoading?.() ?? false);
  readonly profileError = computed<string | null>(() => this.settingsService.profileError?.() ?? null);
  readonly notificationPrefsSaving = computed<boolean>(
    () => this.settingsService.notificationPrefsSaving?.() ?? false,
  );
  readonly notificationPrefsError = computed<string | null>(
    () => this.settingsService.notificationPrefsError?.() ?? null,
  );
  readonly notificationPrefsSaved = computed<boolean>(
    () => this.settingsService.notificationPrefsSaved?.() ?? false,
  );
  readonly notificationPreferences = computed<NotificationPreferencesDTO>(() => {
    const prefs = this.settingsService.profile?.()?.notification_preferences;
    return {
      overdue_task_alerts: prefs?.overdue_task_alerts ?? true,
      dormant_roadmap_reminders: prefs?.dormant_roadmap_reminders ?? true,
    };
  });

  readonly billingConfig = signal<BillingConfigResponseDTO | null>(null);
  readonly billingTransactions = signal<PaymentTransactionDTO[]>([]);
  readonly transactionsLoading = signal<boolean>(false);
  readonly transactionsError = signal<string | null>(null);
  readonly cancellingTxId = signal<string | null>(null);

  readonly activeTab = signal<SettingsTab>('general');
  readonly returnUrl = signal<string | null>(null);
  readonly autoOpen = signal<boolean>(false);
  private queryParamsSub?: Subscription;

  readonly userTier = computed<string>(() => {
    return (this.authService.currentUser()?.tier || 'FREE').toUpperCase();
  });

  readonly isPremiumUser = computed<boolean>(() => {
    return this.userTier() === 'PREMIUM' || this.userTier() === 'PRO';
  });

  readonly userTimezone = computed<string>(() => {
    const profileTz = this.settingsService.profile?.()?.timezone;
    return profileTz && profileTz.trim().length > 0 ? profileTz : 'Asia/Ho_Chi_Minh';
  });

  readonly premiumExpiresAt = computed<string | null>(() => {
    return (
      this.settingsService.profile?.()?.premium_expires_at ??
      this.authService.currentUser()?.premiumExpiresAt ??
      null
    );
  });

  readonly formattedPremiumExpiry = computed<string | null>(() => {
    const iso = this.premiumExpiresAt();
    return iso ? this.formatDateInUserTimezone(iso) : null;
  });

  readonly quotaUsagePercent = computed<number>(() => {
    const q = this.quota();
    if (!q || q.monthly_limit <= 0) {
      return 0;
    }
    return Math.max(0, Math.min(100, (q.used_calls / q.monthly_limit) * 100));
  });

  // Password Strength Indicators
  readonly hasMinLength = signal(false);
  readonly hasUpper = signal(false);
  readonly hasLower = signal(false);
  readonly hasNumberOrSpecial = signal(false);
  private passwordSub?: Subscription;

  passwordForm: FormGroup = this.fb.group({
    current_password: ['', [Validators.required]],
    new_password: ['', [Validators.required, Validators.minLength(8)]],
    confirm_password: ['', [Validators.required]],
  });

  ngOnInit(): void {
    this.calendarService.checkUrlCallback(this.route, this.router);
    this.calendarService.loadStatus().subscribe();
    void this.settingsService.loadQuota();
    void this.settingsService.loadWebcalStatus();
    void this.settingsService.loadProfile?.();
    this.loadBillingConfig();
    this.loadBillingTransactions();

    const snapshotParams = this.route.snapshot.queryParamMap;
    const initialReturnUrl = snapshotParams.get('returnUrl');
    if (initialReturnUrl) {
      this.returnUrl.set(initialReturnUrl);
    }
    const initialAutoOpen = snapshotParams.get('autoOpen');
    if (initialAutoOpen === 'true') {
      this.autoOpen.set(true);
    }

    const initialFocus = snapshotParams.get('focus');
    const initialTab = this.resolveTabParam(snapshotParams.get('tab'));
    if (initialFocus === 'calendar') {
      this.activeTab.set('calendar');
      setTimeout(() => this.scrollToGoogleCalendarSection(), 100);
    } else if (initialTab) {
      this.activeTab.set(initialTab);
    }

    this.queryParamsSub = this.route.queryParamMap.subscribe((params) => {
      const rUrl = params.get('returnUrl');
      if (rUrl !== null) {
        this.returnUrl.set(rUrl);
      }
      const aOpen = params.get('autoOpen');
      if (aOpen !== null) {
        this.autoOpen.set(aOpen === 'true');
      }

      if (params.get('focus') === 'calendar') {
        this.activeTab.set('calendar');
        setTimeout(() => this.scrollToGoogleCalendarSection(), 100);
        return;
      }

      if (params.has('calendar_connected')) {
        this.activeTab.set('calendar');
        return;
      }
      const tab = this.resolveTabParam(params.get('tab'));
      if (tab) {
        if (tab !== this.activeTab()) {
          this.activeTab.set(tab);
        }
      } else if (!params.has('focus') && !params.has('returnUrl') && !params.has('calendar_connected')) {
        if (this.activeTab() !== 'general') {
          this.activeTab.set('general');
        }
      }
    });

    this.passwordSub = this.passwordForm.get('new_password')?.valueChanges.subscribe(() => {
      this.checkPasswordStrength();
    });
  }

  ngOnDestroy(): void {
    this.queryParamsSub?.unsubscribe();
    this.passwordSub?.unsubscribe();
  }

  private isValidTab(tab: string): tab is SettingsTab {
    return ['general', 'ai', 'calendar', 'security'].includes(tab);
  }

  private resolveTabParam(rawTab: string | null): SettingsTab | null {
    if (!rawTab) {
      return null;
    }
    if (rawTab === 'billing') {
      return 'ai';
    }
    return this.isValidTab(rawTab) ? rawTab : null;
  }

  setTab(tab: SettingsTab): void {
    this.activeTab.set(tab);
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { tab },
      queryParamsHandling: 'merge',
    });
  }

  onTabKeydown(event: KeyboardEvent, currentTab: SettingsTab): void {
    const tabs: SettingsTab[] = ['general', 'ai', 'calendar', 'security'];
    const idx = tabs.indexOf(currentTab);
    if (event.key === 'ArrowRight' || event.key === 'ArrowDown') {
      event.preventDefault();
      const nextTab = tabs[(idx + 1) % tabs.length];
      this.setTab(nextTab);
      document.getElementById(`tab-${nextTab}`)?.focus();
    } else if (event.key === 'ArrowLeft' || event.key === 'ArrowUp') {
      event.preventDefault();
      const prevTab = tabs[(idx - 1 + tabs.length) % tabs.length];
      this.setTab(prevTab);
      document.getElementById(`tab-${prevTab}`)?.focus();
    }
  }

  onConnectGoogleCalendar(): void {
    let returnTo = '/settings?tab=calendar';
    if (this.returnUrl()) {
      const encodedReturn = encodeURIComponent(this.returnUrl()!);
      returnTo += `&returnUrl=${encodedReturn}&autoOpen=${this.autoOpen()}`;
    }
    this.calendarService.connectGoogleCalendar(returnTo);
  }

  continueToRoadmap(): void {
    const dest = this.returnUrl() || '/roadmaps';
    let targetUrl = dest;
    if (this.autoOpen() && !targetUrl.includes('autoOpen=')) {
      const separator = targetUrl.includes('?') ? '&' : '?';
      targetUrl = `${targetUrl}${separator}autoOpen=true`;
    }
    void this.router.navigateByUrl(targetUrl);
  }

  scrollToGoogleCalendarSection(): void {
    const el = document.getElementById('google-calendar-section');
    if (el && typeof el.scrollIntoView === 'function') {
      el.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  }

  onDisconnectGoogleCalendar(): void {
    const executeDisconnect = (): void => {
      this.calendarService.disconnectGoogleCalendar().subscribe();
    };

    if (this.confirmationService) {
      this.confirmationService.confirm({
        message:
          'Bạn có chắc chắn muốn ngắt kết nối Google Calendar? Các sự kiện học tập tương lai sẽ không còn được tự động đồng bộ.',
        header: 'Xác nhận ngắt kết nối',
        icon: 'pi pi-exclamation-triangle',
        acceptLabel: 'Ngắt kết nối',
        rejectLabel: 'Giữ liên kết',
        acceptButtonStyleClass: 'p-button-danger',
        accept: executeDisconnect,
      });
      return;
    }

    executeDisconnect();
  }

  scrollToSection(event: Event, sectionId: string): void {
    event.preventDefault();
    const el = document.getElementById(sectionId);
    if (el) {
      el.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  }

  updatePreference<K extends keyof ReturnType<typeof this.preferences>>(
    key: K,
    val: ReturnType<typeof this.preferences>[K]
  ): void {
    this.settingsService.savePreferences({ [key]: val });
    this.appToast.success(
      'Đã lưu tùy chọn',
      'Tùy chọn học tập đã được cập nhật thành công.',
      { life: 2500 },
    );
  }

  reloadQuota(): void {
    void this.settingsService.loadQuota();
  }

  reloadProfile(): void {
    void this.settingsService.loadProfile?.();
  }

  async onToggleEmailNotification(key: keyof NotificationPreferencesDTO): Promise<void> {
    if (this.notificationPrefsSaving()) {
      return;
    }
    const current = this.notificationPreferences();
    const nextPrefs: NotificationPreferencesDTO = {
      ...current,
      [key]: !current[key],
    };
    const updated = await this.settingsService.updateNotificationPreferences(nextPrefs, {
      fullName: this.authService.currentUser()?.fullName,
      timezone: this.userTimezone(),
    });
    if (updated) {
      this.appToast.success(
        'Đã lưu tùy chọn email',
        'Cài đặt thông báo qua email đã được cập nhật.',
        { life: 2500 },
      );
      return;
    }
    this.appToast.error(
      'Không thể lưu tùy chọn email',
      this.notificationPrefsError() ||
        'Không thể cập nhật thông báo qua email. Vui lòng thử lại.',
      { life: 4000 },
    );
  }

  loadBillingConfig(): void {
    this.billingService
      .getBillingConfig()
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (cfg) => this.billingConfig.set(cfg),
        error: () => {
          // Fail-closed to Free Beta notice when config is unreachable
        },
      });
  }

  loadBillingTransactions(): void {
    this.transactionsLoading.set(true);
    this.transactionsError.set(null);

    this.billingService
      .listTransactions()
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (list) => {
          this.billingTransactions.set(list);
          this.transactionsLoading.set(false);
        },
        error: () => {
          this.transactionsLoading.set(false);
          this.transactionsError.set('Không thể tải lịch sử giao dịch thanh toán. Vui lòng thử lại.');
        },
      });
  }

  onUpgradePlan(): void {
    const cfg = this.billingConfig();
    if (cfg?.checkout_enabled) {
      void this.router.navigate(['/checkout']);
      return;
    }
    if (cfg?.release_mode === 'FREE_BETA') {
      this.appToast.info(
        'Gói dịch vụ (Free Beta)',
        cfg.status_message ||
          'FocusFlow đang trong giai đoạn Free Beta — gói Premium sẽ sớm mở bán.',
        { life: 4000 },
      );
      return;
    }
    void this.router.navigate(['/checkout']);
  }

  onCancelPendingTransaction(tx: PaymentTransactionDTO): void {
    if (tx.status !== 'PENDING' || this.cancellingTxId() !== null) {
      return;
    }

    const executeCancel = () => {
      this.cancellingTxId.set(tx.id);
      this.billingService
        .cancelTransaction(tx.id)
        .pipe(takeUntilDestroyed(this.destroyRef))
        .subscribe({
          next: (updated) => {
            this.cancellingTxId.set(null);
            this.billingTransactions.update((items) =>
              items.map((item) => (item.id === updated.id ? updated : item)),
            );
            this.appToast.info(
              'Đã hủy đơn thanh toán',
              `Đơn ${tx.transaction_ref} đã được chuyển sang trạng thái Đã hủy.`,
              { life: 3500 },
            );
          },
          error: () => {
            this.cancellingTxId.set(null);
            this.appToast.error(
              'Không thể hủy đơn',
              'Đơn thanh toán có thể đã thay đổi trạng thái. Vui lòng làm mới danh sách.',
              { life: 4000 },
            );
          },
        });
    };

    if (this.confirmationService) {
      this.confirmationService.confirm({
        message: `Bạn có chắc chắn muốn hủy đơn thanh toán ${tx.transaction_ref} không?`,
        header: 'Hủy đơn thanh toán',
        icon: 'pi pi-exclamation-triangle',
        acceptLabel: 'Hủy đơn',
        rejectLabel: 'Giữ lại',
        acceptButtonStyleClass: 'p-button-danger',
        accept: executeCancel,
      });
      return;
    }
    executeCancel();
  }

  formatDateInUserTimezone(isoDate: string): string {
    const parsed = new Date(isoDate);
    if (Number.isNaN(parsed.getTime())) {
      return isoDate;
    }
    try {
      return new Intl.DateTimeFormat('vi-VN', {
        timeZone: this.userTimezone(),
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
      }).format(parsed);
    } catch {
      return new Intl.DateTimeFormat('vi-VN', {
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
      }).format(parsed);
    }
  }

  billingPlanLabel(planCode: string): string {
    return planCode === 'PREMIUM_YEARLY' ? 'Premium Hàng Năm' : 'Premium Hàng Tháng';
  }

  billingMethodLabel(method: BillingPaymentMethod): string {
    switch (method) {
      case 'VIETQR':
        return 'VietQR';
      case 'MOMO':
        return 'Ví MoMo';
      case 'VNPAY':
        return 'VNPay';
    }
  }

  txStatusLabel(status: string): string {
    switch ((status || '').toUpperCase()) {
      case 'PAID':
      case 'COMPLETED':
        return 'Đã thanh toán';
      case 'PENDING':
        return 'Đang chờ';
      case 'EXPIRED':
        return 'Hết hạn';
      case 'FAILED':
        return 'Thất bại';
      case 'CANCELLED':
        return 'Đã hủy';
      default:
        return status;
    }
  }

  txStatusSeverity(
    status: string,
  ): 'success' | 'info' | 'warn' | 'danger' | 'secondary' | 'contrast' {
    switch ((status || '').toUpperCase()) {
      case 'PAID':
      case 'COMPLETED':
        return 'success';
      case 'PENDING':
        return 'warn';
      case 'EXPIRED':
      case 'FAILED':
        return 'danger';
      default:
        return 'secondary';
    }
  }

  txStatusIcon(status: string): string {
    switch ((status || '').toUpperCase()) {
      case 'PAID':
      case 'COMPLETED':
        return 'pi pi-check-circle';
      case 'PENDING':
        return 'pi pi-clock';
      case 'EXPIRED':
      case 'FAILED':
        return 'pi pi-times-circle';
      default:
        return 'pi pi-ban';
    }
  }

  reloadWebcalStatus(): void {
    void this.settingsService.loadWebcalStatus();
  }

  async onCopyWebcalUrl(): Promise<void> {
    const url = this.webcalUrl();
    if (!url) {
      return;
    }
    try {
      await navigator.clipboard.writeText(url);
      this.appToast.success(
        'Đã sao chép liên kết',
        'Địa chỉ WebCal feed đã được lưu vào bộ nhớ tạm.',
        { life: 3000 },
      );
    } catch {
      this.appToast.warn(
        'Sao chép thủ công',
        'Hãy chọn và sao chép trực tiếp từ ô nhập liệu.',
        { life: 4000 },
      );
    }
  }

  onCreateWebcalToken(): void {
    void this.executeRotateWebcal();
  }

  onResetWebcalToken(): void {
    const runRotate = (): void => {
      void this.executeRotateWebcal();
    };

    if (this.confirmationService) {
      this.confirmationService.confirm({
        message: 'Đặt lại token sẽ vô hiệu hóa tất cả các ứng dụng lịch đang đồng bộ. Bạn có chắc chắn muốn tiếp tục?',
        header: 'Đặt lại WebCal Token',
        icon: 'pi pi-refresh',
        acceptLabel: 'Xác nhận tạo mới',
        rejectLabel: 'Hủy',
        accept: runRotate,
      });
      return;
    }

    runRotate();
  }

  onRevokeWebcalToken(): void {
    const runRevoke = (): void => {
      void this.executeRevokeWebcal();
    };

    if (this.confirmationService) {
      this.confirmationService.confirm({
        message: 'Thu hồi liên kết sẽ ngắt đồng bộ tất cả ứng dụng lịch đang dùng URL WebCal hiện tại. Bạn có chắc chắn?',
        header: 'Thu hồi liên kết WebCal',
        icon: 'pi pi-exclamation-triangle',
        acceptLabel: 'Thu hồi liên kết',
        rejectLabel: 'Hủy',
        acceptButtonStyleClass: 'p-button-danger',
        accept: runRevoke,
      });
      return;
    }

    runRevoke();
  }

  private async executeRotateWebcal(): Promise<void> {
    const res = await this.settingsService.rotateWebcalToken();
    if (!res) {
      const err = this.webcalError();
      if (err) {
        this.appToast.error('Không thể tạo liên kết WebCal', err, { life: 4500 });
      }
      return;
    }
    this.appToast.success(
      'Đã tạo liên kết WebCal mới',
      'Liên kết chỉ hiển thị một lần. Hãy sao chép và cập nhật vào ứng dụng lịch của bạn.',
      { life: 4500 },
    );
  }

  private async executeRevokeWebcal(): Promise<void> {
    const ok = await this.settingsService.revokeWebcalToken();
    if (!ok) {
      const err = this.webcalError();
      if (err) {
        this.appToast.error('Không thể thu hồi liên kết WebCal', err, { life: 4500 });
      }
      return;
    }
    this.appToast.info(
      'Đã thu hồi liên kết WebCal',
      'Liên kết WebCal cũ đã bị vô hiệu hóa hoàn toàn.',
      { life: 4000 },
    );
  }

  async onExportData(): Promise<void> {
    const snapshot = await this.settingsService.exportAccountData();
    if (!snapshot) {
      this.appToast.error(
        'Lỗi xuất dữ liệu',
        this.exportError() ||
          'Không thể xuất dữ liệu cá nhân lúc này. Vui lòng thử lại sau.',
        { life: 5000 },
      );
      return;
    }

    const blob = new Blob([JSON.stringify(snapshot, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    const dateStamp = (snapshot.exported_at || new Date().toISOString()).slice(0, 10);
    a.href = url;
    a.download = `focusflow-account-export-${dateStamp}.json`;
    a.click();
    URL.revokeObjectURL(url);
    this.appToast.success(
      'Đã xuất dữ liệu',
      'Tệp JSON chứa toàn bộ dữ liệu học tập cá nhân từ máy chủ đã được tải về.',
      { life: 4000 },
    );
  }

  checkPasswordStrength(): void {
    const pwd = this.passwordForm.get('new_password')?.value || '';
    this.hasMinLength.set(pwd.length >= 8);
    this.hasUpper.set(/[A-Z]/.test(pwd));
    this.hasLower.set(/[a-z]/.test(pwd));
    this.hasNumberOrSpecial.set(/[0-9!@#$%^&*()_+\-=[\]{};':"\\|,.<>/?]/.test(pwd));
  }

  isPasswordStrong(): boolean {
    return (
      this.hasMinLength() &&
      this.hasUpper() &&
      this.hasLower() &&
      this.hasNumberOrSpecial()
    );
  }

  passwordsMismatch(): boolean {
    const newPwd = this.passwordForm.get('new_password')?.value;
    const confirmPwd = this.passwordForm.get('confirm_password')?.value;
    if (!confirmPwd) return false;
    return newPwd !== confirmPwd;
  }

  async onChangePassword(): Promise<void> {
    if (this.passwordForm.invalid) {
      this.passwordForm.markAllAsTouched();
      this.appToast.warn(
        'Thông tin chưa hợp lệ',
        'Vui lòng nhập đầy đủ mật khẩu hiện tại, mật khẩu mới và xác nhận mật khẩu.',
      );
      return;
    }
    if (!this.isPasswordStrong()) {
      this.passwordForm.markAllAsTouched();
      this.appToast.warn(
        'Mật khẩu chưa đủ mạnh',
        'Mật khẩu mới cần tối thiểu 8 ký tự, gồm chữ hoa, chữ thường và số hoặc ký tự đặc biệt.',
      );
      return;
    }
    if (this.passwordsMismatch()) {
      this.passwordForm.markAllAsTouched();
      this.appToast.warn(
        'Mật khẩu không khớp',
        'Mật khẩu xác nhận không trùng khớp với mật khẩu mới.',
      );
      return;
    }

    const { current_password, new_password } = this.passwordForm.value;
    try {
      await this.settingsService.changePassword({
        current_password,
        new_password,
      });
      this.passwordForm.reset();
      this.hasMinLength.set(false);
      this.hasUpper.set(false);
      this.hasLower.set(false);
      this.hasNumberOrSpecial.set(false);

      this.appToast.success(
        'Đổi mật khẩu thành công',
        'Mật khẩu đã được cập nhật và email xác nhận bảo mật đã được gửi đến hộp thư của bạn. Mọi phiên đăng nhập cũ đã được thu hồi.',
        { life: 5000 },
      );
    } catch {
      this.appToast.error(
        'Lỗi đổi mật khẩu',
        'Mật khẩu hiện tại không chính xác hoặc không đáp ứng tiêu chuẩn an toàn.',
        { life: 5000 },
      );
    }
  }

  onRequestDeleteAccount(): void {
    // FR-PROFILE-002 (GDPR Điều 17): backend deletion endpoint is not yet implemented.
    // Intentionally disabled so the UI never fakes submission or opens a misleading confirmation dialog.
    return;
  }
}
