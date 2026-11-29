import { Injectable, computed, inject, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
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
  GoogleAuthRequest
} from '../../models/auth.interface';
import { AUTH_ENDPOINTS } from '../../constant/api.constant';

export type User = UserProfile;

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
  private readonly _isLoading = signal<boolean>(false);
  readonly isLoading = this._isLoading.asReadonly();

  private sessionCheck$: Observable<boolean> | null = null;

  constructor() {
    this.initAuth();
  }

  setUser(user: UserProfile): void {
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
    };
    if (user.premium_expires_at !== undefined) {
      mapped.premiumExpiresAt = user.premium_expires_at;
    }
    return mapped;
  }

  checkSession(): Observable<boolean> {
    if (this._currentUser() !== null) {
      return of(true);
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
        catchError(() => {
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
      tap({
        next: (response: BackendAuthResponse) => {
          const user: User = {
            id: response.user.id,
            email: response.user.email,
            fullName: response.user.full_name,
            role: response.user.role,
            tier: response.user.tier,
            createdAt: response.user.created_at
          };
          this.setUser(user);
          this._isLoading.set(false);
        },
        error: () => {
          this._isLoading.set(false);
        }
      }),
      map((response: BackendAuthResponse): User => ({
        id: response.user.id,
        email: response.user.email,
        fullName: response.user.full_name,
        role: response.user.role,
        tier: response.user.tier,
        createdAt: response.user.created_at
      }))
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
      map((response: BackendAuthResponse): LoginResponse => {
        const mappedUser: UserProfile = {
          id: response.user.id,
          email: response.user.email,
          fullName: response.user.full_name,
          role: response.user.role,
          tier: response.user.tier,
          createdAt: response.user.created_at
        };
        return {
          accessToken: response.access_token,
          tokenType: response.token_type,
          expiresIn: response.expires_in,
          user: mappedUser
        };
      }),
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
      password: data.password
    };

    return this.http.post<BackendAuthResponse>(AUTH_ENDPOINTS.REGISTER, payload, { withCredentials: true }).pipe(
      map((response: BackendAuthResponse): RegisterResponse => {
        const mappedUser: UserProfile = {
          id: response.user.id,
          email: response.user.email,
          fullName: response.user.full_name,
          role: response.user.role,
          tier: response.user.tier,
          createdAt: response.user.created_at
        };
        return {
          message: 'Account registered successfully',
          accessToken: response.access_token,
          user: mappedUser
        };
      }),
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
      password: data.password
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
      map((response: BackendAuthResponse): LoginResponse => {
        const mappedUser: UserProfile = {
          id: response.user.id,
          email: response.user.email,
          fullName: response.user.full_name,
          role: response.user.role,
          tier: response.user.tier,
          createdAt: response.user.created_at
        };
        return {
          accessToken: response.access_token,
          tokenType: response.token_type,
          expiresIn: response.expires_in,
          user: mappedUser
        };
      }),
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
      map((response: BackendAuthResponse): LoginResponse => {
        const mappedUser: UserProfile = {
          id: response.user.id,
          email: response.user.email,
          fullName: response.user.full_name,
          role: response.user.role,
          tier: response.user.tier,
          createdAt: response.user.created_at
        };
        return {
          accessToken: response.access_token,
          tokenType: response.token_type,
          expiresIn: response.expires_in,
          user: mappedUser
        };
      }),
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
      map((response: BackendAuthResponse): LoginResponse => {
        const mappedUser: UserProfile = {
          id: response.user.id,
          email: response.user.email,
          fullName: response.user.full_name,
          role: response.user.role,
          tier: response.user.tier,
          createdAt: response.user.created_at
        };
        return {
          accessToken: response.access_token,
          tokenType: response.token_type,
          expiresIn: response.expires_in,
          user: mappedUser
        };
      }),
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
    this.http.post(AUTH_ENDPOINTS.LOGOUT, {}, { withCredentials: true }).pipe(
      catchError(() => of({}))
    ).subscribe();
    this.clearSession();
  }

  logout(): void {
    this.signOut();
  }

  handleSessionExpired(): void {
    this.clearSession();
    const currentPath = (this.router.url ?? '').split('?')[0].split('#')[0] || '/';
    if (AuthService.PUBLIC_ROUTES.has(currentPath) || currentPath.startsWith('/auth')) {
      return;
    }
    this.router.navigate(['/sign-in'], { queryParams: { expired: '1' } });
  }
}
