import { ComponentFixture, TestBed } from '@angular/core/testing';
import { signal } from '@angular/core';
import { ActivatedRoute, convertToParamMap, provideRouter, Router } from '@angular/router';
import { Subject, of, throwError, Observable } from 'rxjs';
import { HttpErrorResponse } from '@angular/common/http';
import { SignInComponent } from './sign-in.component';
import { AuthService } from '../../../core/services/auth.service';
import { AuthConfigService } from '../../../core/services/auth-config.service';
import { AppToastService } from '../../../core/services/app-toast.service';
import { GoogleSsoService } from '../../../core/services/google-sso.service';
import { LoginResponse } from '../../../models/auth.interface';

describe('SignInComponent', () => {
  let component: SignInComponent;
  let fixture: ComponentFixture<SignInComponent>;
  let router: Router;

  let credentialSubject: Subject<string>;
  let tokenSubject: Subject<string>;
  let errorSubject: Subject<string>;

  const mockAuthService = {
    signIn: vi.fn(),
    signInWithGoogle: vi.fn()
  };

  const mockGoogleSsoEnabled = signal<boolean>(true);
  const mockAuthConfigService = {
    googleClientId: signal('test-google-client-id').asReadonly(),
    googleSsoEnabled: mockGoogleSsoEnabled.asReadonly(),
  };

  const mockGoogleSsoService: {
    credential$: Observable<string>;
    token$: Observable<string>;
    error$: Observable<string>;
    initialize: ReturnType<typeof vi.fn>;
    requestGoogleSignIn: ReturnType<typeof vi.fn>;
  } = {
    credential$: of(''),
    token$: of(''),
    error$: of(''),
    initialize: vi.fn(),
    requestGoogleSignIn: vi.fn()
  };

  const mockLoginResponse: LoginResponse = {
    expiresIn: 3600,
    user: {
      id: 'usr-123',
      email: 'alex@example.com',
      fullName: 'Alex Johnson',
      role: 'learner',
      tier: 'free',
      createdAt: '2026-11-01T00:00:00Z'
    }
  };

  const mockAdminLoginResponse: LoginResponse = {
    expiresIn: 3600,
    user: {
      id: 'adm-001',
      email: 'admin@focusflow.vn',
      fullName: 'FocusFlow Admin',
      role: 'ADMIN',
      tier: 'PREMIUM',
      createdAt: '2026-11-01T00:00:00Z'
    }
  };

  beforeEach(async () => {
    credentialSubject = new Subject<string>();
    tokenSubject = new Subject<string>();
    errorSubject = new Subject<string>();

    mockGoogleSsoService.credential$ = credentialSubject.asObservable();
    mockGoogleSsoService.token$ = tokenSubject.asObservable();
    mockGoogleSsoService.error$ = errorSubject.asObservable();

    mockGoogleSsoEnabled.set(true);
    vi.clearAllMocks();

    await TestBed.configureTestingModule({
      imports: [SignInComponent],
      providers: [
        provideRouter([]),
        { provide: AuthService, useValue: mockAuthService },
        { provide: AuthConfigService, useValue: mockAuthConfigService },
        { provide: GoogleSsoService, useValue: mockGoogleSsoService }
      ]
    }).compileComponents();

    fixture = TestBed.createComponent(SignInComponent);
    component = fixture.componentInstance;
    router = TestBed.inject(Router);
    vi.spyOn(router, 'navigate').mockResolvedValue(true);
    fixture.detectChanges();
  });

  it('should create and initialize form defaults', () => {
    expect(component).toBeTruthy();
    expect(component.signInForm.get('email')?.value).toBe('');
    expect(component.signInForm.get('password')?.value).toBe('');
    expect(component.signInForm.get('rememberMe')?.value).toBe(true);
    expect(component.isPasswordVisible()).toBe(false);
    expect(component.isLoading()).toBe(false);
    expect(mockGoogleSsoService.initialize).toHaveBeenCalled();
  });

  describe('Form Validation', () => {
    it('should require email and password', () => {
      const emailControl = component.signInForm.get('email');
      const passwordControl = component.signInForm.get('password');

      expect(emailControl?.valid).toBe(false);
      expect(emailControl?.errors?.['required']).toBeTruthy();
      expect(passwordControl?.valid).toBe(false);
      expect(passwordControl?.errors?.['required']).toBeTruthy();
    });

    it('should validate email format using strictEmailValidator', () => {
      const emailControl = component.signInForm.get('email');

      emailControl?.setValue('invalid-email');
      expect(emailControl?.valid).toBe(false);
      expect(emailControl?.errors?.['email']).toBe(true);

      emailControl?.setValue('valid.learner@university.edu');
      expect(emailControl?.valid).toBe(true);
    });

    it('should be valid when email and password are provided correctly', () => {
      component.signInForm.setValue({
        email: 'alex@university.edu',
        password: 'Password123!',
        rememberMe: true
      });
      expect(component.signInForm.valid).toBe(true);
    });

    it.each(['animationstart', 'change', 'focusout'])(
      'clears stale validation before submitting when autofill reports %s',
      async eventName => {
        const host: HTMLElement = fixture.nativeElement;
        host.querySelector('form')!.requestSubmit();
        fixture.detectChanges();
        expect(host.textContent).toContain('Email không được để trống');

        const email = host.querySelector<HTMLInputElement>('#work-email')!;
        const password = host.querySelector<HTMLInputElement>('#password')!;
        email.value = 'learner@gmail.com';
        password.value = ' Password123! ';
        const event = new Event(eventName, { bubbles: true });
        if (eventName === 'animationstart') {
          Object.defineProperty(event, 'animationName', {
            value: 'cdk-text-field-autofill-start'
          });
        }
        email.dispatchEvent(event);
        await fixture.whenStable();

        expect(component.signInForm.valid).toBe(true);
        expect(host.textContent).not.toContain('Email không được để trống');
        expect(host.textContent).not.toContain('Mật khẩu không được để trống');
        expect(mockAuthService.signIn).not.toHaveBeenCalled();
      }
    );
  });

  describe('Password Visibility', () => {
    it('should toggle password visibility signal', () => {
      expect(component.isPasswordVisible()).toBe(false);
      component.togglePasswordVisibility();
      expect(component.isPasswordVisible()).toBe(true);
      component.togglePasswordVisibility();
      expect(component.isPasswordVisible()).toBe(false);
    });
  });

  describe('Email & Password Sign In Submission', () => {
    it('submits credentials autofilled without input events', () => {
      mockAuthService.signIn.mockReturnValue(of(mockLoginResponse));
      const host: HTMLElement = fixture.nativeElement;
      const form = host.querySelector('form')!;
      form.requestSubmit();
      fixture.detectChanges();
      expect(host.textContent).toContain('Email không được để trống');

      host.querySelector<HTMLInputElement>('#work-email')!.value = 'Learner+study-plan@gmail.com';
      host.querySelector<HTMLInputElement>('#password')!.value = ' Password123! ';
      expect(component.signInForm.controls.email.value).toBe('');

      form.requestSubmit();
      fixture.detectChanges();

      expect(mockAuthService.signIn).toHaveBeenCalledWith({
        email: 'learner+study-plan@gmail.com',
        password: ' Password123! ',
        rememberMe: true
      });
      expect(host.textContent).not.toContain('Email không được để trống');
    });

    it('should not call authService.signIn if form is invalid and should mark controls as touched', () => {
      component.signIn();

      expect(component.signInForm.get('email')?.touched).toBe(true);
      expect(component.signInForm.get('password')?.touched).toBe(true);
      expect(mockAuthService.signIn).not.toHaveBeenCalled();
    });

    it('should call authService.signIn and navigate to /dashboard on success', () => {
      const appToast = TestBed.inject(AppToastService);
      const toastSpy = vi.spyOn(appToast, 'success');
      mockAuthService.signIn.mockReturnValue(of(mockLoginResponse));

      component.signInForm.setValue({
        email: 'ALEX@university.edu ',
        password: 'SecretPassword123',
        rememberMe: true
      });

      component.signIn();

      expect(mockAuthService.signIn).toHaveBeenCalledWith({
        email: 'alex@university.edu',
        password: 'SecretPassword123',
        rememberMe: true
      });
      expect(component.isLoading()).toBe(false);
      expect(toastSpy).toHaveBeenCalledWith(
        'Đăng nhập thành công',
        'Chào mừng bạn trở lại FocusFlow.',
      );
      expect(router.navigate).toHaveBeenCalledWith(['/dashboard']);
      expect(component.errorMessage()).toBe('');
    });

    it('should navigate to /admin when an ADMIN signs in with email and password', () => {
      mockAuthService.signIn.mockReturnValue(of(mockAdminLoginResponse));

      component.signInForm.setValue({
        email: 'admin@focusflow.vn',
        password: 'AdminPassword123',
        rememberMe: true
      });

      component.signIn();

      expect(router.navigate).toHaveBeenCalledWith(['/admin']);
    });

    it('should handle signIn error and display error message', () => {
      const errorResponse = new HttpErrorResponse({
        error: { detail: 'Invalid credentials' },
        status: 401,
        statusText: 'Unauthorized'
      });
      mockAuthService.signIn.mockReturnValue(throwError(() => errorResponse));

      component.signInForm.setValue({
        email: 'alex@university.edu',
        password: 'WrongPassword',
        rememberMe: false
      });

      component.signIn();

      expect(component.isLoading()).toBe(false);
      expect(component.errorMessage()).toContain('Invalid credentials');
      expect(router.navigate).not.toHaveBeenCalled();
    });
  });

  describe('Google SSO Flow', () => {
    it('should trigger googleSsoService.requestGoogleSignIn when signInWithGoogle is called', () => {
      component.signInWithGoogle();

      expect(component.isLoading()).toBe(true);
      expect(component.errorMessage()).toBe('');
      expect(mockGoogleSsoService.requestGoogleSignIn).toHaveBeenCalled();
    });

    it('should handle credential$ event and invoke authService.signInWithGoogle', () => {
      const appToast = TestBed.inject(AppToastService);
      const toastSpy = vi.spyOn(appToast, 'success');
      mockAuthService.signInWithGoogle.mockReturnValue(of(mockLoginResponse));

      credentialSubject.next('google-id-token-xyz');

      expect(mockAuthService.signInWithGoogle).toHaveBeenCalledWith({
        idToken: 'google-id-token-xyz',
        accessToken: ''
      });
      expect(toastSpy).toHaveBeenCalledWith(
        'Đăng nhập thành công',
        'Chào mừng bạn trở lại FocusFlow.',
      );
      expect(router.navigate).toHaveBeenCalledWith(['/dashboard']);
    });

    it('should navigate to /admin when an ADMIN signs in via Google SSO', () => {
      mockAuthService.signInWithGoogle.mockReturnValue(of(mockAdminLoginResponse));

      credentialSubject.next('google-admin-id-token');

      expect(router.navigate).toHaveBeenCalledWith(['/admin']);
    });

    it('should handle token$ event and invoke authService.signInWithGoogle', () => {
      mockAuthService.signInWithGoogle.mockReturnValue(of(mockLoginResponse));

      tokenSubject.next('google-access-token-abc');

      expect(mockAuthService.signInWithGoogle).toHaveBeenCalledWith({
        idToken: '',
        accessToken: 'google-access-token-abc'
      });
      expect(router.navigate).toHaveBeenCalledWith(['/dashboard']);
    });

    it('should handle google error$ event and update errorMessage', () => {
      errorSubject.next('popup_closed');

      expect(component.isLoading()).toBe(false);
      expect(component.errorMessage()).toBe('Xác thực tài khoản Google không thành công. Vui lòng thử lại.');
    });

    it('should handle error when authService.signInWithGoogle fails', () => {
      const errorResponse = new HttpErrorResponse({
        error: { detail: 'Google account not linked' },
        status: 400,
        statusText: 'Bad Request'
      });
      mockAuthService.signInWithGoogle.mockReturnValue(throwError(() => errorResponse));

      credentialSubject.next('bad-token');

      expect(component.isLoading()).toBe(false);
      expect(component.errorMessage()).toContain('Google account not linked');
    });

    it('hides social auth button and skips initialization when googleSsoEnabled is false', async () => {
      mockGoogleSsoEnabled.set(false);
      mockGoogleSsoService.initialize.mockClear();

      TestBed.resetTestingModule();
      await TestBed.configureTestingModule({
        imports: [SignInComponent],
        providers: [
          provideRouter([]),
          { provide: AuthService, useValue: mockAuthService },
          { provide: AuthConfigService, useValue: mockAuthConfigService },
          { provide: GoogleSsoService, useValue: mockGoogleSsoService }
        ]
      }).compileComponents();

      const localFixture = TestBed.createComponent(SignInComponent);
      localFixture.detectChanges();

      expect(mockGoogleSsoService.initialize).not.toHaveBeenCalled();
      expect((localFixture.nativeElement as HTMLElement).querySelector('app-social-auth')).toBeNull();
    });
  });

  describe('Session Expired Notice & ReturnUrl Handling', () => {
    it('displays session-expired infoMessage when query param expired=1 is present', async () => {
      TestBed.resetTestingModule();
      await TestBed.configureTestingModule({
        imports: [SignInComponent],
        providers: [
          provideRouter([]),
          {
            provide: ActivatedRoute,
            useValue: { snapshot: { queryParamMap: convertToParamMap({ expired: '1' }) } },
          },
          { provide: AuthService, useValue: mockAuthService },
          { provide: AuthConfigService, useValue: mockAuthConfigService },
          { provide: GoogleSsoService, useValue: mockGoogleSsoService },
        ],
      }).compileComponents();

      const localFixture = TestBed.createComponent(SignInComponent);
      localFixture.detectChanges();

      expect(localFixture.componentInstance.infoMessage()).toBe(
        'Phiên đăng nhập của bạn đã hết hạn. Vui lòng đăng nhập lại để tiếp tục.',
      );
    });

    it('navigates to safe returnUrl after email sign-in', async () => {
      TestBed.resetTestingModule();
      await TestBed.configureTestingModule({
        imports: [SignInComponent],
        providers: [
          provideRouter([]),
          {
            provide: ActivatedRoute,
            useValue: {
              snapshot: { queryParamMap: convertToParamMap({ returnUrl: '/roadmaps/abc?tab=plan' }) },
            },
          },
          { provide: AuthService, useValue: mockAuthService },
          { provide: AuthConfigService, useValue: mockAuthConfigService },
          { provide: GoogleSsoService, useValue: mockGoogleSsoService },
        ],
      }).compileComponents();

      const localFixture = TestBed.createComponent(SignInComponent);
      const localComponent = localFixture.componentInstance;
      const localRouter = TestBed.inject(Router);
      const navigateByUrlSpy = vi.spyOn(localRouter, 'navigateByUrl').mockResolvedValue(true);
      const navigateSpy = vi.spyOn(localRouter, 'navigate').mockResolvedValue(true);
      localFixture.detectChanges();

      mockAuthService.signIn.mockReturnValue(of(mockLoginResponse));
      localComponent.signInForm.setValue({
        email: 'alex@university.edu',
        password: 'SecretPassword123',
        rememberMe: true,
      });

      localComponent.signIn();

      expect(navigateByUrlSpy).toHaveBeenCalledWith('/roadmaps/abc?tab=plan');
      expect(navigateSpy).not.toHaveBeenCalled();
    });

    it('falls back to /dashboard when returnUrl is an unsafe external URL', async () => {
      TestBed.resetTestingModule();
      await TestBed.configureTestingModule({
        imports: [SignInComponent],
        providers: [
          provideRouter([]),
          {
            provide: ActivatedRoute,
            useValue: {
              snapshot: { queryParamMap: convertToParamMap({ returnUrl: 'https://evil.example' }) },
            },
          },
          { provide: AuthService, useValue: mockAuthService },
          { provide: AuthConfigService, useValue: mockAuthConfigService },
          { provide: GoogleSsoService, useValue: mockGoogleSsoService },
        ],
      }).compileComponents();

      const localFixture = TestBed.createComponent(SignInComponent);
      const localComponent = localFixture.componentInstance;
      const localRouter = TestBed.inject(Router);
      const navigateByUrlSpy = vi.spyOn(localRouter, 'navigateByUrl').mockResolvedValue(true);
      const navigateSpy = vi.spyOn(localRouter, 'navigate').mockResolvedValue(true);
      localFixture.detectChanges();

      mockAuthService.signIn.mockReturnValue(of(mockLoginResponse));
      localComponent.signInForm.setValue({
        email: 'alex@university.edu',
        password: 'SecretPassword123',
        rememberMe: true,
      });

      localComponent.signIn();

      expect(navigateByUrlSpy).not.toHaveBeenCalled();
      expect(navigateSpy).toHaveBeenCalledWith(['/dashboard']);
    });

    it('navigates to safe returnUrl after Google sign-in', async () => {
      TestBed.resetTestingModule();
      await TestBed.configureTestingModule({
        imports: [SignInComponent],
        providers: [
          provideRouter([]),
          {
            provide: ActivatedRoute,
            useValue: {
              snapshot: { queryParamMap: convertToParamMap({ returnUrl: '/admin' }) },
            },
          },
          { provide: AuthService, useValue: mockAuthService },
          { provide: AuthConfigService, useValue: mockAuthConfigService },
          { provide: GoogleSsoService, useValue: mockGoogleSsoService },
        ],
      }).compileComponents();

      const localFixture = TestBed.createComponent(SignInComponent);
      const localRouter = TestBed.inject(Router);
      const navigateByUrlSpy = vi.spyOn(localRouter, 'navigateByUrl').mockResolvedValue(true);
      localFixture.detectChanges();

      mockAuthService.signInWithGoogle.mockReturnValue(of(mockLoginResponse));
      credentialSubject.next('google-id-token-xyz');

      expect(navigateByUrlSpy).toHaveBeenCalledWith('/admin');
    });

    it.each([
      ['/admin/ai-config', '/admin/ai-config'],
      ['/schedule', '/admin'],
      ['/dashboard?tab=overview', '/admin'],
    ])('routes an admin with returnUrl %s to %s', async (returnUrl, expected) => {
      TestBed.resetTestingModule();
      await TestBed.configureTestingModule({
        imports: [SignInComponent],
        providers: [
          provideRouter([]),
          {
            provide: ActivatedRoute,
            useValue: {
              snapshot: { queryParamMap: convertToParamMap({ returnUrl }) },
            },
          },
          { provide: AuthService, useValue: mockAuthService },
          { provide: AuthConfigService, useValue: mockAuthConfigService },
          { provide: GoogleSsoService, useValue: mockGoogleSsoService },
        ],
      }).compileComponents();

      const localFixture = TestBed.createComponent(SignInComponent);
      const localComponent = localFixture.componentInstance;
      const localRouter = TestBed.inject(Router);
      const navigateByUrlSpy = vi.spyOn(localRouter, 'navigateByUrl').mockResolvedValue(true);
      const navigateSpy = vi.spyOn(localRouter, 'navigate').mockResolvedValue(true);
      localFixture.detectChanges();

      mockAuthService.signIn.mockReturnValue(of(mockAdminLoginResponse));
      localComponent.signInForm.setValue({
        email: 'admin@focusflow.vn',
        password: 'AdminPassword123',
        rememberMe: true,
      });

      localComponent.signIn();

      if (expected === returnUrl) expect(navigateByUrlSpy).toHaveBeenCalledWith(expected);
      else expect(navigateSpy).toHaveBeenCalledWith([expected]);
    });
  });
});
