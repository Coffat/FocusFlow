import { HttpClient, HttpContext } from '@angular/common/http';
import { Injectable, computed, inject, signal } from '@angular/core';
import { firstValueFrom } from 'rxjs';
import { AUTH_ENDPOINTS } from '../../constant/api.constant';
import type { paths } from '../api/schema';
import { HTTP_TIMEOUT_MS } from '../interceptors/timeout.interceptor';

export type AuthConfigResponse =
  paths['/api/v1/auth/config']['get']['responses']['200']['content']['application/json'];

const AUTH_CONFIG_BOOT_TIMEOUT_MS = 5000;

const DEFAULT_AUTH_CONFIG: AuthConfigResponse = {
  google_client_id: '',
  google_sso_enabled: false,
};

@Injectable({
  providedIn: 'root',
})
export class AuthConfigService {
  private readonly http = inject(HttpClient, { optional: true });
  private readonly _config = signal<AuthConfigResponse>(DEFAULT_AUTH_CONFIG);
  private readonly _loaded = signal<boolean>(false);

  readonly config = this._config.asReadonly();
  readonly loaded = this._loaded.asReadonly();
  readonly googleClientId = computed<string>(() => this._config().google_client_id.trim());
  readonly googleSsoEnabled = computed<boolean>(
    () => Boolean(this._config().google_sso_enabled && this.googleClientId().length > 0),
  );

  async loadConfig(): Promise<void> {
    if (!this.http) {
      this._config.set(DEFAULT_AUTH_CONFIG);
      this._loaded.set(true);
      return;
    }

    try {
      const response = await firstValueFrom(
        this.http.get<AuthConfigResponse>(AUTH_ENDPOINTS.CONFIG, {
          context: new HttpContext().set(HTTP_TIMEOUT_MS, AUTH_CONFIG_BOOT_TIMEOUT_MS),
        }),
      );
      this._config.set({
        google_client_id: response?.google_client_id ?? '',
        google_sso_enabled: Boolean(response?.google_sso_enabled),
      });
    } catch {
      this._config.set(DEFAULT_AUTH_CONFIG);
    } finally {
      this._loaded.set(true);
    }
  }
}
