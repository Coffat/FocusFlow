import { ComponentFixture, TestBed } from '@angular/core/testing';
import { signal } from '@angular/core';
import { NavigationEnd, Router, provideRouter } from '@angular/router';
import { provideNoopAnimations } from '@angular/platform-browser/animations';
import { Subject, of, throwError } from 'rxjs';
import { HttpErrorResponse } from '@angular/common/http';
import { ConsentRequiredComponent } from './consent-required.component';
import { AuthService } from '../../../core/services/auth.service';
import { AppToastService } from '../../../core/services/app-toast.service';
import { DEFAULT_POLICY_VERSION } from '../../../models/auth.interface';

describe('ConsentRequiredComponent', () => {
  let fixture: ComponentFixture<ConsentRequiredComponent>;
  let component: ConsentRequiredComponent;
  let router: Router;
  let routerEvents$: Subject<NavigationEnd>;
  let isAuthenticatedSignal: ReturnType<typeof signal<boolean>>;
  let currentUserSignal: ReturnType<typeof signal<{ requiresConsent?: boolean } | null>>;
  let mockAuthService: {
    isAuthenticated: ReturnType<typeof signal<boolean>>;
    currentUser: ReturnType<typeof signal<{ requiresConsent?: boolean } | null>>;
    acceptPrivacyConsents: ReturnType<typeof vi.fn>;
    signOut: ReturnType<typeof vi.fn>;
  };
  let mockToast: {
    success: ReturnType<typeof vi.fn>;
  };

  beforeEach(async () => {
    isAuthenticatedSignal = signal(false);
    currentUserSignal = signal<{ requiresConsent?: boolean } | null>(null);
    routerEvents$ = new Subject<NavigationEnd>();

    mockAuthService = {
      isAuthenticated: isAuthenticatedSignal,
      currentUser: currentUserSignal,
      acceptPrivacyConsents: vi.fn(),
      signOut: vi.fn(),
    };
    mockToast = {
      success: vi.fn(),
    };

    await TestBed.configureTestingModule({
      imports: [ConsentRequiredComponent],
      providers: [
        provideRouter([]),
        provideNoopAnimations(),
        { provide: AuthService, useValue: mockAuthService },
        { provide: AppToastService, useValue: mockToast },
      ],
    }).compileComponents();

    router = TestBed.inject(Router);
    vi.spyOn(router, 'url', 'get').mockReturnValue('/dashboard');
    vi.spyOn(router, 'events', 'get').mockReturnValue(routerEvents$.asObservable());
    vi.spyOn(router, 'navigate').mockResolvedValue(true);

    fixture = TestBed.createComponent(ConsentRequiredComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('ẩn khi chưa đăng nhập', () => {
    isAuthenticatedSignal.set(false);
    currentUserSignal.set({ requiresConsent: true });
    fixture.detectChanges();

    expect(component.shouldShow()).toBe(false);
    expect(document.querySelector('[data-testid="consent-gate-submit"]')).toBeNull();
  });

  it('ẩn khi đã đăng nhập nhưng requiresConsent là false', () => {
    isAuthenticatedSignal.set(true);
    currentUserSignal.set({ requiresConsent: false });
    fixture.detectChanges();

    expect(component.shouldShow()).toBe(false);
    expect(document.querySelector('[data-testid="consent-gate-submit"]')).toBeNull();
  });

  it('ẩn trên các route miễn trừ (/privacy, /terms, /sign-in, /sign-up) kể cả khi có query/fragment', () => {
    isAuthenticatedSignal.set(true);
    currentUserSignal.set({ requiresConsent: true });

    for (const url of ['/privacy', '/terms?section=1', '/sign-in#top', '/sign-up?ref=home']) {
      routerEvents$.next(new NavigationEnd(1, url, url));
      fixture.detectChanges();
      expect(component.shouldShow()).toBe(false);
    }

    routerEvents$.next(new NavigationEnd(2, '/dashboard', '/dashboard'));
    fixture.detectChanges();
    expect(component.shouldShow()).toBe(true);
  });

  it('hiển thị khi đã đăng nhập và requiresConsent=true, khóa nút gửi cho đến khi tick đủ 2 mục bắt buộc', () => {
    isAuthenticatedSignal.set(true);
    currentUserSignal.set({ requiresConsent: true });
    fixture.detectChanges();

    expect(component.shouldShow()).toBe(true);
    const submitBtn = document.querySelector<HTMLButtonElement>('[data-testid="consent-gate-submit"]');
    expect(submitBtn).toBeTruthy();
    expect(submitBtn?.disabled).toBe(true);

    component.consentForm.patchValue({ termsPrivacyAccepted: true });
    fixture.detectChanges();
    expect(submitBtn?.disabled).toBe(true);

    component.consentForm.patchValue({ ageConfirmed16Plus: true });
    fixture.detectChanges();
    expect(submitBtn?.disabled).toBe(false);
  });

  it('gọi acceptPrivacyConsents, reset form và hiển thị toast khi submit thành công mà không điều hướng', () => {
    isAuthenticatedSignal.set(true);
    currentUserSignal.set({ requiresConsent: true });
    mockAuthService.acceptPrivacyConsents.mockImplementation(() => {
      currentUserSignal.set({ requiresConsent: false });
      return of({ message: 'ok' });
    });
    fixture.detectChanges();

    component.consentForm.setValue({
      termsPrivacyAccepted: true,
      ageConfirmed16Plus: true,
      analyticsConsent: true,
    });

    component.submit();
    fixture.detectChanges();

    expect(mockAuthService.acceptPrivacyConsents).toHaveBeenCalledWith({
      terms_privacy_accepted: true,
      age_confirmed_16_plus: true,
      analytics_consent: true,
      policy_version: DEFAULT_POLICY_VERSION,
    });
    expect(mockToast.success).toHaveBeenCalledWith(
      'Đã ghi nhận đồng ý',
      'Chào mừng bạn đến với FocusFlow.',
    );
    expect(component.shouldShow()).toBe(false);
    expect(component.consentForm.value).toEqual({
      termsPrivacyAccepted: false,
      ageConfirmed16Plus: false,
      analyticsConsent: false,
    });
    expect(router.navigate).not.toHaveBeenCalled();
  });

  it('hiển thị thông báo lỗi khi acceptPrivacyConsents thất bại', () => {
    isAuthenticatedSignal.set(true);
    currentUserSignal.set({ requiresConsent: true });
    mockAuthService.acceptPrivacyConsents.mockReturnValue(
      throwError(() => new HttpErrorResponse({ status: 500, error: { detail: 'Server error' } })),
    );
    fixture.detectChanges();

    component.consentForm.setValue({
      termsPrivacyAccepted: true,
      ageConfirmed16Plus: true,
      analyticsConsent: false,
    });

    component.submit();
    fixture.detectChanges();

    expect(component.isSubmitting()).toBe(false);
    expect(component.errorMessage()).toContain('Server error');
    expect(component.shouldShow()).toBe(true);
  });

  it('gọi signOut và chuyển về /sign-in khi bấm Đăng xuất', () => {
    isAuthenticatedSignal.set(true);
    currentUserSignal.set({ requiresConsent: true });
    fixture.detectChanges();

    component.logout();

    expect(mockAuthService.signOut).toHaveBeenCalledTimes(1);
    expect(router.navigate).toHaveBeenCalledWith(['/sign-in']);
  });
});
