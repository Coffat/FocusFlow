import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { NetworkStatusService } from '../../../core/services/network-status.service';

@Component({
  selector: 'ff-offline-banner',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './offline-banner.component.html',
})
export class OfflineBannerComponent {
  readonly networkStatus = inject(NetworkStatusService);

  onRetryConnection(): void {
    this.networkStatus.checkNow();
  }
}
