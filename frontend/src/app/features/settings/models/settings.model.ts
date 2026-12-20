import type { components } from '../../../core/api/schema';

export interface UserPreferences {
  soundEnabled: boolean;
  defaultPomodoroDuration: number;
  shortBreakDuration: number;
  longBreakDuration: number;
  aiCreditsLimit?: number;
  aiCreditsUsed?: number;
}

export type AIQuotaResponseDTO = components['schemas']['AIQuotaResponseDTO'];
export type ChangePasswordRequestDTO = components['schemas']['ChangePasswordRequestDTO'];
export type WebcalStatusResponseDTO = components['schemas']['WebcalStatusResponseDTO'];
export type WebcalRotateResponseDTO = components['schemas']['WebcalRotateResponseDTO'];
export type WebcalRevokeResponseDTO = components['schemas']['WebcalRevokeResponseDTO'];
export type AccountDataExportDTO = components['schemas']['AccountDataExportDTO'];
export type ProfileResponseDTO = components['schemas']['ProfileResponseDTO'];
export type PrivacySettingsResponseDTO = components['schemas']['PrivacySettingsResponseDTO'];
export type UpdatePrivacySettingsRequestDTO =
  components['schemas']['UpdatePrivacySettingsRequestDTO'];
export type ConsentRecordDTO = components['schemas']['ConsentRecordDTO'];
export type DeleteAiMemoryResponseDTO = components['schemas']['DeleteAiMemoryResponseDTO'];
export type DeleteAccountRequestDTO = components['schemas']['DeleteAccountRequestDTO'];
