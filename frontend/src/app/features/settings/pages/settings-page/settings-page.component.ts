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
  ArrowLeft,
  ArrowRight,
  Ban,
  Volume2,
  VolumeX,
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
} from 'lucide-angular';
import { ConfirmationService } from 'primeng/api';
import { AppToastService } from '@core/services/app-toast.service';
import { TagModule } from 'primeng/tag';
import { SettingsService } from '../../data/settings.service';
import { AuthService } from '@core/services/auth.service';
import {
  BillingConfigResponseDTO,
  BillingPaymentMethod,
  BillingService,
  PaymentTransactionDTO,
} from '@core/services/billing.service';
import { CalendarIntegrationService } from '@core/services/calendar-integration.service';
import { PageHeaderComponent } from '@shared/ui/page-header/page-header.component';
import { formatVnd } from '@shared/utils/currency.util';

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
    PageHeaderComponent,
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
        ArrowLeft,
        ArrowRight,
        Ban,
        Volume2,
        VolumeX,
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
      }),
    },
  ],
  templateUrl: './settings-page.component.html',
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

  readonly formatVnd = formatVnd;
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
    void this.settingsService.loadPrivacySettings?.();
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

  isPendingExpired(tx: PaymentTransactionDTO): boolean {
    if ((tx.status || '').toUpperCase() !== 'PENDING' || !tx.expires_at) {
      return false;
    }
    const expiresMs = Date.parse(tx.expires_at);
    return !Number.isNaN(expiresMs) && expiresMs <= Date.now();
  }

  billingMethodLabel(method: BillingPaymentMethod): string {
    switch (method) {
      case 'VIETQR':
        return 'VietQR';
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
        return 'check-circle-2';
      case 'PENDING':
        return 'clock';
      case 'EXPIRED':
      case 'FAILED':
        return 'x-circle';
      default:
        return 'ban';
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
        'Liên kết đồng bộ lịch đã được lưu vào bộ nhớ tạm.',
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
        message: 'Đặt lại liên kết sẽ ngắt kết nối tất cả ứng dụng lịch đang đồng bộ. Bạn có chắc chắn muốn tiếp tục?',
        header: 'Đặt lại liên kết đồng bộ lịch',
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
        message: 'Thu hồi liên kết sẽ ngắt đồng bộ tất cả ứng dụng lịch đang dùng liên kết hiện tại. Bạn có chắc chắn?',
        header: 'Thu hồi liên kết đồng bộ lịch',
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
      return;
    }
    this.appToast.success(
      'Đã tạo liên kết đồng bộ lịch mới',
      'Liên kết chỉ hiển thị một lần. Hãy sao chép và cập nhật vào ứng dụng lịch của bạn.',
      { life: 4500 },
    );
  }

  private async executeRevokeWebcal(): Promise<void> {
    const ok = await this.settingsService.revokeWebcalToken();
    if (!ok) {
      return;
    }
    this.appToast.info(
      'Đã thu hồi liên kết đồng bộ lịch',
      'Liên kết cũ đã bị vô hiệu hóa hoàn toàn.',
      { life: 4000 },
    );
  }

  async onExportData(): Promise<void> {
    const snapshot = await this.settingsService.exportAccountData();
    if (!snapshot) {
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
        'Mật khẩu đã được cập nhật. Mọi phiên đăng nhập cũ đã được thu hồi.',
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

  readonly confirmPurgeAiMemory = signal(false);
  readonly deleteAuthMode = signal<'password' | 'otp'>('password');
  readonly deletePassword = signal('');
  readonly deleteOtpCode = signal('');
  readonly deleteOtpSending = signal(false);
  readonly deleteOtpSent = signal(false);
  readonly deleteConfirmed = signal(false);
  readonly deleting = signal(false);
  readonly deleteError = signal<string | null>(null);

  formatConsentPurpose(purpose: string): string {
    switch (purpose) {
      case 'TERMS_PRIVACY':
        return 'Điều khoản dịch vụ & Chính sách bảo vệ dữ liệu cá nhân';
      case 'AGE_16_PLUS':
        return 'Xác nhận đủ 16 tuổi trở lên';
      case 'ANALYTICS':
        return 'Phân tích ẩn danh cải thiện sản phẩm';
      case 'LEARNER_MEMORY':
        return 'Cá nhân hóa AI & bộ nhớ học tập';
      case 'PROCESSING_RESTRICTION':
        return 'Hạn chế xử lý dữ liệu cá nhân';
      default:
        return purpose;
    }
  }

  async onTogglePrivacy(
    field: 'learner_memory_enabled' | 'analytics_consent_enabled' | 'processing_restricted',
    value: boolean,
  ): Promise<void> {
    const updated = await this.settingsService.updatePrivacySettings({ [field]: value });
    if (updated) {
      this.appToast.success('Đã cập nhật cài đặt quyền riêng tư.');
    }
  }

  async onConfirmPurgeAiMemory(): Promise<void> {
    const result = await this.settingsService.purgeAiMemory();
    this.confirmPurgeAiMemory.set(false);
    if (result) {
      this.appToast.success(
        'Đã xóa bộ nhớ AI',
        `Đã xóa ${result.deleted_memory_items} mục ghi nhớ và ${result.deleted_concept_masteries} chỉ số nắm vững khái niệm.`,
      );
    }
  }

  async onRequestDeleteOtp(): Promise<void> {
    if (this.deleteOtpSending()) {
      return;
    }
    this.deleteOtpSending.set(true);
    this.deleteError.set(null);
    try {
      await this.settingsService.requestDeleteAccountOtp();
      this.deleteOtpSent.set(true);
      this.appToast.info('Đã gửi mã OTP', 'Vui lòng kiểm tra email để lấy mã xác nhận 6 chữ số.');
    } catch (err: unknown) {
      const detail = (err as { error?: { detail?: unknown } })?.error?.detail;
      this.deleteError.set(
        typeof detail === 'string'
          ? detail
          : 'Không thể gửi mã OTP lúc này. Vui lòng thử lại sau.',
      );
    } finally {
      this.deleteOtpSending.set(false);
    }
  }

  canDeleteAccount(): boolean {
    if (!this.deleteConfirmed() || this.deleting()) {
      return false;
    }
    if (this.deleteAuthMode() === 'otp') {
      return this.deleteOtpCode().trim().length === 6;
    }
    return this.deletePassword().length > 0;
  }

  async onRequestDeleteAccount(): Promise<void> {
    if (!this.canDeleteAccount()) {
      return;
    }
    this.deleting.set(true);
    this.deleteError.set(null);
    try {
      const payload =
        this.deleteAuthMode() === 'otp'
          ? {
              otp_code: this.deleteOtpCode().trim(),
              confirm_permanent_deletion: true,
            }
          : {
              current_password: this.deletePassword(),
              confirm_permanent_deletion: true,
            };
      await this.settingsService.deleteAccount(payload);
      this.deletePassword.set('');
      this.deleteOtpCode.set('');
      this.authService.signOut();
      await this.router.navigate(['/sign-in']);
    } catch (err: unknown) {
      const detail = (err as { error?: { detail?: unknown } })?.error?.detail;
      this.deleteError.set(
        typeof detail === 'string' ? detail : 'Không thể xóa tài khoản. Vui lòng thử lại.',
      );
    } finally {
      this.deleting.set(false);
    }
  }
}
