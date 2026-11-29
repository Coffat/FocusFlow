import { DestroyRef, Injectable, computed, inject, signal } from '@angular/core';
import { AppToastService } from './app-toast.service';

@Injectable({
  providedIn: 'root',
})
export class NetworkStatusService {
  private readonly destroyRef = inject(DestroyRef);
  private readonly appToast = inject(AppToastService);

  private readonly _isOnline = signal<boolean>(this.readNavigatorOnline());
  readonly isOnline = this._isOnline.asReadonly();
  readonly isOffline = computed(() => !this._isOnline());

  private readonly _lastChangedAt = signal<number | null>(null);
  readonly lastChangedAt = this._lastChangedAt.asReadonly();

  private readonly handleOnline = (): void => {
    this.updateStatus(true);
  };

  private readonly handleOffline = (): void => {
    this.updateStatus(false);
  };

  constructor() {
    if (typeof window !== 'undefined') {
      window.addEventListener('online', this.handleOnline);
      window.addEventListener('offline', this.handleOffline);

      this.destroyRef.onDestroy(() => {
        window.removeEventListener('online', this.handleOnline);
        window.removeEventListener('offline', this.handleOffline);
      });
    }
  }

  checkNow(): boolean {
    const currentOnline = this.readNavigatorOnline();
    this.updateStatus(currentOnline);
    return currentOnline;
  }

  private updateStatus(nextOnline: boolean): void {
    const wasOnline = this._isOnline();
    if (wasOnline === nextOnline) {
      return;
    }

    this._isOnline.set(nextOnline);
    this._lastChangedAt.set(Date.now());

    if (!wasOnline && nextOnline) {
      this.appToast.success('Đã kết nối lại mạng', 'Kết nối đã được khôi phục.');
    }
  }

  private readNavigatorOnline(): boolean {
    if (typeof navigator === 'undefined' || typeof navigator.onLine !== 'boolean') {
      return true;
    }
    return navigator.onLine;
  }
}
