import { TestBed } from '@angular/core/testing';
import {
  ActivatedRouteSnapshot,
  Router,
  RouterStateSnapshot,
  UrlTree,
  provideRouter,
} from '@angular/router';
import { Observable, firstValueFrom, of } from 'rxjs';
import { signal } from '@angular/core';
import { guestGuard } from './guest.guard';
import { AuthService, User } from '../services/auth.service';

describe('guestGuard', () => {
  let router: Router;
  let isAuthenticatedSignal: ReturnType<typeof signal<boolean>>;
  let currentUserSignal: ReturnType<typeof signal<User | null>>;
  let mockAuthService: {
    isAuthenticated: ReturnType<typeof signal<boolean>>;
    currentUser: ReturnType<typeof signal<User | null>>;
    checkSession: ReturnType<typeof vi.fn>;
  };

  const dummyRoute = {} as ActivatedRouteSnapshot;
  const dummyState = { url: '/sign-in' } as RouterStateSnapshot;

  beforeEach(() => {
    isAuthenticatedSignal = signal<boolean>(false);
    currentUserSignal = signal<User | null>(null);
    mockAuthService = {
      isAuthenticated: isAuthenticatedSignal,
      currentUser: currentUserSignal,
      checkSession: vi.fn(),
    };

    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        { provide: AuthService, useValue: mockAuthService },
      ],
    });

    router = TestBed.inject(Router);
  });

  it('cho phép truy cập /sign-in khi chưa đăng nhập (checkSession trả về false)', async () => {
    isAuthenticatedSignal.set(false);
    mockAuthService.checkSession.mockReturnValue(of(false));

    const result$ = TestBed.runInInjectionContext(() =>
      guestGuard(dummyRoute, dummyState),
    ) as Observable<boolean | UrlTree>;

    const decision = await firstValueFrom(result$);
    expect(decision).toBe(true);
  });

  it('chuyển hướng LEARNER đã đăng nhập (cached) sang /dashboard', () => {
    isAuthenticatedSignal.set(true);
    currentUserSignal.set({
      id: 'learner-1',
      email: 'learner@focusflow.ai',
      fullName: 'Learner',
      role: 'LEARNER',
      tier: 'FREE',
      createdAt: '2026-01-01T00:00:00Z',
    });

    const result = TestBed.runInInjectionContext(() => guestGuard(dummyRoute, dummyState));
    expect(result).toBeInstanceOf(UrlTree);
    expect(router.serializeUrl(result as UrlTree)).toBe('/dashboard');
    expect(mockAuthService.checkSession).not.toHaveBeenCalled();
  });

  it('chuyển hướng ADMIN đã đăng nhập (cached) sang /admin', () => {
    isAuthenticatedSignal.set(true);
    currentUserSignal.set({
      id: 'admin-1',
      email: 'admin@focusflow.vn',
      fullName: 'Admin',
      role: 'ADMIN',
      tier: 'PREMIUM',
      createdAt: '2026-01-01T00:00:00Z',
    });

    const result = TestBed.runInInjectionContext(() => guestGuard(dummyRoute, dummyState));
    expect(result).toBeInstanceOf(UrlTree);
    expect(router.serializeUrl(result as UrlTree)).toBe('/admin');
    expect(mockAuthService.checkSession).not.toHaveBeenCalled();
  });

  it('gọi checkSession và chuyển hướng LEARNER sang /dashboard', async () => {
    isAuthenticatedSignal.set(false);
    mockAuthService.checkSession.mockImplementation(() => {
      currentUserSignal.set({
        id: 'learner-2',
        email: 'learner2@focusflow.ai',
        fullName: 'Learner 2',
        role: 'LEARNER',
        tier: 'FREE',
        createdAt: '2026-01-01T00:00:00Z',
      });
      return of(true);
    });

    const result$ = TestBed.runInInjectionContext(() =>
      guestGuard(dummyRoute, dummyState),
    ) as Observable<boolean | UrlTree>;

    const decision = await firstValueFrom(result$);
    expect(decision).toBeInstanceOf(UrlTree);
    expect(router.serializeUrl(decision as UrlTree)).toBe('/dashboard');
  });

  it('gọi checkSession và chuyển hướng ADMIN sang /admin', async () => {
    isAuthenticatedSignal.set(false);
    mockAuthService.checkSession.mockImplementation(() => {
      currentUserSignal.set({
        id: 'admin-2',
        email: 'admin@focusflow.vn',
        fullName: 'Admin 2',
        role: 'ADMIN',
        tier: 'PREMIUM',
        createdAt: '2026-01-01T00:00:00Z',
      });
      return of(true);
    });

    const result$ = TestBed.runInInjectionContext(() =>
      guestGuard(dummyRoute, dummyState),
    ) as Observable<boolean | UrlTree>;

    const decision = await firstValueFrom(result$);
    expect(decision).toBeInstanceOf(UrlTree);
    expect(router.serializeUrl(decision as UrlTree)).toBe('/admin');
  });
});
