import { Component, OnInit, DestroyRef, inject, ChangeDetectionStrategy, signal, computed } from '@angular/core';
import { FormBuilder, Validators, ReactiveFormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { HttpErrorResponse } from '@angular/common/http';
import { parseHttpErrorMessage } from '../../../core/utils/error-parser.util';
import { AuthService } from '../../../core/services/auth.service';
import { AppToastService } from '../../../core/services/app-toast.service';
import {
  RequestPasswordResetOtpRequest,
  VerifyPasswordResetOtpRequest,
  VerifyPasswordResetOtpResponse,
  ConfirmPasswordResetRequest,
  MessageResponse
} from '../../../models/auth.interface';

import {
  passwordComplexityValidator,
  evaluatePasswordStrength,
  checkPasswordMismatch
} from '../../../shared/validators/password.validator';
import { strictEmailValidator } from '../../../shared/validators/email.validator';
import {
  AuthCardComponent,
  AuthHeaderComponent,
  AuthFormFieldComponent,
  PasswordStrengthMeterComponent,
  OtpInputComponent,
  AuthNoticeBannerComponent
} from '../shared';

@Component({
  selector: 'app-forgot-password',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    ReactiveFormsModule,
    RouterLink,
    AuthCardComponent,
    AuthHeaderComponent,
    AuthFormFieldComponent,
    PasswordStrengthMeterComponent,
    OtpInputComponent,
    AuthNoticeBannerComponent
  ],
  templateUrl: './forgot-password.component.html',
  styleUrl: './forgot-password.component.scss'
})
export class ForgotPasswordComponent implements OnInit {
  readonly authService = inject(AuthService);
  private readonly appToast = inject(AppToastService);
  readonly formBuilder = inject(FormBuilder);
  readonly router = inject(Router);
  readonly destroyRef = inject(DestroyRef);

  readonly forgotForm = this.formBuilder.group({
    email: ['', [Validators.required, strictEmailValidator]]
  });

  readonly passwordForm = this.formBuilder.group({
    newPassword: ['', [Validators.required, passwordComplexityValidator]],
    confirmPassword: ['', [Validators.required]]
  });

  readonly step = signal<'email' | 'otp' | 'new_password'>('email');
  resetToken = '';
  currentOtpCode = signal<string>('');

  readonly isLoading = signal<boolean>(false);
  readonly errorMessage = signal<string>('');
  readonly isSuccess = signal<boolean>(false);
  readonly successMessage = signal<string>('');
  readonly isPasswordVisible = signal<boolean>(false);
  readonly isConfirmPasswordVisible = signal<boolean>(false);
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
    this.successMessage.set('');
    this.isSuccess.set(false);

    this.passwordForm.get('newPassword')?.valueChanges
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (value: string | null) => {
          this.passwordStrength.set(evaluatePasswordStrength(value || '').score);
        },
        error: (_err: Error) => {},
        complete: () => {}
      });
  }

  get isPasswordMismatch(): boolean {
    return checkPasswordMismatch(
      this.passwordForm.get('newPassword')?.value || '',
      this.passwordForm.get('confirmPassword')?.value || ''
    );
  }

  get isPasswordValid(): boolean {
    return evaluatePasswordStrength(this.passwordForm.get('newPassword')?.value || '').isValid;
  }

  togglePasswordVisibility() {
    this.isPasswordVisible.update(v => !v);
  }

  toggleConfirmPasswordVisibility() {
    this.isConfirmPasswordVisible.update(v => !v);
  }

  // --- Step 1: Request OTP via Email ---
  requestReset() {
    if (this.forgotForm.invalid) {
      this.forgotForm.markAllAsTouched();
      return;
    }

    this.isLoading.set(true);
    this.errorMessage.set('');
    this.successMessage.set('');

    const emailValue = String(this.forgotForm.get('email')?.value || '').trim().toLowerCase();
    const payload: RequestPasswordResetOtpRequest = {
      email: emailValue
    };

    this.authService.requestPasswordResetOtp(payload)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (response: MessageResponse) => {
          this.isLoading.set(false);
          this.step.set('otp');
          this.currentOtpCode.set('');
          this.successMessage.set(
            response.message || 'Mã xác thực 6 số đã được gửi đến hòm thư của bạn. Vui lòng kiểm tra hộp thư.'
          );
          this.appToast.info(
            'Đã gửi mã khôi phục',
            'Kiểm tra email để lấy mã xác nhận đặt lại mật khẩu.'
          );
        },
        error: (err: HttpErrorResponse) => {
          this.isLoading.set(false);
          this.errorMessage.set(
            parseHttpErrorMessage(err, 'Không thể gửi mã xác thực. Vui lòng thử lại.')
          );
        },
        complete: () => {
          this.isLoading.set(false);
        }
      });
  }

  onOtpChange(code: string) {
    this.currentOtpCode.set(code);
  }

  onOtpCompleted(code: string) {
    this.currentOtpCode.set(code);
    this.verifyOtp();
  }

  // --- Step 2: Verify OTP ---
  verifyOtp() {
    const code = this.currentOtpCode();
    if (code.length !== 6) {
      this.errorMessage.set('Vui lòng nhập đủ 6 chữ số mã xác thực OTP.');
      return;
    }

    this.isLoading.set(true);
    this.errorMessage.set('');
    this.successMessage.set('');

    const emailValue = String(this.forgotForm.get('email')?.value || '').trim().toLowerCase();

    const payload: VerifyPasswordResetOtpRequest = {
      email: emailValue,
      otpCode: code
    };

    this.authService.verifyPasswordResetOtp(payload)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (response: VerifyPasswordResetOtpResponse) => {
          this.isLoading.set(false);
          this.resetToken = response.reset_token;
          this.step.set('new_password');
          this.passwordForm.reset();
          this.passwordStrength.set(0);
          this.successMessage.set(
            response.message || 'Xác thực OTP thành công. Vui lòng thiết lập mật khẩu mới.'
          );
          this.appToast.success('Mã xác thực hợp lệ', 'Hãy thiết lập mật khẩu mới.');
        },
        error: (err: HttpErrorResponse) => {
          this.isLoading.set(false);
          this.errorMessage.set(
            parseHttpErrorMessage(err, 'Xác thực thất bại. Vui lòng kiểm tra lại mã OTP.')
          );
        },
        complete: () => {
          this.isLoading.set(false);
        }
      });
  }

  // --- Step 3: Set New Password ---
  confirmReset() {
    if (this.passwordForm.invalid) {
      this.passwordForm.markAllAsTouched();
      return;
    }

    const newPass = String(this.passwordForm.get('newPassword')?.value || '');
    const confirmPass = String(this.passwordForm.get('confirmPassword')?.value || '');

    if (newPass !== confirmPass) {
      this.errorMessage.set('Mật khẩu xác nhận không khớp');
      return;
    }

    this.isLoading.set(true);
    this.errorMessage.set('');
    this.successMessage.set('');

    const emailValue = String(this.forgotForm.get('email')?.value || '').trim().toLowerCase();

    const payload: ConfirmPasswordResetRequest = {
      email: emailValue,
      newPassword: newPass,
      resetToken: this.resetToken
    };

    this.authService.confirmPasswordReset(payload)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (response: MessageResponse) => {
          this.isLoading.set(false);
          this.isSuccess.set(true);
          this.successMessage.set(
            response.message || 'Đặt lại mật khẩu thành công! Vui lòng đăng nhập lại.'
          );
          this.appToast.success(
            'Đặt lại mật khẩu thành công',
            'Bạn có thể đăng nhập bằng mật khẩu mới.'
          );
        },
        error: (err: HttpErrorResponse) => {
          this.isLoading.set(false);
          this.errorMessage.set(
            parseHttpErrorMessage(err, 'Cập nhật mật khẩu không thành công. Vui lòng thử lại.')
          );
        },
        complete: () => {
          this.isLoading.set(false);
        }
      });
  }

  backToEmail() {
    this.step.set('email');
    this.errorMessage.set('');
    this.successMessage.set('');
  }
}
