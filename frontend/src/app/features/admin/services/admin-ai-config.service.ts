import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { components } from '../../../core/api/schema';

export type AIConfigRequest = components['schemas']['AIProviderConfigRequest'];
export type AIConfigResponse = components['schemas']['AIProviderConfigResponse'];
export type AIConnectionResult = components['schemas']['AIConnectionTestResponse'];

@Injectable({ providedIn: 'root' })
export class AdminAIConfigService {
  private readonly http = inject(HttpClient);
  private readonly url = '/api/v1/admin/ai-provider-config';

  get() { return this.http.get<AIConfigResponse>(this.url, { withCredentials: true }); }
  history() { return this.http.get<AIConfigResponse[]>(`${this.url}/history`, { withCredentials: true }); }
  save(body: AIConfigRequest) { return this.http.put<AIConfigResponse>(this.url, body, { withCredentials: true }); }
  test(body: AIConfigRequest) { return this.http.post<AIConnectionResult>(`${this.url}/test`, body, { withCredentials: true }); }
}
