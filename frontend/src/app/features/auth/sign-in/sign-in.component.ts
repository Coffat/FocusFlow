import { Component, OnInit, DestroyRef, ElementRef, inject, ChangeDetectionStrategy, signal, viewChild } from '@angular/core';
import { CdkAutofill } from '@angular/cdk/text-field';
import { FormBuilder, Validators, ReactiveFormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { HttpErrorResponse } from '@angular/common/http';
import { sanitizeReturnUrl } from '../../../core/guards/auth.guard';
import { parseHttpErrorMessage } from '../../../core/utils/error-parser.util';
import { strictEmailValidator } from '../../../shared/validators/email.validator';
import { AuthService, resolveDefaultHomeRoute } from '../../../core/services/auth.service';
import { AuthConfigService } from '../../../core/services/auth-config.service';
import { AppToastService } from '../../../core/services/app-toast.service';
import { GoogleSsoService } from '../../../core/services/google-sso.service';
import { GoogleAuthRequest, LoginRequest, LoginResponse } from '../../../models/auth.interface';
import {
  AuthCardComponent,
  AuthHeaderComponent,
  SocialAuthComponent,
  AuthFormFieldComponent,
  AuthNoticeBannerComponent
} from '../shared';

@Component({
  selector: 'app-sign-in',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    CdkAutofill,
    ReactiveFormsModule,
    RouterLink,
    AuthCardComponent,
    AuthHeaderComponent,
    SocialAuthComponent,
    AuthFormFieldComponent,
    AuthNoticeBannerComponent
  ],
  templateUrl: './sign-in.component.html',
  styleUrl: './sign-in.component.scss'
})
export class SignInComponent implements OnInit {
  readonly authService = inject(AuthService);
  readonly authConfigService = inject(AuthConfigService);
  private readonly appToast = inject(AppToastService);
  readonly googleSsoService = inject(GoogleSsoService);
  readonly formBuilder = inject(FormBuilder);
  readonly route = inject(ActivatedRoute);
  readonly router = inject(Router);
  readonly destroyRef = inject(DestroyRef);
  private readonly emailInput = viewChild<ElementRef<HTMLInputElement>>('emailInput');
  private readonly passwordInput = viewChild<ElementRef<HTMLInputElement>>('passwordInput');

  readonly signInForm = this.formBuilder.group({
    email: ['', [Validators.required, strictEmailValidator]],
    password: ['', [Validators.required]],
    rememberMe: [true]
  });

  readonly isPasswordVisible = signal<boolean>(false);
  readonly isLoading = signal<boolean>(false);
  readonly errorMessage = signal<string>('');
  readonly infoMessage = signal<string>('');

  ngOnInit() {
    this.errorMessage.set('');
    this.infoMessage.set('');
    if (this.route.snapshot.queryParamMap.get('expired') === '1') {
      this.infoMessage.set(
        'Phiên đăng nhập của bạn đã hết hạn. Vui lòng đăng nhập lại để tiếp tục.',
      );
    }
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
          this.appToast.success('Đăng nhập thành công', 'Chào mừng bạn trở lại FocusFlow.');
          this.navigateAfterSignIn(response.user?.role);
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

  togglePasswordVisibility() {
    this.isPasswordVisible.update(v => !v);
  }

  syncCredentialInputs(): void {
    // Browser and password-manager autofill can update inputs without firing an input event.
    const { email, password } = this.signInForm.controls;
    const emailValue = this.emailInput()?.nativeElement.value;
    const passwordValue = this.passwordInput()?.nativeElement.value;

    if (emailValue !== undefined && emailValue !== email.value) {
      email.setValue(emailValue, { emitModelToViewChange: false });
    }
    if (passwordValue !== undefined && passwordValue !== password.value) {
      password.setValue(passwordValue, { emitModelToViewChange: false });
    }
  }

  signIn() {
    this.syncCredentialInputs();

    if (this.signInForm.invalid) {
      this.signInForm.markAllAsTouched();
      return;
    }

    this.isLoading.set(true);
    this.errorMessage.set('');
    this.infoMessage.set('');

    const credentials: LoginRequest = {
      email: String(this.signInForm.get('email')?.value || '').trim().toLowerCase(),
      password: String(this.signInForm.get('password')?.value || ''),
      rememberMe: Boolean(this.signInForm.get('rememberMe')?.value || false)
    };

    this.authService.signIn(credentials)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (response: LoginResponse) => {
          this.isLoading.set(false);
          this.appToast.success('Đăng nhập thành công', 'Chào mừng bạn trở lại FocusFlow.');
          this.navigateAfterSignIn(response.user?.role);
        },
        error: (err: HttpErrorResponse) => {
          this.isLoading.set(false);
          this.errorMessage.set(parseHttpErrorMessage(err, 'Xác thực thất bại. Vui lòng kiểm tra lại thông tin đăng nhập.'));
        },
        complete: () => {
          this.isLoading.set(false);
        }
      });
  }

  private navigateAfterSignIn(role?: string): void {
    const rawReturnUrl = this.route.snapshot.queryParamMap.get('returnUrl');
    const home = resolveDefaultHomeRoute(role);
    if (rawReturnUrl) {
      const safeReturnUrl = sanitizeReturnUrl(rawReturnUrl, '');
      const path = safeReturnUrl.split(/[?#]/, 1)[0];
      const isAdminPath = path === '/admin' || path.startsWith('/admin/');
      if (safeReturnUrl && safeReturnUrl !== '/dashboard' && (home !== '/admin' || isAdminPath)) {
        void this.router.navigateByUrl(safeReturnUrl);
        return;
      }
    }
    void this.router.navigate([home]);
  }
}
