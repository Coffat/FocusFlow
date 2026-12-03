import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import { API_ENDPOINTS } from '../../../core/constants/api-endpoints';
import type { components } from '../../../core/api/schema';

export type AdminBillingTransactionDTO = components['schemas']['AdminBillingTransactionDTO'];
export type AdminBillingSummaryDTO = components['schemas']['AdminBillingSummaryDTO'];
export type AdminBillingTransactionListDTO = components['schemas']['AdminBillingTransactionListDTO'];
export type AdminReconcileRequestDTO = components['schemas']['AdminReconcileRequestDTO'];
export type AdminGatewayReconcileRequestDTO =
  components['schemas']['AdminGatewayReconcileRequestDTO'];
export type AdminGatewayReconcileResultDTO =
  components['schemas']['AdminGatewayReconcileResultDTO'];
export type PaymentTransactionDTO = components['schemas']['PaymentTransactionDTO'];

export interface AdminBillingQueryParams {
  status?: string;
  payment_method?: string;
  search?: string;
  created_from?: string;
  created_to?: string;
  limit?: number;
  offset?: number;
}

@Injectable({
  providedIn: 'root',
})
export class AdminBillingService {
  private readonly http = inject(HttpClient);

  listTransactions(params?: AdminBillingQueryParams): Observable<AdminBillingTransactionListDTO> {
    let httpParams = new HttpParams();
    if (params?.status && params.status !== 'ALL') {
      httpParams = httpParams.set('status', params.status);
    }
    if (params?.payment_method && params.payment_method !== 'ALL') {
      httpParams = httpParams.set('payment_method', params.payment_method);
    }
    if (params?.search && params.search.trim().length > 0) {
      httpParams = httpParams.set('search', params.search.trim());
    }
    if (params?.created_from) {
      httpParams = httpParams.set('created_from', params.created_from);
    }
    if (params?.created_to) {
      httpParams = httpParams.set('created_to', params.created_to);
    }
    if (params?.limit !== undefined) {
      httpParams = httpParams.set('limit', String(params.limit));
    }
    if (params?.offset !== undefined) {
      httpParams = httpParams.set('offset', String(params.offset));
    }

    return this.http.get<AdminBillingTransactionListDTO>(
      API_ENDPOINTS.ADMIN_BILLING.TRANSACTIONS,
      {
        withCredentials: true,
        params: httpParams,
      },
    );
  }

  reconcileTransaction(
    transactionId: string,
    body: AdminReconcileRequestDTO,
  ): Observable<PaymentTransactionDTO> {
    return this.http.post<PaymentTransactionDTO>(
      API_ENDPOINTS.ADMIN_BILLING.RECONCILE(transactionId),
      body,
      { withCredentials: true },
    );
  }

  reconcileViaGateway(
    transactionId: string,
    body: AdminGatewayReconcileRequestDTO,
  ): Observable<AdminGatewayReconcileResultDTO> {
    return this.http.post<AdminGatewayReconcileResultDTO>(
      API_ENDPOINTS.ADMIN_BILLING.RECONCILE_GATEWAY(transactionId),
      body,
      { withCredentials: true },
    );
  }
}
