import { Injectable, computed, inject, signal } from '@angular/core';
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Router } from '@angular/router';
import { Observable, catchError, finalize, map, of, shareReplay, tap } from 'rxjs';
import {
  LoginRequest,
  LoginResponse,
  RegisterRequest,
  RegisterResponse,
  RequestRegisterOtpRequest,
  ResendRegisterOtpRequest,
  VerifyRegisterOtpRequest,
  RequestPasswordResetOtpRequest,
  VerifyPasswordResetOtpRequest,
  VerifyPasswordResetOtpResponse,
  ConfirmPasswordResetRequest,
  MessageResponse,
  UserProfile,
  BackendAuthResponse,
  BackendUserPayload,
  GoogleAuthRequest,
  DEFAULT_POLICY_VERSION,
} from '../../models/auth.interface';
import { AUTH_ENDPOINTS } from '../../constant/api.constant';
import { DEFAULT_USER_TIMEZONE } from '../../shared/utils/date-time';

export type User = UserProfile;

export type DefaultHomeRoute = '/admin' | '/dashboard';

export function isAdminRole(role: string | null | undefined): boolean {
  return role?.toLowerCase() === 'admin';
}

export function resolveDefaultHomeRoute(role: string | null | undefined): DefaultHomeRoute {
  return isAdminRole(role) ? '/admin' : '/dashboard';
}

@Injectable({
  providedIn: 'root'
})
export class AuthService {
  private static readonly PUBLIC_ROUTES = new Set<string>([
    '/',
    '/how-it-works',
    '/features',
    '/pricing',
    '/faq',
    '/privacy',
    '/terms',
    '/sign-in',
    '/sign-up',
    '/forgot-password',
    '/verify-otp',
    '/otp-validation',
  ]);

  private readonly http = inject(HttpClient);
  private readonly router = inject(Router);

  // Angular Signals state with strict encapsulation
  private readonly _currentUser = signal<User | null>(null);
  readonly currentUser = this._currentUser.asReadonly();
  readonly isAuthenticated = computed(() => this._currentUser() !== null);
  readonly isAdmin = computed(() => isAdminRole(this._currentUser()?.role));
  readonly userTimezone = computed<string>(() => this._currentUser()?.timezone || DEFAULT_USER_TIMEZONE);
  readonly defaultHomeRoute = computed<DefaultHomeRoute>(() =>
    resolveDefaultHomeRoute(this._currentUser()?.role)
  );
  private readonly _isLoading = signal<boolean>(false);
  readonly isLoading = this._isLoading.asReadonly();

  private sessionCheck$: Observable<boolean> | null = null;
  private sessionKnownLoggedOut = false;

  constructor() {
    this.initAuth();
  }

  setUser(user: UserProfile): void {
    this.sessionKnownLoggedOut = false;
    this._currentUser.set(user);
  }

  clearUser(): void {
    this.clearSession();
  }

  private clearSession(): void {
    this._currentUser.set(null);
  }

  private mapBackendUser(user: BackendUserPayload): UserProfile {
    const mapped: UserProfile = {
      id: user.id,
      email: user.email,
      fullName: user.full_name,
      role: user.role,
      tier: user.tier,
      createdAt: user.created_at,
      requiresConsent: Boolean(user.requires_consent),
    };
    if (user.premium_expires_at !== undefined) {
      mapped.premiumExpiresAt = user.premium_expires_at;
    }
    return mapped;
  }

  private mapLoginResponse(response: BackendAuthResponse): LoginResponse {
    return {
      expiresIn: response.expires_in,
      user: this.mapBackendUser(response.user),
    };
  }

  checkSession(): Observable<boolean> {
    if (this._currentUser() !== null) {
      return of(true);
    }
    if (this.sessionKnownLoggedOut) {
      return of(false);
    }
    if (this.sessionCheck$) {
      return this.sessionCheck$;
    }

    this.sessionCheck$ = this.http
      .get<BackendUserPayload>(AUTH_ENDPOINTS.ME, { withCredentials: true })
      .pipe(
        map((user: BackendUserPayload) => {
          this.setUser(this.mapBackendUser(user));
          return true;
        }),
        catchError((error: unknown) => {
          if (error instanceof HttpErrorResponse && error.status === 401) {
            return this.http
              .post<BackendAuthResponse>(AUTH_ENDPOINTS.REFRESH_TOKEN, {}, { withCredentials: true })
              .pipe(
                map((response: BackendAuthResponse) => {
                  this.setUser(this.mapBackendUser(response.user));
                  return true;
                }),
                catchError(() => {
                  this.clearSession();
                  return of(false);
                })
              );
          }
          this.clearSession();
          return of(false);
        }),
        finalize(() => {
          this.sessionCheck$ = null;
        }),
        shareReplay(1)
      );

    return this.sessionCheck$;
  }

  /**
   * Forces a fresh GET /api/v1/auth/me call to sync updated tier and premium_expires_at
   * (e.g., immediately after a billing transaction transitions to PAID).
   */
  refreshSession(): Observable<boolean> {
    return this.http
      .get<BackendUserPayload>(AUTH_ENDPOINTS.ME, { withCredentials: true })
      .pipe(
        map((user: BackendUserPayload) => {
          this.setUser(this.mapBackendUser(user));
          return true;
        }),
        catchError(() => of(false))
      );
  }

  initAuth(): void {
    this.checkSession().subscribe();
  }

  login(credentials: { email: string; password: string }): Observable<User> {
    this._isLoading.set(true);
    this.clearSession();
    const payload = {
      email: credentials.email,
      password: credentials.password
    };

    return this.http.post<BackendAuthResponse>(AUTH_ENDPOINTS.LOGIN, payload, { withCredentials: true }).pipe(
      map((response) => this.mapBackendUser(response.user)),
      tap({
        next: (user) => this.setUser(user),
      }),
      finalize(() => this._isLoading.set(false))
    );
  }

  signIn(credentials: LoginRequest): Observable<LoginResponse> {
    this._isLoading.set(true);
    const payload = {
      email: credentials.email,
      password: credentials.password,
      remember_me: credentials.rememberMe
    };

    return this.http.post<BackendAuthResponse>(AUTH_ENDPOINTS.LOGIN, payload, { withCredentials: true }).pipe(
      map((response) => this.mapLoginResponse(response)),
      tap({
        next: (response: LoginResponse) => {
          this.setUser(response.user);
          this._isLoading.set(false);
        },
        error: (_err: Error) => {
          this._isLoading.set(false);
        }
      })
    );
  }

  signUp(data: RegisterRequest): Observable<RegisterResponse> {
    this._isLoading.set(true);
    const payload = {
      full_name: data.fullName,
      email: data.email,
      password: data.password,
      terms_privacy_accepted: data.termsPrivacyAccepted,
      age_confirmed_16_plus: data.ageConfirmed16Plus,
      analytics_consent: data.analyticsConsent,
      policy_version: data.policyVersion ?? DEFAULT_POLICY_VERSION,
    };

    return this.http.post<BackendAuthResponse>(AUTH_ENDPOINTS.REGISTER, payload, { withCredentials: true }).pipe(
      map((response): RegisterResponse => ({
        message: 'Account registered successfully',
        user: this.mapBackendUser(response.user),
      })),
      tap({
        next: (response: RegisterResponse) => {
          this.setUser(response.user);
          this._isLoading.set(false);
        },
        error: () => {
          this._isLoading.set(false);
        }
      })
    );
  }

  requestRegisterOtp(data: RequestRegisterOtpRequest): Observable<MessageResponse> {
    const payload = {
      full_name: data.fullName,
      email: data.email,
      password: data.password,
      terms_privacy_accepted: data.termsPrivacyAccepted,
      age_confirmed_16_plus: data.ageConfirmed16Plus,
      analytics_consent: data.analyticsConsent,
      policy_version: data.policyVersion ?? DEFAULT_POLICY_VERSION,
    };
    return this.http.post<MessageResponse>(AUTH_ENDPOINTS.REGISTER_REQUEST_OTP, payload);
  }

  resendRegisterOtp(data: ResendRegisterOtpRequest): Observable<MessageResponse> {
    return this.http.post<MessageResponse>(AUTH_ENDPOINTS.REGISTER_RESEND_OTP, {
      email: data.email
    });
  }

  verifyRegisterOtp(data: VerifyRegisterOtpRequest): Observable<LoginResponse> {
    const payload = {
      email: data.email,
      otp_code: data.otpCode
    };

    return this.http.post<BackendAuthResponse>(AUTH_ENDPOINTS.REGISTER_VERIFY_OTP, payload, { withCredentials: true }).pipe(
      map((response) => this.mapLoginResponse(response)),
      tap({
        next: (response: LoginResponse) => {
          this.setUser(response.user);
        }
      })
    );
  }

  requestPasswordResetOtp(data: RequestPasswordResetOtpRequest): Observable<MessageResponse> {
    return this.http.post<MessageResponse>(AUTH_ENDPOINTS.PASSWORD_RESET_REQUEST_OTP, {
      email: data.email
    });
  }

  verifyPasswordResetOtp(data: VerifyPasswordResetOtpRequest): Observable<VerifyPasswordResetOtpResponse> {
    return this.http.post<VerifyPasswordResetOtpResponse>(AUTH_ENDPOINTS.PASSWORD_RESET_VERIFY_OTP, {
      email: data.email,
      otp_code: data.otpCode
    });
  }

  confirmPasswordReset(data: ConfirmPasswordResetRequest): Observable<MessageResponse> {
    const payload: Record<string, string> = {
      email: data.email,
      new_password: data.newPassword
    };
    if (data.resetToken && data.resetToken.length > 0) {
      payload['reset_token'] = data.resetToken;
    }
    if (data.otpCode && data.otpCode.length > 0) {
      payload['otp_code'] = data.otpCode;
    }
    return this.http.post<MessageResponse>(AUTH_ENDPOINTS.PASSWORD_RESET_CONFIRM, payload);
  }

  signInWithGoogle(data: GoogleAuthRequest): Observable<LoginResponse> {
    const payload: Record<string, string> = {};
    if (data.idToken.length > 0) {
      payload['id_token'] = data.idToken;
    }
    if (data.accessToken.length > 0) {
      payload['access_token'] = data.accessToken;
    }

    return this.http.post<BackendAuthResponse>(AUTH_ENDPOINTS.GOOGLE, payload, { withCredentials: true }).pipe(
      map((response) => this.mapLoginResponse(response)),
      tap({
        next: (response: LoginResponse) => {
          this.setUser(response.user);
        }
      })
    );
  }

  refreshToken(token?: string): Observable<LoginResponse> {
    const payload = token && token.length > 0 ? { refresh_token: token } : {};

    return this.http.post<BackendAuthResponse>(AUTH_ENDPOINTS.REFRESH_TOKEN, payload, { withCredentials: true }).pipe(
      map((response) => this.mapLoginResponse(response)),
      tap({
        next: (response: LoginResponse) => {
          this.setUser(response.user);
        },
        error: (_err: Error) => {
          this.signOut();
        }
      })
    );
  }

  signOut(): void {
    this.sessionKnownLoggedOut = true;
    this.http.post(AUTH_ENDPOINTS.LOGOUT, {}, { withCredentials: true }).pipe(
      catchError(() => of({}))
    ).subscribe();
    this.clearSession();
  }

  logout(): void {
    this.signOut();
  }

  acceptPrivacyConsents(payload: {
    terms_privacy_accepted: boolean;
    age_confirmed_16_plus: boolean;
    analytics_consent: boolean;
    policy_version: string;
  }): Observable<void> {
    return this.http
      .post<unknown>('/api/v1/account/privacy/consents', payload, { withCredentials: true })
      .pipe(
        tap(() => {
          const current = this._currentUser();
          if (current) {
            this._currentUser.set({ ...current, requiresConsent: false });
          }
        }),
        map(() => undefined)
      );
  }

  handleSessionExpired(): void {
    this.sessionKnownLoggedOut = true;
    this.clearSession();
    const currentPath = (this.router.url ?? '').split('?')[0].split('#')[0] || '/';
    if (AuthService.PUBLIC_ROUTES.has(currentPath) || currentPath.startsWith('/auth')) {
      return;
    }
    this.router.navigate(['/sign-in'], { queryParams: { expired: '1' } });
  }
}
