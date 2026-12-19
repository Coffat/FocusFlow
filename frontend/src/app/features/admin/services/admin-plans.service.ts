import { inject, Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import type { components } from '../../../core/api/schema';

export type BillingCatalog = components['schemas']['BillingCatalogDTO'];
export type ManagedBillingPlan = components['schemas']['ManagedBillingPlan'];
export type UpdateBillingCatalog = components['schemas']['UpdateBillingCatalogRequest'];

@Injectable({ providedIn: 'root' })
export class AdminPlansService {
  private readonly http = inject(HttpClient);
  private readonly url = '/api/v1/admin/plans';
  getCatalog() { return this.http.get<BillingCatalog>(this.url, { withCredentials: true }); }
  getHistory() { return this.http.get<BillingCatalog[]>(`${this.url}/history`, { withCredentials: true }); }
  update(request: UpdateBillingCatalog) {
    return this.http.put<BillingCatalog>(this.url, request, { withCredentials: true });
  }
}
