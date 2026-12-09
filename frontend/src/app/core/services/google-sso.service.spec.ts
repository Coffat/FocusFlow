import { TestBed } from '@angular/core/testing';
import { signal } from '@angular/core';
import { AuthConfigService } from './auth-config.service';
import { GoogleSsoService, type GoogleGlobal } from './google-sso.service';

describe('GoogleSsoService', () => {
  let service: GoogleSsoService;
  let googleClientIdSignal: ReturnType<typeof signal<string>>;
  let googleSsoEnabledSignal: ReturnType<typeof signal<boolean>>;
  let originalGoogle: GoogleGlobal | undefined;

  const idInitSpy = vi.fn();
  const promptSpy = vi.fn();
  const requestAccessTokenSpy = vi.fn();
  const initTokenClientSpy = vi.fn(() => ({
    requestAccessToken: requestAccessTokenSpy,
  }));

  beforeEach(() => {
    vi.clearAllMocks();
    originalGoogle = (window as { google?: GoogleGlobal }).google;

    googleClientIdSignal = signal('runtime-client-id.apps.googleusercontent.com');
    googleSsoEnabledSignal = signal(true);

    (window as { google?: GoogleGlobal }).google = {
      accounts: {
        id: {
          initialize: idInitSpy,
          prompt: promptSpy,
          renderButton: vi.fn(),
        },
        oauth2: {
          initTokenClient: initTokenClientSpy,
        },
      },
    };

    TestBed.configureTestingModule({
      providers: [
        GoogleSsoService,
        {
          provide: AuthConfigService,
          useValue: {
            googleClientId: googleClientIdSignal.asReadonly(),
            googleSsoEnabled: googleSsoEnabledSignal.asReadonly(),
          },
        },
      ],
    });

    service = TestBed.inject(GoogleSsoService);
  });

  afterEach(() => {
    (window as { google?: GoogleGlobal }).google = originalGoogle;
  });

  it('initializes Google SDK using runtime client_id from AuthConfigService', () => {
    service.initialize();

    expect(service.isInitialized).toBe(true);
    expect(idInitSpy).toHaveBeenCalledWith(
      expect.objectContaining({
        client_id: 'runtime-client-id.apps.googleusercontent.com',
      }),
    );
    expect(initTokenClientSpy).toHaveBeenCalledWith(
      expect.objectContaining({
        client_id: 'runtime-client-id.apps.googleusercontent.com',
      }),
    );

    service.requestGoogleSignIn();
    expect(requestAccessTokenSpy).toHaveBeenCalledTimes(1);
  });

  it('skips initialization and emits Vietnamese error when Google SSO is disabled or empty', () => {
    googleClientIdSignal.set('');
    googleSsoEnabledSignal.set(false);

    const errors: string[] = [];
    const sub = service.error$.subscribe((msg) => errors.push(msg));

    service.initialize();
    expect(service.isInitialized).toBe(false);
    expect(idInitSpy).not.toHaveBeenCalled();

    service.requestGoogleSignIn();
    expect(requestAccessTokenSpy).not.toHaveBeenCalled();
    expect(errors).toEqual(['Đăng nhập Google hiện chưa được kích hoạt trên hệ thống.']);
    sub.unsubscribe();
  });
});
