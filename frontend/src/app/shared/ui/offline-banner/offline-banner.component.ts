import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { NetworkStatusService } from '../../../core/services/network-status.service';

@Component({
  selector: 'ff-offline-banner',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (networkStatus.isOffline()) {
      <div
        data-testid="global-offline-banner"
        role="status"
        aria-live="assertive"
        class="fixed bottom-5 left-1/2 z-50 flex max-w-[calc(100vw-2rem)] -translate-x-1/2 items-center gap-3 rounded-full border border-[var(--outline)]/25 bg-[var(--inverse-surface)] px-4 py-2 text-[var(--inverse-on-surface)] shadow-xl backdrop-blur-md"
      >
        <span
          class="h-2.5 w-2.5 shrink-0 animate-pulse rounded-full bg-[var(--warning)] motion-reduce:animate-none"
          aria-hidden="true"
        ></span>

        <span class="whitespace-nowrap text-xs font-medium leading-none">
          Mất kết nối mạng
        </span>

        <span
          class="h-3.5 w-px shrink-0 bg-[var(--inverse-on-surface)]/20"
          aria-hidden="true"
        ></span>

        <button
          type="button"
          data-testid="offline-retry-button"
          (click)="onRetryConnection()"
          class="inline-flex min-h-7 shrink-0 cursor-pointer items-center justify-center rounded-full bg-[var(--inverse-on-surface)]/15 px-2.5 py-1 text-[11px] font-medium leading-none text-[var(--inverse-on-surface)] transition-[background-color,opacity] duration-150 hover:bg-[var(--inverse-on-surface)]/25 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--warning)]"
        >
          Thử lại
        </button>
      </div>
    }
  `,
})
export class OfflineBannerComponent {
  readonly networkStatus = inject(NetworkStatusService);

  onRetryConnection(): void {
    this.networkStatus.checkNow();
  }
}
