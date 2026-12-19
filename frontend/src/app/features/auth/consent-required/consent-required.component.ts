import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  computed,
  inject,
  signal,
} from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { NavigationEnd, Router, RouterLink } from '@angular/router';
import { takeUntilDestroyed, toSignal } from '@angular/core/rxjs-interop';
import { HttpErrorResponse } from '@angular/common/http';
import { filter, map } from 'rxjs';
import { Dialog } from 'primeng/dialog';
import { AuthService } from '../../../core/services/auth.service';
import { AppToastService } from '../../../core/services/app-toast.service';
import { parseHttpErrorMessage } from '../../../core/utils/error-parser.util';
import { DEFAULT_POLICY_VERSION } from '../../../models/auth.interface';
import { AuthNoticeBannerComponent } from '../shared';

const EXEMPT_CONSENT_ROUTES = new Set<string>(['/privacy', '/terms', '/sign-in', '/sign-up']);

function stripUrlQueryAndFragment(url: string): string {
  return url.split(/[?#]/, 1)[0] || '/';
}

@Component({
  selector: 'ff-consent-required-dialog',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [ReactiveFormsModule, RouterLink, Dialog, AuthNoticeBannerComponent],
  template: `
    <p-dialog
      [visible]="shouldShow()"
      [modal]="true"
      [closable]="false"
      [closeOnEscape]="false"
      [dismissableMask]="false"
      [draggable]="false"
      [resizable]="false"
      [style]="{ width: 'min(92vw, 32rem)' }"
      header="Hoàn tất đồng ý dữ liệu cá nhân"
      data-testid="consent-required-dialog"
    >
      <p class="m-0 mb-4 font-sans text-sm leading-relaxed text-secondary">
        Để tiếp tục sử dụng FocusFlow theo Luật Bảo vệ dữ liệu cá nhân (91/2025/QH15), vui lòng xác nhận các mục dưới đây.
      </p>

      @if (errorMessage()) {
        <app-auth-notice-banner type="error" [message]="errorMessage()" />
      }

      <form [formGroup]="consentForm" (ngSubmit)="submit()" class="space-y-4 mt-4">
        <label class="flex items-start gap-2.5 cursor-pointer select-none">
          <input
            type="checkbox"
            formControlName="termsPrivacyAccepted"
            data-testid="consent-gate-terms"
            class="w-4 h-4 mt-0.5 rounded border-outline-variant text-on-surface focus:ring-0 focus:ring-offset-0 bg-surface-container-lowest transition-colors cursor-pointer shrink-0 accent-[#111111]"
          />
          <span class="font-sans text-[13px] sm:text-sm text-secondary hover:text-on-surface transition-colors leading-snug">
            Tôi đã đọc và đồng ý với
            <a
              routerLink="/terms"
              target="_blank"
              rel="noopener noreferrer"
              class="font-medium text-on-surface underline underline-offset-2 hover:text-primary"
            >Điều khoản dịch vụ</a>
            và
            <a
              routerLink="/privacy"
              target="_blank"
              rel="noopener noreferrer"
              class="font-medium text-on-surface underline underline-offset-2 hover:text-primary"
            >Chính sách bảo vệ dữ liệu cá nhân</a>.
            <span class="text-error" aria-hidden="true">*</span>
          </span>
        </label>

        <label class="flex items-start gap-2.5 cursor-pointer select-none">
          <input
            type="checkbox"
            formControlName="ageConfirmed16Plus"
            data-testid="consent-gate-age"
            class="w-4 h-4 mt-0.5 rounded border-outline-variant text-on-surface focus:ring-0 focus:ring-offset-0 bg-surface-container-lowest transition-colors cursor-pointer shrink-0 accent-[#111111]"
          />
          <span class="font-sans text-[13px] sm:text-sm text-secondary hover:text-on-surface transition-colors leading-snug">
            Tôi xác nhận đủ 16 tuổi trở lên.
            <span class="text-error" aria-hidden="true">*</span>
          </span>
        </label>

        <label class="flex items-start gap-2.5 cursor-pointer select-none">
          <input
            type="checkbox"
            formControlName="analyticsConsent"
            data-testid="consent-gate-analytics"
            class="w-4 h-4 mt-0.5 rounded border-outline-variant text-on-surface focus:ring-0 focus:ring-offset-0 bg-surface-container-lowest transition-colors cursor-pointer shrink-0 accent-[#111111]"
          />
          <span class="font-sans text-[13px] sm:text-sm text-secondary hover:text-on-surface transition-colors leading-snug">
            Tôi đồng ý cho phép phân tích ẩn danh để cải thiện chất lượng sản phẩm (tùy chọn).
          </span>
        </label>

        <div class="pt-3 space-y-3">
          <button
            type="submit"
            data-testid="consent-gate-submit"
            [disabled]="isSubmitting() || consentForm.invalid"
            class="w-full h-12 sm:h-[50px] rounded-full bg-[#111111] hover:bg-primary-container text-surface-container-lowest font-sans text-base font-medium flex items-center justify-center gap-2.5 transition-all duration-150 cursor-pointer disabled:opacity-50"
          >
            <span>{{ isSubmitting() ? 'Đang lưu...' : 'Đồng ý và tiếp tục' }}</span>
            <span aria-hidden="true">→</span>
          </button>

          <button
            type="button"
            data-testid="consent-gate-logout"
            [disabled]="isSubmitting()"
            (click)="logout()"
            class="w-full h-10 rounded-full border border-outline-variant/80 bg-transparent hover:bg-surface-container-low text-secondary hover:text-on-surface font-sans text-sm font-medium transition-colors cursor-pointer disabled:opacity-50"
          >
            Đăng xuất
          </button>
        </div>
      </form>
    </p-dialog>
  `,
})
export class ConsentRequiredComponent {
  private readonly fb = inject(FormBuilder);
  private readonly authService = inject(AuthService);
  private readonly appToast = inject(AppToastService);
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);

  private readonly currentUrl = toSignal(
    this.router.events.pipe(
      filter((event): event is NavigationEnd => event instanceof NavigationEnd),
      map((event) => event.urlAfterRedirects),
    ),
    { initialValue: this.router.url },
  );

  private readonly isExemptRoute = computed(() => {
    const path = stripUrlQueryAndFragment(this.currentUrl());
    return EXEMPT_CONSENT_ROUTES.has(path);
  });

  readonly shouldShow = computed(
    () =>
      this.authService.isAuthenticated() &&
      Boolean(this.authService.currentUser()?.requiresConsent) &&
      !this.isExemptRoute(),
  );

  readonly consentForm = this.fb.group({
    termsPrivacyAccepted: [false, [Validators.requiredTrue]],
    ageConfirmed16Plus: [false, [Validators.requiredTrue]],
    analyticsConsent: [false],
  });

  readonly isSubmitting = signal(false);
  readonly errorMessage = signal('');

  submit(): void {
    if (this.consentForm.invalid || this.isSubmitting()) {
      this.consentForm.markAllAsTouched();
      return;
    }

    this.isSubmitting.set(true);
    this.errorMessage.set('');

    this.authService
      .acceptPrivacyConsents({
        terms_privacy_accepted: Boolean(this.consentForm.get('termsPrivacyAccepted')?.value),
        age_confirmed_16_plus: Boolean(this.consentForm.get('ageConfirmed16Plus')?.value),
        analytics_consent: Boolean(this.consentForm.get('analyticsConsent')?.value),
        policy_version: DEFAULT_POLICY_VERSION,
      })
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: () => {
          this.isSubmitting.set(false);
          this.errorMessage.set('');
          this.consentForm.reset({
            termsPrivacyAccepted: false,
            ageConfirmed16Plus: false,
            analyticsConsent: false,
          });
          this.appToast.success('Đã ghi nhận đồng ý', 'Chào mừng bạn đến với FocusFlow.');
        },
        error: (err: HttpErrorResponse) => {
          this.isSubmitting.set(false);
          this.errorMessage.set(
            parseHttpErrorMessage(err, 'Không thể lưu xác nhận đồng ý. Vui lòng thử lại.'),
          );
        },
      });
  }

  logout(): void {
    this.authService.signOut();
    void this.router.navigate(['/sign-in']);
  }
}
