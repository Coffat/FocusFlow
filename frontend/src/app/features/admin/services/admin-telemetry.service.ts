import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import { API_ENDPOINTS } from '../../../core/constants/api-endpoints';
import type { components } from '../../../core/api/schema';

export type AdminAIQualityTelemetryResponse =
  components['schemas']['AdminAIQualityTelemetryResponse'];

export interface AdminTelemetryQueryParams {
  windowDays?: number | null;
  allTime?: boolean;
  userId?: string | null;
  roadmapId?: string | null;
}

@Injectable({
  providedIn: 'root',
})
export class AdminTelemetryService {
  private readonly http = inject(HttpClient);

  getAiQualityTelemetry(
    params?: AdminTelemetryQueryParams,
  ): Observable<AdminAIQualityTelemetryResponse> {
    let httpParams = new HttpParams();

    if (params?.allTime) {
      httpParams = httpParams.set('all_time', 'true');
    } else if (params?.windowDays !== undefined && params?.windowDays !== null) {
      httpParams = httpParams.set('window_days', String(params.windowDays));
    }

    const trimmedUserId = params?.userId?.trim();
    if (trimmedUserId && trimmedUserId.length > 0) {
      httpParams = httpParams.set('user_id', trimmedUserId);
    }

    const trimmedRoadmapId = params?.roadmapId?.trim();
    if (trimmedRoadmapId && trimmedRoadmapId.length > 0) {
      httpParams = httpParams.set('roadmap_id', trimmedRoadmapId);
    }

    return this.http.get<AdminAIQualityTelemetryResponse>(
      API_ENDPOINTS.ADMIN_TELEMETRY.AI_QUALITY,
      {
        withCredentials: true,
        params: httpParams,
      },
    );
  }
}
