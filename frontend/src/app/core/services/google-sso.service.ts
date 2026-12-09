import { Injectable, inject } from '@angular/core';
import { Subject } from 'rxjs';
import { AuthConfigService } from './auth-config.service';

export interface GoogleCredentialResponse {
  credential: string;
  select_by: string;
}

export interface GoogleTokenResponse {
  access_token: string;
  expires_in: number;
  scope: string;
  token_type: string;
  error: string;
}

export interface GoogleTokenClient {
  requestAccessToken: () => void;
}

export interface GoogleIdAccounts {
  initialize: (options: { client_id: string; callback: (response: GoogleCredentialResponse) => void }) => void;
  prompt: () => void;
  renderButton: (element: HTMLElement, options: Record<string, string>) => void;
}

export interface GoogleOAuth2 {
  initTokenClient: (options: { client_id: string; scope: string; callback: (response: GoogleTokenResponse) => void }) => GoogleTokenClient;
}

export interface GoogleGlobal {
  accounts: {
    id: GoogleIdAccounts;
    oauth2: GoogleOAuth2;
  };
}

declare global {
  interface Window {
    google: GoogleGlobal;
  }
}

@Injectable({
  providedIn: 'root'
})
export class GoogleSsoService {
  private readonly authConfig = inject(AuthConfigService);

  credentialSubject = new Subject<string>();
  credential$ = this.credentialSubject.asObservable();

  tokenSubject = new Subject<string>();
  token$ = this.tokenSubject.asObservable();

  errorSubject = new Subject<string>();
  error$ = this.errorSubject.asObservable();

  tokenClient: GoogleTokenClient = {
    requestAccessToken: () => {}
  };
  hasTokenClient = false;
  isInitialized = false;

  hasGoogleSdk(): boolean {
    return Boolean('google' in window && window.google && window.google.accounts);
  }

  getGoogle(): GoogleGlobal {
    return window.google;
  }

  initialize() {
    const clientId = this.authConfig.googleClientId();
    if (!this.authConfig.googleSsoEnabled() || !clientId) {
      this.hasTokenClient = false;
      this.isInitialized = false;
      return;
    }

    if (!this.hasGoogleSdk()) {
      return;
    }

    try {
      const google = this.getGoogle();

      google.accounts.id.initialize({
        client_id: clientId,
        callback: (response: GoogleCredentialResponse) => {
          if (response.credential.length > 0) {
            this.credentialSubject.next(response.credential);
          }
        }
      });

      this.tokenClient = google.accounts.oauth2.initTokenClient({
        client_id: clientId,
        scope: 'email profile openid',
        callback: (response: GoogleTokenResponse) => {
          if (response.access_token.length > 0) {
            this.tokenSubject.next(response.access_token);
          } else if (response.error.length > 0) {
            this.errorSubject.next(response.error);
          }
        }
      });

      this.hasTokenClient = true;
      this.isInitialized = true;
    } catch (err) {
      const errorMsg = (err as Error).message || 'Google SSO initialization error';
      this.errorSubject.next(errorMsg);
    }
  }

  requestGoogleSignIn() {
    if (!this.authConfig.googleSsoEnabled() || !this.authConfig.googleClientId()) {
      this.errorSubject.next('Đăng nhập Google hiện chưa được kích hoạt trên hệ thống.');
      return;
    }

    if (!this.isInitialized) {
      this.initialize();
    }

    if (this.hasTokenClient) {
      try {
        this.tokenClient.requestAccessToken();
      } catch (err) {
        this.errorSubject.next('Không thể khởi tạo phiên đăng nhập Google. Vui lòng thử lại.');
      }
      return;
    }

    if (this.hasGoogleSdk()) {
      try {
        const google = this.getGoogle();
        google.accounts.id.prompt();
      } catch (err) {
        this.errorSubject.next('Không thể mở hộp thoại Google SSO.');
      }
    } else {
      this.errorSubject.next('Thư viện Google Identity Services chưa tải xong. Vui lòng tải lại trang.');
    }
  }
}
