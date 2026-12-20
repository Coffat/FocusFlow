import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import { API_ENDPOINTS } from '../../../core/constants/api-endpoints';
import type { components } from '../../../core/api/schema';

export type AdminOutboxFailures = components['schemas']['AdminOutboxFailuresDTO'];

export type AdminOperationsDashboardDTO = components['schemas']['AdminOperationsDashboardDTO'];

@Injectable({ providedIn: 'root' })
export class AdminDashboardService {
  private readonly http = inject(HttpClient);

  getOverview(windowDays = 30): Observable<AdminOperationsDashboardDTO> {
    return this.http.get<AdminOperationsDashboardDTO>(API_ENDPOINTS.ADMIN_DASHBOARD.OVERVIEW, {
      withCredentials: true,
      params: new HttpParams().set('window_days', String(windowDays)),
    });
  }

  getOutboxFailures(limit = 20, offset = 0): Observable<AdminOutboxFailures> {
    return this.http.get<AdminOutboxFailures>('/api/v1/admin/dashboard/outbox', {
      withCredentials: true, params: { limit, offset },
    });
  }

  acknowledgeOutbox(eventIds: string[]) {
    return this.http.post<void>('/api/v1/admin/dashboard/outbox/acknowledge', { event_ids: eventIds }, { withCredentials: true });
  }

  acknowledgeAllOutbox(before: string) {
    return this.http.post<void>('/api/v1/admin/dashboard/outbox/acknowledge-all', null, { withCredentials: true, params: { before } });
  }


  acknowledgeAiErrors(windowDays: number, before: string) {
    return this.http.post<void>('/api/v1/admin/dashboard/ai-errors/acknowledge', null, {
      withCredentials: true, params: { window_days: windowDays, before },
    });
  }

}
