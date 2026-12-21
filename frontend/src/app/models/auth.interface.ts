import type { components } from '../core/api/schema';

export interface UserProfile {
  id: string;
  email: string;
  fullName: string;
  role: string;
  tier: string;
  timezone?: string;
  premiumExpiresAt?: string | null;
  createdAt: string;
  requiresConsent?: boolean;
}

export type BackendUserPayload = components['schemas']['UserProfileSchema'];
export type BackendAuthResponse = components['schemas']['LoginResponseSchema'];

export interface LoginRequest {
  email: string;
  password: string;
  rememberMe: boolean;
}

export interface LoginResponse {
  expiresIn: number;
  user: UserProfile;
}

export const DEFAULT_POLICY_VERSION = '2026-12-v1';

export interface RegisterRequest {
  fullName: string;
  email: string;
  password: string;
  termsPrivacyAccepted: boolean;
  ageConfirmed16Plus: boolean;
  analyticsConsent: boolean;
  policyVersion?: string;
}

export interface RegisterResponse {
  message: string;
  user: UserProfile;
}

export interface RequestRegisterOtpRequest {
  fullName: string;
  email: string;
  password: string;
  termsPrivacyAccepted: boolean;
  ageConfirmed16Plus: boolean;
  analyticsConsent: boolean;
  policyVersion?: string;
}

export interface ResendRegisterOtpRequest {
  email: string;
}

export interface VerifyRegisterOtpRequest {
  email: string;
  otpCode: string;
}

export interface RequestPasswordResetOtpRequest {
  email: string;
}

export interface VerifyPasswordResetOtpRequest {
  email: string;
  otpCode: string;
}

export interface VerifyPasswordResetOtpResponse {
  message: string;
  reset_token: string;
}

export interface ConfirmPasswordResetRequest {
  email: string;
  newPassword: string;
  resetToken?: string;
  otpCode?: string;
}

export interface MessageResponse {
  message: string;
}

export interface AuthState {
  isAuthenticated: boolean;
  user: UserProfile;
  error: string;
}

export interface GoogleAuthRequest {
  idToken: string;
  accessToken: string;
}

