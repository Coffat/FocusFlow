import { Component, ChangeDetectionStrategy, output } from '@angular/core';
import {
  BlueprintEmptyStateComponent,
  StarterTemplate,
} from '../../../shared/components/blueprint-empty-state/blueprint-empty-state.component';

@Component({
  selector: 'app-dashboard-empty-state',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [BlueprintEmptyStateComponent],
  template: `
    <app-blueprint-empty-state
      title="Chưa có lộ trình học"
      description="Mô tả mục tiêu hoặc tải tài liệu lên để chia thành các chặng học và xếp lịch khớp với quỹ thời gian rảnh của bạn."
      ctaLabel="Tạo lộ trình đầu tiên"
      ctaRoute="/roadmaps"
      [showPreview]="true"
      [showTemplates]="false"
      templatesLinkRoute="/roadmaps"
      templatesLinkLabel="Xem kho lộ trình mẫu"
      (selectTemplate)="onSelectTemplate($event)"
      (createCustomRoadmap)="onCreateCustom()"
    />
  `,
})
export class DashboardEmptyStateComponent {
  readonly selectTemplate = output<StarterTemplate>();
  readonly createCustomRoadmap = output<void>();

  onSelectTemplate(tpl: StarterTemplate): void {
    this.selectTemplate.emit(tpl);
  }

  onCreateCustom(): void {
    this.createCustomRoadmap.emit();
  }
}
