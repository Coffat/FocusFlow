import { TestBed } from '@angular/core/testing';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { NetworkStatusService } from './network-status.service';
import { AppToastService } from './app-toast.service';

describe('NetworkStatusService', () => {
  let service: NetworkStatusService;
  let mockToast: {
    success: ReturnType<typeof vi.fn>;
  };
  let onlineState = true;

  beforeEach(() => {
    onlineState = true;
    vi.spyOn(navigator, 'onLine', 'get').mockImplementation(() => onlineState);

    mockToast = {
      success: vi.fn(),
    };

    TestBed.configureTestingModule({
      providers: [{ provide: AppToastService, useValue: mockToast }],
    });

    service = TestBed.inject(NetworkStatusService);
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('initializes signals from navigator.onLine', () => {
    expect(service.isOnline()).toBe(true);
    expect(service.isOffline()).toBe(false);
    expect(service.lastChangedAt()).toBeNull();
  });

  it('updates signals on offline and online window events and shows reconnect toast', () => {
    onlineState = false;
    window.dispatchEvent(new Event('offline'));

    expect(service.isOnline()).toBe(false);
    expect(service.isOffline()).toBe(true);
    expect(service.lastChangedAt()).not.toBeNull();
    expect(mockToast.success).not.toHaveBeenCalled();

    onlineState = true;
    window.dispatchEvent(new Event('online'));

    expect(service.isOnline()).toBe(true);
    expect(service.isOffline()).toBe(false);
    expect(mockToast.success).toHaveBeenCalledWith(
      'Đã kết nối lại mạng',
      'Kết nối đã được khôi phục.',
    );
  });

  it('syncs signal when checkNow() detects connectivity change', () => {
    onlineState = false;
    expect(service.checkNow()).toBe(false);
    expect(service.isOffline()).toBe(true);

    onlineState = true;
    expect(service.checkNow()).toBe(true);
    expect(service.isOnline()).toBe(true);
    expect(mockToast.success).toHaveBeenCalledTimes(1);
  });

  it('cleans up window listeners when injector is destroyed', () => {
    const removeSpy = vi.spyOn(window, 'removeEventListener');
    TestBed.resetTestingModule();

    expect(removeSpy).toHaveBeenCalledWith('online', expect.any(Function));
    expect(removeSpy).toHaveBeenCalledWith('offline', expect.any(Function));
  });
});
