import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { API_ENDPOINTS } from '../../../core/constants/api-endpoints';
import type { components } from '../../../core/api/schema';

export type AIConfigRequest = components['schemas']['AIProviderConfigRequest'];
export type AIConfigResponse = components['schemas']['AIProviderConfigResponse'];
export type AIConnectionResult = components['schemas']['AIConnectionTestResponse'];
export type AIConfigRollbackRequest = components['schemas']['AIProviderConfigRollbackRequest'];
export type SupportedAIProvider = components['schemas']['SupportedAIProviderResponse'];

@Injectable({ providedIn: 'root' })
export class AdminAIConfigService {
  private readonly http = inject(HttpClient);

  get(): Observable<AIConfigResponse> {
    return this.http.get<AIConfigResponse>(API_ENDPOINTS.ADMIN_AI_CONFIG.BASE, {
      withCredentials: true,
    });
  }

  history(): Observable<AIConfigResponse[]> {
    return this.http.get<AIConfigResponse[]>(API_ENDPOINTS.ADMIN_AI_CONFIG.HISTORY, {
      withCredentials: true,
    });
  }

  save(body: AIConfigRequest): Observable<AIConfigResponse> {
    return this.http.put<AIConfigResponse>(API_ENDPOINTS.ADMIN_AI_CONFIG.BASE, body, {
      withCredentials: true,
    });
  }

  test(body: AIConfigRequest): Observable<AIConnectionResult> {
    return this.http.post<AIConnectionResult>(API_ENDPOINTS.ADMIN_AI_CONFIG.TEST, body, {
      withCredentials: true,
    });
  }

  rollback(body: AIConfigRollbackRequest): Observable<AIConfigResponse> {
    return this.http.post<AIConfigResponse>(API_ENDPOINTS.ADMIN_AI_CONFIG.ROLLBACK, body, {
      withCredentials: true,
    });
  }
}
