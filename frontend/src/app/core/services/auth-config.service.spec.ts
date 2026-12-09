import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { AuthConfigService, type AuthConfigResponse } from './auth-config.service';

describe('AuthConfigService', () => {
  let service: AuthConfigService;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [AuthConfigService, provideHttpClient(), provideHttpClientTesting()],
    });
    service = TestBed.inject(AuthConfigService);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify();
  });

  it('starts with safe disabled defaults before loading', () => {
    expect(service.loaded()).toBe(false);
    expect(service.googleClientId()).toBe('');
    expect(service.googleSsoEnabled()).toBe(false);
  });

  it('loads runtime auth config from GET /api/v1/auth/config', async () => {
    const loadPromise = service.loadConfig();

    const req = httpMock.expectOne('/api/v1/auth/config');
    expect(req.request.method).toBe('GET');

    const payload: AuthConfigResponse = {
      google_client_id: 'runtime-client-id.apps.googleusercontent.com',
      google_sso_enabled: true,
    };
    req.flush(payload);

    await loadPromise;

    expect(service.loaded()).toBe(true);
    expect(service.googleClientId()).toBe('runtime-client-id.apps.googleusercontent.com');
    expect(service.googleSsoEnabled()).toBe(true);
  });

  it('keeps googleSsoEnabled false when backend returns empty client id', async () => {
    const loadPromise = service.loadConfig();

    const req = httpMock.expectOne('/api/v1/auth/config');
    req.flush({
      google_client_id: '   ',
      google_sso_enabled: true,
    });

    await loadPromise;

    expect(service.loaded()).toBe(true);
    expect(service.googleClientId()).toBe('');
    expect(service.googleSsoEnabled()).toBe(false);
  });

  it('falls back safely on network error so app boot never hangs', async () => {
    const loadPromise = service.loadConfig();

    const req = httpMock.expectOne('/api/v1/auth/config');
    req.error(new ProgressEvent('error'));

    await loadPromise;

    expect(service.loaded()).toBe(true);
    expect(service.googleClientId()).toBe('');
    expect(service.googleSsoEnabled()).toBe(false);
  });
});
