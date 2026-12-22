import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpContext, HttpErrorResponse, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import { API_ENDPOINTS } from '../../../core/constants/api-endpoints';
import { normalizeApiError } from '../../../core/api/error-messages';
import { SKIP_GLOBAL_ERROR_TOAST } from '../../../core/interceptors/error.interceptor';
import {
  BatchBacklogRequest,
  BatchBacklogResponse,
  DisruptionCategory,
  DominoShiftRoadmapResponse,
  OverdueRecoveryRequest,
  PauseRoadmapRequest,
  RescheduleTaskRequest,
  ResumeRoadmapRequest,
  ScheduleApiError,
  ScheduleChangeHistoryResponse,
  ScheduleProposalResponse,
  SoftOverflowWarningSchema,
  SseJobTicketResponse,
  StartSessionRequest,
  StudySessionResponse,
  TaskResponse,
  WebcalRevokeResponseDTO,
  WebcalRotateResponseDTO,
  WebcalStatusResponseDTO,
  WeeklyScheduleResponse,
} from '../models/schedule.model';

const SCHEDULE_EXTRA_ENDPOINTS = {
  BATCH_BACKLOG: '/api/v1/tasks/batch-backlog',
  SCHEDULE_CHANGES: '/api/v1/planning/schedule-changes',
  EXPORT_ICS: '/api/v1/account/calendar/export.ics',
} as const;

const DOMAIN_ERROR_MESSAGES_VI: Readonly<Record<string, string>> = {
  SOFT_OVERFLOW_CONFIRMATION_REQUIRED:
    'Phát sinh cảnh báo nới thêm ≤ 30 phút ở phiên cuối ngày. Vui lòng xem chi tiết và tích xác nhận để hoàn tất tự động điều chỉnh lịch.',
  ACTIVE_STUDY_SESSION_BLOCKS_PAUSE:
    'Không thể tạm dừng vì lộ trình đang có phiên học đang diễn ra. Hãy kết thúc phiên học hiện tại trước.',
  ACTIVE_ROADMAP_LIMIT_EXCEEDED:
    'Bạn đã đạt giới hạn số lộ trình đang hoạt động cùng lúc theo gói tài khoản hiện tại.',
  INVALID_ROADMAP_STATE_TRANSITION:
    'Trạng thái hiện tại của lộ trình không hợp lệ để thực hiện thao tác này.',
  INVALID_PAUSE_DATE_RANGE:
    'Khoảng ngày tạm dừng không hợp lệ. Ngày bắt đầu phải từ hôm nay trở đi và ngày kết thúc không được trước ngày bắt đầu.',
};

function parseSoftOverflowWarnings(raw: unknown): SoftOverflowWarningSchema[] {
  if (!Array.isArray(raw)) return [];
  const result: SoftOverflowWarningSchema[] = [];
  for (const item of raw) {
    if (!item || typeof item !== 'object') continue;
    const rec = item as Record<string, unknown>;
    const taskIndex = typeof rec['task_index'] === 'number' ? rec['task_index'] : result.length;
    const taskTitle =
      typeof rec['task_title'] === 'string' && rec['task_title'].trim()
        ? rec['task_title'].trim()
        : `Nhiệm vụ #${taskIndex + 1}`;
    const scheduledDate =
      typeof rec['scheduled_date'] === 'string' ? rec['scheduled_date'] : '';
    const overflowMinutes =
      typeof rec['overflow_minutes'] === 'number' ? rec['overflow_minutes'] : 0;
    const message =
      typeof rec['message'] === 'string' && rec['message'].trim()
        ? rec['message'].trim()
        : `Tràn khung giờ +${overflowMinutes} phút (nới thêm ≤ 30 phút cuối ngày).`;
    result.push({
      task_index: taskIndex,
      task_title: taskTitle,
      scheduled_date: scheduledDate,
      overflow_minutes: overflowMinutes,
      message,
    });
  }
  return result;
}

function appendViolations(target: string[], raw: unknown): void {
  if (!Array.isArray(raw)) return;
  for (const v of raw) {
    if (typeof v === 'string' && v.trim()) {
      target.push(v.trim());
    } else if (v && typeof v === 'object') {
      const rec = v as Record<string, unknown>;
      const msg = rec['message'] ?? rec['suggested_fix'] ?? rec['rule_code'];
      if (typeof msg === 'string' && msg.trim()) {
        target.push(msg.trim());
      }
    }
  }
}

export function parseScheduleApiError(
  err: unknown,
  fallback = 'Không thể thực hiện thao tác lịch học.'
): ScheduleApiError {
  const normalized = normalizeApiError(err, fallback);
  const violations: string[] = [];
  let softOverflowWarnings: SoftOverflowWarningSchema[] = [];
  let overflowMinutes: number | undefined;

  if (err instanceof HttpErrorResponse) {
    const body =
      err.error && typeof err.error === 'object' ? (err.error as Record<string, unknown>) : null;
    const details =
      body && body['details'] && typeof body['details'] === 'object'
        ? (body['details'] as Record<string, unknown>)
        : null;

    appendViolations(violations, details?.['violations']);
    appendViolations(violations, body?.['violations']);

    if (details && Array.isArray(details['calendar_conflicts'])) {
      for (const c of details['calendar_conflicts']) {
        if (typeof c === 'string') {
          violations.push(c);
        } else if (c && typeof c === 'object') {
          const rec = c as Record<string, unknown>;
          if (typeof rec['summary'] === 'string') {
            violations.push(`Xung đột lịch ngoài: ${rec['summary']}`);
          }
        }
      }
    }

    const rawWarnings = body?.['soft_overflow_warnings'] ?? details?.['soft_overflow_warnings'];
    softOverflowWarnings = parseSoftOverflowWarnings(rawWarnings);

    const rawOverflow = body?.['overflow_minutes'] ?? details?.['overflow_minutes'];
    overflowMinutes = typeof rawOverflow === 'number' ? rawOverflow : undefined;
  }

  const mappedMessage = normalized.code ? DOMAIN_ERROR_MESSAGES_VI[normalized.code] : undefined;

  return {
    code: normalized.code,
    status: normalized.status,
    message: mappedMessage ?? normalized.message,
    violations,
    isOffline: normalized.isOffline,
    isTimeout: normalized.isTimeout,
    correlationId: normalized.correlationId,
    retryAfterSeconds: normalized.retryAfterSeconds,
    ...(softOverflowWarnings.length > 0 ? { softOverflowWarnings } : {}),
    ...(overflowMinutes !== undefined ? { overflowMinutes } : {}),
  };
}

@Injectable({
  providedIn: 'root',
})
export class ScheduleService {
  private readonly http = inject(HttpClient);

  private skipToastContext(): HttpContext {
    return new HttpContext().set(SKIP_GLOBAL_ERROR_TOAST, true);
  }

  getWeeklySchedule(
    weekStart?: string | null,
    roadmapId?: string | null
  ): Observable<WeeklyScheduleResponse> {
    let params = new HttpParams();
    if (weekStart) {
      params = params.set('week_start', weekStart);
    }
    if (roadmapId) {
      params = params.set('roadmap_id', roadmapId);
    }

    return this.http.get<WeeklyScheduleResponse>(API_ENDPOINTS.TASKS.SCHEDULE_WEEK, {
      params,
      withCredentials: true,
      context: this.skipToastContext(),
    });
  }

  getOverdueTasks(): Observable<TaskResponse[]> {
    return this.http.get<TaskResponse[]>(API_ENDPOINTS.TASKS.LIST, {
      params: new HttpParams().set('overdue_only', true),
      withCredentials: true,
      context: this.skipToastContext(),
    });
  }

  rescheduleTask(taskId: string, payload: RescheduleTaskRequest): Observable<TaskResponse> {
    return this.http.post<TaskResponse>(API_ENDPOINTS.TASKS.RESCHEDULE(taskId), payload, {
      withCredentials: true,
      context: this.skipToastContext(),
    });
  }

  batchMoveToBacklog(payload: BatchBacklogRequest): Observable<BatchBacklogResponse> {
    return this.http.post<BatchBacklogResponse>(SCHEDULE_EXTRA_ENDPOINTS.BATCH_BACKLOG, payload, {
      withCredentials: true,
      context: this.skipToastContext(),
    });
  }

  pauseRoadmap(
    roadmapId: string,
    payload: PauseRoadmapRequest
  ): Observable<DominoShiftRoadmapResponse> {
    return this.http.post<DominoShiftRoadmapResponse>(
      API_ENDPOINTS.ROADMAPS.PAUSE(roadmapId),
      payload,
      { withCredentials: true, context: this.skipToastContext() }
    );
  }

  resumeRoadmap(
    roadmapId: string,
    payload: ResumeRoadmapRequest = { confirm_soft_overflow: false }
  ): Observable<DominoShiftRoadmapResponse> {
    return this.http.post<DominoShiftRoadmapResponse>(
      API_ENDPOINTS.ROADMAPS.RESUME(roadmapId),
      payload,
      { withCredentials: true, context: this.skipToastContext() }
    );
  }

  reoptimizeRoadmapSchedule(roadmapId: string): Observable<ScheduleProposalResponse> {
    return this.http.post<ScheduleProposalResponse>(
      API_ENDPOINTS.ROADMAPS.REOPTIMIZE_SCHEDULE(roadmapId),
      {},
      { withCredentials: true, context: this.skipToastContext() }
    );
  }

  triggerOverdueReviseJob(
    roadmapId: string,
    disruptionCategory: DisruptionCategory | null = null
  ): Observable<SseJobTicketResponse> {
    const body: OverdueRecoveryRequest = { disruption_category: disruptionCategory };
    return this.http.post<SseJobTicketResponse>(
      API_ENDPOINTS.ROADMAPS.OVERDUE_REVISE(roadmapId),
      body,
      {
        withCredentials: true,
        context: this.skipToastContext(),
        headers: { 'Idempotency-Key': crypto.randomUUID() },
      }
    );
  }

  getScheduleChanges(
    roadmapId?: string | null,
    limit = 30
  ): Observable<ScheduleChangeHistoryResponse> {
    let params = new HttpParams().set('limit', String(limit));
    if (roadmapId) {
      params = params.set('roadmap_id', roadmapId);
    }
    return this.http.get<ScheduleChangeHistoryResponse>(
      SCHEDULE_EXTRA_ENDPOINTS.SCHEDULE_CHANGES,
      {
        params,
        withCredentials: true,
      }
    );
  }

  exportCalendarIcs(): Observable<Blob> {
    return this.http.get(SCHEDULE_EXTRA_ENDPOINTS.EXPORT_ICS, {
      responseType: 'blob',
      withCredentials: true,
      context: this.skipToastContext(),
    });
  }

  getWebcalStatus(): Observable<WebcalStatusResponseDTO> {
    return this.http.get<WebcalStatusResponseDTO>(API_ENDPOINTS.CALENDAR.WEBCAL_STATUS, {
      withCredentials: true,
    });
  }

  rotateWebcalToken(): Observable<WebcalRotateResponseDTO> {
    return this.http.post<WebcalRotateResponseDTO>(
      API_ENDPOINTS.CALENDAR.WEBCAL_ROTATE,
      {},
      { withCredentials: true, context: this.skipToastContext() }
    );
  }

  revokeWebcalToken(): Observable<WebcalRevokeResponseDTO> {
    return this.http.delete<WebcalRevokeResponseDTO>(API_ENDPOINTS.CALENDAR.WEBCAL_REVOKE, {
      withCredentials: true,
      context: this.skipToastContext(),
    });
  }

  startMvsSession(taskId: string, plannedMinutes = 15): Observable<StudySessionResponse> {
    const payload: StartSessionRequest = {
      task_ids: [taskId],
      session_mode: 'MVS',
      planned_minutes: plannedMinutes,
    };
    return this.http.post<StudySessionResponse>(API_ENDPOINTS.SESSIONS.START, payload, {
      withCredentials: true,
      context: this.skipToastContext(),
    });
  }
}
