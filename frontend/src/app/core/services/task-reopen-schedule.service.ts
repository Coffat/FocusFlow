import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable, catchError, map, of } from 'rxjs';
import { components } from '../api/schema';
import { API_ENDPOINTS } from '../constants/api-endpoints';

export type ReopenWeeklySchedule = components['schemas']['WeeklyScheduleResponse'];

@Injectable({ providedIn: 'root' })
export class TaskReopenScheduleService {
  private readonly http = inject(HttpClient);

  getPeakPeriods(): Observable<string[]> {
    return this.http.get<components['schemas']['ProfileResponseDTO']>(API_ENDPOINTS.SETTINGS.PROFILE, {
      withCredentials: true,
    }).pipe(
      map(({ srl_profile: profile }) => profile && !profile.is_cold_start ? profile.peak_productivity_slots ?? [] : []),
      catchError(() => of([])),
    );
  }

  getWeek(weekStart: string): Observable<ReopenWeeklySchedule> {
    return this.http.get<ReopenWeeklySchedule>(API_ENDPOINTS.TASKS.SCHEDULE_WEEK, {
      params: new HttpParams().set('week_start', weekStart),
      withCredentials: true,
    });
  }
}
