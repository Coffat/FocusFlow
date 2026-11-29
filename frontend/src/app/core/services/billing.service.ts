import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import { API_ENDPOINTS } from '../constants/api-endpoints';
import type { components } from '../api/schema';

export type BillingConfigResponseDTO = components['schemas']['BillingConfigResponseDTO'];
export type BillingPlanDTO = components['schemas']['BillingPlanDTO'];
export type PaymentMethodConfigDTO = components['schemas']['PaymentMethodConfigDTO'];
export type BillingWebhookResponseDTO = components['schemas']['BillingWebhookResponseDTO'];
export type CreateCheckoutRequestDTO = components['schemas']['CreateCheckoutRequestDTO'];
export type CheckoutResponseDTO = components['schemas']['CheckoutResponseDTO'];
export type PaymentInstructionsDTO = components['schemas']['PaymentInstructionsDTO'];
export type PaymentTransactionDTO = components['schemas']['PaymentTransactionDTO'];
export type BillingPlanCode = CreateCheckoutRequestDTO['plan_code'];
export type BillingPaymentMethod = CreateCheckoutRequestDTO['payment_method'];

@Injectable({
  providedIn: 'root',
})
export class BillingService {
  private readonly http = inject(HttpClient);

  getBillingConfig(): Observable<BillingConfigResponseDTO> {
    return this.http.get<BillingConfigResponseDTO>(API_ENDPOINTS.ACCOUNT_BILLING.CONFIG, {
      withCredentials: true,
    });
  }

  createCheckout(
    planCode: BillingPlanCode,
    paymentMethod: BillingPaymentMethod = 'VIETQR',
  ): Observable<CheckoutResponseDTO> {
    const body: CreateCheckoutRequestDTO = {
      plan_code: planCode,
      payment_method: paymentMethod,
    };
    return this.http.post<CheckoutResponseDTO>(API_ENDPOINTS.ACCOUNT_BILLING.CHECKOUT, body, {
      withCredentials: true,
    });
  }

  listTransactions(limit?: number): Observable<PaymentTransactionDTO[]> {
    let params = new HttpParams();
    if (limit !== undefined) {
      params = params.set('limit', String(limit));
    }
    return this.http.get<PaymentTransactionDTO[]>(API_ENDPOINTS.ACCOUNT_BILLING.TRANSACTIONS, {
      withCredentials: true,
      params,
    });
  }

  getTransaction(transactionId: string): Observable<PaymentTransactionDTO> {
    return this.http.get<PaymentTransactionDTO>(
      API_ENDPOINTS.ACCOUNT_BILLING.TRANSACTION_BY_ID(transactionId),
      { withCredentials: true },
    );
  }

  getTransactionByRef(transactionRef: string): Observable<PaymentTransactionDTO> {
    return this.http.get<PaymentTransactionDTO>(
      API_ENDPOINTS.ACCOUNT_BILLING.TRANSACTION_BY_REF(transactionRef),
      { withCredentials: true },
    );
  }

  cancelTransaction(transactionId: string): Observable<PaymentTransactionDTO> {
    return this.http.post<PaymentTransactionDTO>(
      API_ENDPOINTS.ACCOUNT_BILLING.CANCEL_TRANSACTION(transactionId),
      {},
      { withCredentials: true },
    );
  }

  confirmMockCheckout(transactionId: string): Observable<BillingWebhookResponseDTO> {
    return this.http.post<BillingWebhookResponseDTO>(
      API_ENDPOINTS.ACCOUNT_BILLING.MOCK_CONFIRM(transactionId),
      {},
      { withCredentials: true },
    );
  }
}
