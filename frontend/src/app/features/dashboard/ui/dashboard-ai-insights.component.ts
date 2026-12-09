import { Component, ChangeDetectionStrategy, input, output } from '@angular/core';
import { DashboardAiInsight, DashboardAdaptationStatus } from '../models/dashboard.model';
import { AiInsightBannerComponent } from '../../../shared/components/ai-insight-banner/ai-insight-banner.component';

@Component({
  selector: 'app-dashboard-ai-insights',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [AiInsightBannerComponent],
  styles: [':host { display: block; width: 100%; }'],
  template: `
    <div class="flex flex-col gap-6">
      @if (insight(); as ins) {
        <app-ai-insight-banner
          type="insight"
          title="Phân tích Nhận thức & Hiệu suất"
          [message]="ins.summary"
          complianceBadge="Chu kỳ tự học"
          [recommendations]="ins.recommendations"
          actionLabel="Tối ưu hóa lịch"
          actionRoute="/schedule"
        />
      }

      @if (adaptation(); as adapt) {
        <app-ai-insight-banner
          type="domino_shift"
          title="Tự động điều chỉnh lịch học"
          [message]="adapt.alertMessage"
          [complianceBadge]="adapt.affectedTasksCount + ' bài tự dịch chuyển'"
          [metadata]="{ reason: adapt.rescheduleReason }"
          actionLabel="Sắp xếp lại lịch học"
          (actionClick)="onOpenAdaptation()"
        />
      }
    </div>
  `,
})
export class DashboardAiInsightsComponent {
  readonly insight = input<DashboardAiInsight | null>(null);
  readonly adaptation = input<DashboardAdaptationStatus | null>(null);
  readonly openAdaptation = output<void>();

  onOpenAdaptation(): void {
    this.openAdaptation.emit();
  }
}
