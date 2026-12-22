import { components } from '../../../core/api/schema';

export type WeeklyScheduleResponse = components['schemas']['WeeklyScheduleResponse'];
export type WeeklyScheduleItemResponse = components['schemas']['WeeklyScheduleItemResponse'];
export type AvailabilityWindowResponse = components['schemas']['AvailabilityWindowResponse'];
export type ExternalBusyBlockResponse = components['schemas']['ExternalBusyBlockResponse'];
export type BatchBacklogRequest = components['schemas']['BatchBacklogRequest'];
export type BatchBacklogResponse = components['schemas']['BatchBacklogResponse'];
export type PauseRoadmapRequest = components['schemas']['PauseRoadmapRequest'];
export type ResumeRoadmapRequest = components['schemas']['ResumeRoadmapRequest'];
export type DominoShiftRoadmapResponse = components['schemas']['DominoShiftRoadmapResponse'];
export type DominoShiftSummarySchema = components['schemas']['DominoShiftSummarySchema'];
export type SoftOverflowWarningSchema = components['schemas']['SoftOverflowWarningSchema'];
export type ScheduleChangeHistoryResponse = components['schemas']['ScheduleChangeHistoryResponse'];
export type ScheduleChangeLogItemResponse = components['schemas']['ScheduleChangeLogItemResponse'];
export type ActivePauseItemResponse = components['schemas']['ActivePauseItemResponse'];
export type WebcalStatusResponseDTO = components['schemas']['WebcalStatusResponseDTO'];
export type WebcalRotateResponseDTO = components['schemas']['WebcalRotateResponseDTO'];
export type WebcalRevokeResponseDTO = components['schemas']['WebcalRevokeResponseDTO'];
export type RescheduleTaskRequest = components['schemas']['RescheduleTaskRequest'];
export type TaskResponse = components['schemas']['TaskResponse'];
export type RoadmapResponse = components['schemas']['RoadmapResponse'];
export type ScheduleProposalResponse = components['schemas']['ScheduleProposalResponse'];
export type SseJobTicketResponse = components['schemas']['SseJobTicketResponse'];
export type OverdueRecoveryRequest = components['schemas']['OverdueRecoveryRequest'];
export type DisruptionCategory = NonNullable<OverdueRecoveryRequest['disruption_category']>;
export type StartSessionRequest = components['schemas']['StartSessionRequest'];
export type StudySessionResponse = components['schemas']['StudySessionResponse'];

export type ScheduleViewMode = 'week' | 'day' | 'list';

export interface ScheduleApiError {
  code: string | null;
  status?: number;
  message: string;
  violations: string[];
  isOffline: boolean;
  isTimeout?: boolean;
  correlationId?: string | null;
  retryAfterSeconds?: number | null;
  softOverflowWarnings?: SoftOverflowWarningSchema[];
  overflowMinutes?: number;
}

export interface ScheduleDayColumn {
  localDate: string; // YYYY-MM-DD
  dayOfWeek: number; // 0 = Monday .. 6 = Sunday (matches backend AvailabilityWindowResponse)
  dayName: string; // 'monday' .. 'sunday' (matches backend daily_capacity_by_day)
  shortLabel: string; // 'T2' .. 'CN'
  fullLabel: string; // 'Thứ Hai' .. 'Chủ Nhật'
  dateShort: string; // 'dd/mm'
  isToday: boolean;
  capacityMinutes: number | null;
  scheduledMinutes: number;
}

export interface ScheduleDayGroup {
  localDate: string; // YYYY-MM-DD in learner local timezone
  dayLabel: string; // e.g. 'Thứ Hai, 18/11/2026'
  shortLabel: string; // 'T2'
  isToday: boolean;
  capacityMinutes: number | null;
  scheduledMinutes: number;
  items: WeeklyScheduleItemResponse[];
  busyBlocks: ExternalBusyBlockResponse[];
}

export interface RoadmapAccentStyle {
  borderColor: string;
  dotColor: string;
  softBg: string;
}

export interface RescheduleSubmitPayload {
  taskId: string;
  request: RescheduleTaskRequest;
}

export interface OverdueRevisePayload {
  roadmapId: string;
  disruptionCategory: DisruptionCategory | null;
}

export interface PauseRoadmapSubmitPayload {
  roadmapId: string;
  request: PauseRoadmapRequest;
}

export interface ResumeRoadmapSubmitPayload {
  roadmapId: string;
  request: ResumeRoadmapRequest;
}

export const DAY_NAME_KEYS: readonly string[] = [
  'monday',
  'tuesday',
  'wednesday',
  'thursday',
  'friday',
  'saturday',
  'sunday',
];

export const DAY_SHORT_LABELS: readonly string[] = ['T2', 'T3', 'T4', 'T5', 'T6', 'T7', 'CN'];

export const DAY_FULL_LABELS: readonly string[] = [
  'Thứ Hai',
  'Thứ Ba',
  'Thứ Tư',
  'Thứ Năm',
  'Thứ Sáu',
  'Thứ Bảy',
  'Chủ Nhật',
];

/**
 * Restrained architectural palette for distinguishing roadmaps on the grid.
 * Uses semantic CSS tokens so Light and Dark themes preserve WCAG contrast.
 */
const ROADMAP_ACCENT_PALETTE: readonly RoadmapAccentStyle[] = [
  {
    borderColor: 'var(--primary)',
    dotColor: 'var(--primary)',
    softBg: 'var(--primary-soft)',
  },
  {
    borderColor: 'var(--sched-slate, #475569)',
    dotColor: 'var(--sched-slate, #475569)',
    softBg: 'var(--sched-slate-soft, rgba(71, 85, 105, 0.09))',
  },
  {
    borderColor: 'var(--warning)',
    dotColor: 'var(--warning)',
    softBg: 'var(--warning-soft)',
  },
  {
    borderColor: 'var(--primary-container)',
    dotColor: 'var(--primary-container)',
    softBg: 'var(--primary-soft)',
  },
  {
    borderColor: 'var(--sched-amber, #a16207)',
    dotColor: 'var(--sched-amber, #a16207)',
    softBg: 'var(--sched-amber-soft, rgba(161, 98, 7, 0.08))',
  },
  {
    borderColor: 'var(--outline)',
    dotColor: 'var(--outline)',
    softBg: 'var(--surface-container-low)',
  },
];

export function getRoadmapAccent(roadmapId: string): RoadmapAccentStyle {
  let hash = 0;
  for (let i = 0; i < roadmapId.length; i++) {
    hash = (hash * 31 + roadmapId.charCodeAt(i)) >>> 0;
  }
  return ROADMAP_ACCENT_PALETTE[hash % ROADMAP_ACCENT_PALETTE.length];
}

export function formatLocalDateKey(d: Date): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

export function parseIsoDateKey(isoDate: string): Date {
  const [y, m, d] = isoDate.split('-').map(Number);
  return new Date(y, (m || 1) - 1, d || 1);
}

export function addDaysToIsoDate(isoDate: string, days: number): string {
  const dt = parseIsoDateKey(isoDate);
  dt.setDate(dt.getDate() + days);
  return formatLocalDateKey(dt);
}

export function getLocalMondayIso(offsetWeeks = 0): string {
  const now = new Date();
  const day = now.getDay();
  const diffToMonday = day === 0 ? -6 : 1 - day;
  const monday = new Date(
    now.getFullYear(),
    now.getMonth(),
    now.getDate() + diffToMonday + offsetWeeks * 7
  );
  return formatLocalDateKey(monday);
}

export function getISOWeekNumberFromIso(isoDate: string): number {
  const d = parseIsoDateKey(isoDate);
  const date = new Date(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()));
  const dayNum = date.getUTCDay() || 7;
  date.setUTCDate(date.getUTCDate() + 4 - dayNum);
  const yearStart = new Date(Date.UTC(date.getUTCFullYear(), 0, 1));
  return Math.ceil(((date.getTime() - yearStart.getTime()) / 86400000 + 1) / 7);
}

export function extractLocalDateFromItem(item: WeeklyScheduleItemResponse): string {
  if (item.start_time) {
    const dt = new Date(item.start_time);
    if (!Number.isNaN(dt.getTime())) {
      return formatLocalDateKey(dt);
    }
  }
  return item.block_date;
}

export function extractLocalDateFromIso(isoDateTime: string): string {
  const dt = new Date(isoDateTime);
  if (Number.isNaN(dt.getTime())) {
    return isoDateTime.slice(0, 10);
  }
  return formatLocalDateKey(dt);
}

export function formatShortDayMonth(isoDate: string): string {
  const parts = isoDate.split('-');
  if (parts.length !== 3) return isoDate;
  return `${parts[2]}/${parts[1]}`;
}

export function formatFullDateVi(isoDate: string): string {
  const parts = isoDate.split('-');
  if (parts.length !== 3) return isoDate;
  return `${parts[2]}/${parts[1]}/${parts[0]}`;
}

export function formatLocalTime(iso: string): string {
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) {
    return iso.length >= 5 ? iso.slice(0, 5) : iso;
  }
  return `${String(dt.getHours()).padStart(2, '0')}:${String(dt.getMinutes()).padStart(2, '0')}`;
}

export function formatLocalTimeRange(startIso: string, endIso: string): string {
  return `${formatLocalTime(startIso)} – ${formatLocalTime(endIso)}`;
}

export function formatEnergyLabelVi(energyLevel: string | null | undefined): string {
  switch ((energyLevel ?? '').toUpperCase()) {
    case 'HIGH':
      return 'Năng lượng cao';
    case 'LOW':
      return 'Năng lượng thấp';
    default:
      return 'Năng lượng TB';
  }
}

export function formatEnergyShortVi(energyLevel: string | null | undefined): string {
  switch ((energyLevel ?? '').toUpperCase()) {
    case 'HIGH':
      return 'Cao';
    case 'LOW':
      return 'Thấp';
    default:
      return 'TB';
  }
}

export function formatChangeActionVi(actionType: string): string {
  switch (actionType.toUpperCase()) {
    case 'MANUAL_RESCHEDULE':
      return 'Dời lịch thủ công';
    case 'MOVE_TO_BACKLOG':
    case 'BATCH_BACKLOG':
      return 'Đưa về Hàng chờ';
    case 'PAUSE_ROADMAP':
      return 'Tạm dừng lộ trình';
    case 'RESUME_DOMINO_SHIFT':
    case 'DOMINO_SHIFT':
      return 'Tiếp tục (Tự động điều chỉnh lịch)';
    case 'REOPTIMIZE_SCHEDULE':
      return 'Tối ưu lại lịch';
    case 'OVERDUE_RECOVERY':
      return 'Phục hồi quá hạn AI';
    case 'APPLY_PROPOSAL':
      return 'Áp dụng đề xuất lịch';
    default:
      return actionType.replace(/_/g, ' ');
  }
}

export function formatBlockTypeVi(blockType: string): string {
  switch (blockType.toUpperCase()) {
    case 'STUDY':
      return 'Học tập trung';
    case 'REVIEW':
      return 'Ôn tập';
    case 'MVS':
      return 'Phiên học ngắn 15 phút';
    case 'BUFFER':
      return 'Khung đệm';
    default:
      return blockType;
  }
}

export function formatSyncStatusVi(syncStatus: string): string {
  switch (syncStatus.toUpperCase()) {
    case 'SYNCED':
      return 'Đã đồng bộ lịch ngoài';
    case 'PENDING_SYNC':
    case 'PENDING':
      return 'Chờ đồng bộ';
    case 'PENDING_REVIEW':
      return 'Chờ xác nhận thay đổi';
    case 'EXTERNAL_DELETED':
      return 'Đã xóa trên lịch ngoài';
    case 'SYNC_FAILED':
    case 'FAILED':
      return 'Lỗi đồng bộ';
    case 'NOT_SYNCED':
    case 'NONE':
      return 'Chưa đồng bộ ngoài';
    default:
      return syncStatus;
  }
}
