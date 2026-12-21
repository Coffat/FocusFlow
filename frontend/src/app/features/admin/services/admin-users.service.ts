import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import { API_ENDPOINTS } from '../../../core/constants/api-endpoints';
import type { components } from '../../../core/api/schema';

export type AdminUserDTO = components['schemas']['AdminUserDTO'];
export type AdminUserListDTO = components['schemas']['AdminUserListDTO'];
export type AdminLockUserRequestDTO = components['schemas']['AdminLockUserRequestDTO'];
export type AdminChangeTierRequestDTO = components['schemas']['AdminChangeTierRequestDTO'];
export type AdminUpdateQuotaRequestDTO = components['schemas']['AdminUpdateQuotaRequestDTO'];
export type AdminRevealPiiRequestDTO = components['schemas']['AdminRevealPiiRequestDTO'];
export type AdminRevealPiiResponseDTO = components['schemas']['AdminRevealPiiResponseDTO'];

export interface AdminUsersQueryParams {
  search?: string;
  tier?: string;
  is_locked?: boolean;
  limit?: number;
  offset?: number;
}

@Injectable({ providedIn: 'root' })
export class AdminUsersService {
  private readonly http = inject(HttpClient);

  listUsers(params?: AdminUsersQueryParams): Observable<AdminUserListDTO> {
    let httpParams = new HttpParams();
    if (params?.search?.trim()) {
      httpParams = httpParams.set('search', params.search.trim());
    }
    if (params?.tier && params.tier !== 'ALL') {
      httpParams = httpParams.set('tier', params.tier);
    }
    if (params?.is_locked !== undefined) {
      httpParams = httpParams.set('is_locked', String(params.is_locked));
    }
    if (params?.limit !== undefined) {
      httpParams = httpParams.set('limit', String(params.limit));
    }
    if (params?.offset !== undefined) {
      httpParams = httpParams.set('offset', String(params.offset));
    }
    return this.http.get<AdminUserListDTO>(API_ENDPOINTS.ADMIN_USERS.LIST, {
      withCredentials: true,
      params: httpParams,
    });
  }

  getUserDetail(userId: string): Observable<AdminUserDTO> {
    return this.http.get<AdminUserDTO>(API_ENDPOINTS.ADMIN_USERS.DETAIL(userId), {
      withCredentials: true,
    });
  }

  setLock(id: string, body: AdminLockUserRequestDTO): Observable<AdminUserDTO> {
    return this.http.patch<AdminUserDTO>(API_ENDPOINTS.ADMIN_USERS.LOCK(id), body, {
      withCredentials: true,
    });
  }

  changeTier(id: string, body: AdminChangeTierRequestDTO): Observable<AdminUserDTO> {
    return this.http.patch<AdminUserDTO>(API_ENDPOINTS.ADMIN_USERS.TIER(id), body, {
      withCredentials: true,
    });
  }

  updateQuota(id: string, body: AdminUpdateQuotaRequestDTO): Observable<AdminUserDTO> {
    return this.http.patch<AdminUserDTO>(API_ENDPOINTS.ADMIN_USERS.QUOTA(id), body, {
      withCredentials: true,
    });
  }

  revealPii(id: string, body: AdminRevealPiiRequestDTO): Observable<AdminRevealPiiResponseDTO> {
    return this.http.post<AdminRevealPiiResponseDTO>(API_ENDPOINTS.ADMIN_USERS.REVEAL_PII(id), body, {
      withCredentials: true,
    });
  }
}
