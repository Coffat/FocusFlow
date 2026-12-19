import { Component, OnInit, DestroyRef, inject, ChangeDetectionStrategy, signal, computed } from '@angular/core';
import { FormBuilder, Validators, ReactiveFormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { HttpErrorResponse } from '@angular/common/http';
import { parseHttpErrorMessage } from '../../../core/utils/error-parser.util';
import { AuthService, resolveDefaultHomeRoute } from '../../../core/services/auth.service';
import { AuthConfigService } from '../../../core/services/auth-config.service';
import { AppToastService } from '../../../core/services/app-toast.service';
import { GoogleSsoService } from '../../../core/services/google-sso.service';
import {
  passwordComplexityValidator,
  evaluatePasswordStrength,
  checkPasswordMinLength,
  checkPasswordLetterCase,
  checkPasswordNumber,
  checkPasswordSpecialChar,
  checkPasswordMismatch
} from '../../../shared/validators/password.validator';
import { strictEmailValidator } from '../../../shared/validators/email.validator';
import {
  DEFAULT_POLICY_VERSION,
  GoogleAuthRequest,
  LoginResponse,
  MessageResponse,
  RequestRegisterOtpRequest
} from '../../../models/auth.interface';
import {
  AuthCardComponent,
  AuthHeaderComponent,
  SocialAuthComponent,
  AuthFormFieldComponent,
  PasswordStrengthMeterComponent,
  AuthNoticeBannerComponent
} from '../shared';

@Component({
  selector: 'app-sign-up',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    ReactiveFormsModule,
    RouterLink,
    AuthCardComponent,
    AuthHeaderComponent,
    SocialAuthComponent,
    AuthFormFieldComponent,
    PasswordStrengthMeterComponent,
    AuthNoticeBannerComponent
  ],
  templateUrl: './sign-up.component.html',
  styleUrl: './sign-up.component.scss'
})
export class SignUpComponent implements OnInit {
  readonly authService = inject(AuthService);
  readonly authConfigService = inject(AuthConfigService);
  private readonly appToast = inject(AppToastService);
  readonly googleSsoService = inject(GoogleSsoService);
  readonly formBuilder = inject(FormBuilder);
  readonly router = inject(Router);
  readonly destroyRef = inject(DestroyRef);

  readonly signUpForm = this.formBuilder.group({
    fullName: ['', [Validators.required]],
    email: ['', [Validators.required, strictEmailValidator]],
    password: ['', [Validators.required, passwordComplexityValidator]],
    confirmPassword: ['', [Validators.required]],
    termsPrivacyAccepted: [false, [Validators.requiredTrue]],
    ageConfirmed16Plus: [false, [Validators.requiredTrue]],
    analyticsConsent: [false]
  });

  readonly isPasswordVisible = signal<boolean>(false);
  readonly isConfirmPasswordVisible = signal<boolean>(false);
  readonly isLoading = signal<boolean>(false);
  readonly errorMessage = signal<string>('');
  readonly infoMessage = signal<string>('');
  readonly successMessage = signal<string>('');
  readonly passwordStrength = signal<number>(0);

  readonly strengthLabelKey = computed<string>(() => {
    const strength = this.passwordStrength();
    if (strength <= 1) {
      return 'Yếu';
    }
    if (strength <= 3) {
      return 'Trung bình';
    }
    return 'Mạnh';
  });

  ngOnInit() {
    this.errorMessage.set('');
    this.infoMessage.set('');
    this.successMessage.set('');

    this.signUpForm.get('password')?.valueChanges
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (value: string | null) => {
          this.calculatePasswordEntropy(value || '');
        },
        error: (_err: Error) => {},
        complete: () => {}
      });

    this.initGoogleAuth();
  }

  initGoogleAuth() {
    this.googleSsoService.credential$
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (credential: string) => {
          this.handleGoogleAuth({ idToken: credential, accessToken: '' });
        },
        error: (_err: Error) => {
          this.errorMessage.set('Xác thực tài khoản Google không thành công. Vui lòng thử lại.');
        },
        complete: () => {}
      });

    this.googleSsoService.token$
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (token: string) => {
          this.handleGoogleAuth({ idToken: '', accessToken: token });
        },
        error: (_err: Error) => {
          this.errorMessage.set('Xác thực tài khoản Google không thành công. Vui lòng thử lại.');
        },
        complete: () => {}
      });

    this.googleSsoService.error$
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (_errorMsg: string) => {
          this.isLoading.set(false);
          this.errorMessage.set('Xác thực tài khoản Google không thành công. Vui lòng thử lại.');
        },
        error: (_err: Error) => {},
        complete: () => {}
      });

    if (this.authConfigService.googleSsoEnabled()) {
      this.googleSsoService.initialize();
    }
  }

  signInWithGoogle() {
    if (!this.authConfigService.googleSsoEnabled()) {
      this.errorMessage.set('Đăng nhập Google hiện chưa được kích hoạt trên hệ thống.');
      return;
    }
    this.errorMessage.set('');
    this.infoMessage.set('');
    this.isLoading.set(true);
    this.googleSsoService.requestGoogleSignIn();
  }

  handleGoogleAuth(request: GoogleAuthRequest) {
    this.isLoading.set(true);
    this.errorMessage.set('');

    this.authService.signInWithGoogle(request)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (response: LoginResponse) => {
          this.isLoading.set(false);
          this.appToast.success('Đăng nhập thành công', 'Chào mừng bạn đến với FocusFlow.');
          void this.router.navigate([resolveDefaultHomeRoute(response.user?.role)]);
        },
        error: (err: HttpErrorResponse) => {
          this.isLoading.set(false);
          this.errorMessage.set(parseHttpErrorMessage(err, 'Xác thực tài khoản Google không thành công. Vui lòng thử lại.'));
        },
        complete: () => {
          this.isLoading.set(false);
        }
      });
  }

  calculatePasswordEntropy(password: string) {
    this.passwordStrength.set(evaluatePasswordStrength(password).score);
  }

  get hasMinLength(): boolean {
    return checkPasswordMinLength(this.signUpForm.get('password')?.value || '');
  }

  get hasLetterCase(): boolean {
    return checkPasswordLetterCase(this.signUpForm.get('password')?.value || '');
  }

  get hasNumber(): boolean {
    return checkPasswordNumber(this.signUpForm.get('password')?.value || '');
  }

  get hasSpecialChar(): boolean {
    return checkPasswordSpecialChar(this.signUpForm.get('password')?.value || '');
  }

  get isPasswordValid(): boolean {
    return evaluatePasswordStrength(this.signUpForm.get('password')?.value || '').isValid;
  }

  togglePasswordVisibility() {
    this.isPasswordVisible.update(v => !v);
  }

  toggleConfirmPasswordVisibility() {
    this.isConfirmPasswordVisible.update(v => !v);
  }

  get isPasswordMismatch(): boolean {
    return checkPasswordMismatch(
      this.signUpForm.get('password')?.value || '',
      this.signUpForm.get('confirmPassword')?.value || ''
    );
  }

  requestOtp() {
    if (this.signUpForm.invalid || !this.isPasswordValid) {
      this.signUpForm.markAllAsTouched();
      return;
    }

    if (this.isPasswordMismatch) {
      this.errorMessage.set('Mật khẩu xác nhận không khớp');
      return;
    }

    this.isLoading.set(true);
    this.errorMessage.set('');
    this.infoMessage.set('');
    this.successMessage.set('');

    const cleanEmail = String(this.signUpForm.get('email')?.value || '').trim().toLowerCase();
    const cleanFullName = String(this.signUpForm.get('fullName')?.value || '').trim();

    const payload: RequestRegisterOtpRequest = {
      fullName: cleanFullName,
      email: cleanEmail,
      password: String(this.signUpForm.get('password')?.value || ''),
      termsPrivacyAccepted: Boolean(this.signUpForm.get('termsPrivacyAccepted')?.value),
      ageConfirmed16Plus: Boolean(this.signUpForm.get('ageConfirmed16Plus')?.value),
      analyticsConsent: Boolean(this.signUpForm.get('analyticsConsent')?.value),
      policyVersion: DEFAULT_POLICY_VERSION
    };

    this.authService.requestRegisterOtp(payload)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (_response: MessageResponse) => {
          this.isLoading.set(false);
          this.appToast.info('Đã gửi mã xác thực OTP', 'Vui lòng kiểm tra hộp thư email của bạn.');
          sessionStorage.setItem('pending_register_email', cleanEmail);
          this.router.navigate(['/verify-otp'], {
            queryParams: { email: cleanEmail, flow: 'register' }
          });
        },
        error: (err: HttpErrorResponse) => {
          this.isLoading.set(false);
          this.errorMessage.set(parseHttpErrorMessage(err, 'Đăng ký không thành công. Vui lòng kiểm tra lại thông tin.'));
        },
        complete: () => {
          this.isLoading.set(false);
        }
      });
  }
}
