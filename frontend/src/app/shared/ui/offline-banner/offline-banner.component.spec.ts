import { ComponentFixture, TestBed } from '@angular/core/testing';
import { computed, signal } from '@angular/core';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { OfflineBannerComponent } from './offline-banner.component';
import { NetworkStatusService } from '../../../core/services/network-status.service';

describe('OfflineBannerComponent', () => {
  let fixture: ComponentFixture<OfflineBannerComponent>;
  let isOnlineSig: ReturnType<typeof signal<boolean>>;
  let mockNetworkStatus: {
    isOnline: ReturnType<typeof signal<boolean>>;
    isOffline: ReturnType<typeof computed<boolean>>;
    checkNow: ReturnType<typeof vi.fn>;
  };

  beforeEach(async () => {
    isOnlineSig = signal<boolean>(true);
    mockNetworkStatus = {
      isOnline: isOnlineSig,
      isOffline: computed(() => !isOnlineSig()),
      checkNow: vi.fn(() => isOnlineSig()),
    };

    await TestBed.configureTestingModule({
      imports: [OfflineBannerComponent],
      providers: [{ provide: NetworkStatusService, useValue: mockNetworkStatus }],
    }).compileComponents();

    fixture = TestBed.createComponent(OfflineBannerComponent);
    fixture.detectChanges();
  });

  it('hides banner when online', () => {
    const banner = fixture.nativeElement.querySelector('[data-testid="global-offline-banner"]');
    expect(banner).toBeNull();
  });

  it('renders accessible high-contrast banner when offline and invokes checkNow on retry click', () => {
    isOnlineSig.set(false);
    fixture.detectChanges();

    const banner: HTMLElement | null = fixture.nativeElement.querySelector(
      '[data-testid="global-offline-banner"]',
    );
    expect(banner).not.toBeNull();
    expect(banner?.getAttribute('role')).toBe('status');
    expect(banner?.getAttribute('aria-live')).toBe('assertive');
    expect(banner?.textContent).toContain('Mất kết nối mạng');

    const retryBtn: HTMLButtonElement | null = fixture.nativeElement.querySelector(
      '[data-testid="offline-retry-button"]',
    );
    expect(retryBtn).not.toBeNull();
    retryBtn?.click();

    expect(mockNetworkStatus.checkNow).toHaveBeenCalledTimes(1);
  });
});
