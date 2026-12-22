import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import { components } from '../api/schema';
import { API_ENDPOINTS } from '../constants/api-endpoints';

export type RoadmapReportSummary = components['schemas']['AnalyticsSummaryResponse'];

@Injectable({ providedIn: 'root' })
export class RoadmapReportService {
  private readonly http = inject(HttpClient);

  getSummary(roadmapId: string): Observable<RoadmapReportSummary> {
    return this.http.get<RoadmapReportSummary>(API_ENDPOINTS.ANALYTICS.SUMMARY, {
      params: new HttpParams().set('roadmap_id', roadmapId),
      withCredentials: true,
    });
  }
}
