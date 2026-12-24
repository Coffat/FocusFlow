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
import { AuthService } from '@core/services/auth.service';
import { AppToastService } from '@core/services/app-toast.service';
import { parseHttpErrorMessage } from '@core/utils/error-parser.util';
import { DEFAULT_POLICY_VERSION } from '@core/models/auth.interface';
import { AuthNoticeBannerComponent } from '../../ui';

const EXEMPT_CONSENT_ROUTES = new Set<string>(['/privacy', '/terms', '/sign-in', '/sign-up']);

function stripUrlQueryAndFragment(url: string): string {
  return url.split(/[?#]/, 1)[0] || '/';
}

@Component({
  selector: 'ff-consent-required-dialog',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [ReactiveFormsModule, RouterLink, Dialog, AuthNoticeBannerComponent],
  templateUrl: './consent-required.component.html',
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
