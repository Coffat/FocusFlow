import { ChangeDetectionStrategy, Component, DestroyRef, computed, inject, signal } from '@angular/core';
import { DatePipe } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { HttpErrorResponse } from '@angular/common/http';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { DialogModule } from 'primeng/dialog';
import { PageHeaderComponent } from '@shared/ui/page-header/page-header.component';
import { AdminPlansService, BillingCatalog, ManagedBillingPlan } from '../../data/admin-plans.service';

type NumericPlanField = 'amount_vnd' | 'duration_days' | 'ai_monthly_limit' | 'max_active_roadmaps';

@Component({
  selector: 'app-admin-plans-page', standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [DatePipe, FormsModule, DialogModule, PageHeaderComponent],
  styleUrl: '../../styles/admin-page.scss',
  templateUrl: './admin-plans-page.component.html',
})
export class AdminPlansPageComponent {
  private readonly service = inject(AdminPlansService);
  private readonly destroyRef = inject(DestroyRef);
  readonly catalog = signal<BillingCatalog | null>(null);
  readonly history = signal<BillingCatalog[]>([]);
  readonly draft = signal<ManagedBillingPlan[]>([]);
  readonly loading = signal(true);
  readonly saving = signal(false);
  readonly editing = signal(false);
  readonly confirmOpen = signal(false);
  readonly error = signal<string | null>(null);
  readonly success = signal(false);
  readonly historyError = signal(false);
  readonly numericFields: { key: NumericPlanField; label: string; min: number; max: number }[] = [
    { key: 'amount_vnd', label: 'Giá bán (VND)', min: 1000, max: 1_000_000_000 },
    { key: 'duration_days', label: 'Thời hạn (ngày)', min: 1, max: 3650 },
    { key: 'ai_monthly_limit', label: 'Hạn mức AI / tháng', min: 1, max: 1_000_000 },
    { key: 'max_active_roadmaps', label: 'Lộ trình hoạt động tối đa', min: 1, max: 10_000 },
  ];
  readonly displayedPlans = computed(() => this.editing() ? this.draft() : this.catalog()?.plans ?? []);
  readonly validDraft = computed(() => this.draft().length === 2 && this.draft().every(p =>
    Boolean(p.name.trim()) && p.name.length <= 100 && this.numericFields.every(f => Number.isInteger(p[f.key]) && p[f.key] >= f.min && p[f.key] <= f.max)
    && (p.features?.length ?? 0) <= 20 && (p.features ?? []).every(f => f.trim().length > 0 && f.length <= 200)));
  readonly changes = computed(() => this.draft().flatMap((p, i) => {
    const previous = this.catalog()?.plans[i];
    if (!previous) return [];
    const changes: string[] = [];
    if (p.name !== previous.name) changes.push(`${previous.name}: tên → ${p.name}`);
    for (const field of this.numericFields) {
      if (p[field.key] !== previous[field.key]) changes.push(`${p.name} · ${field.label}: ${previous[field.key]} → ${p[field.key]}`);
    }
    if (p.enabled !== previous.enabled) changes.push(`${p.name}: ${p.enabled ? 'Mở bán' : 'Ngừng bán'}`);
    if (JSON.stringify(p.features) !== JSON.stringify(previous.features)) changes.push(`${p.name} · Quyền lợi: ${(previous.features ?? []).join('; ') || '(trống)'} → ${(p.features ?? []).join('; ') || '(trống)'}`);
    return changes;
  }));
  readonly hasChanges = computed(() => this.changes().length > 0);
  constructor() { this.load(); }
  load(): void {
    this.loading.set(true); this.error.set(null);
    this.service.getCatalog().pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
      next: c => { this.catalog.set(c); this.loading.set(false); },
      error: () => { this.loading.set(false); this.error.set('Không tải được cấu hình gói. Vui lòng thử lại.'); },
    });
    this.loadHistory();
  }
  loadHistory(): void {
    this.historyError.set(false);
    this.service.getHistory().pipe(takeUntilDestroyed(this.destroyRef)).subscribe({ next: h => this.history.set(h), error: () => this.historyError.set(true) });
  }
  startEdit(): void { this.draft.set(structuredClone(this.catalog()?.plans ?? [])); this.editing.set(true); this.error.set(null); this.success.set(false); }
  cancel(): void { this.editing.set(false); this.error.set(null); }
  setNumber(i: number, key: NumericPlanField, value: number): void { this.draft.update(plans => plans.map((p, index) => index === i ? { ...p, [key]: value } : p)); }
  setText(i: number, name: string): void { this.draft.update(plans => plans.map((p, index) => index === i ? { ...p, name } : p)); }
  setEnabled(i: number, enabled: boolean): void { this.draft.update(plans => plans.map((p, index) => index === i ? { ...p, enabled } : p)); }
  setFeatures(i: number, text: string): void { this.draft.update(plans => plans.map((p, index) => index === i ? { ...p, features: text.split('\n').map(f => f.trim()).filter(Boolean) } : p)); }
  save(): void {
    const catalog = this.catalog();
    if (!catalog || !this.validDraft() || !this.hasChanges() || this.saving()) return;
    this.saving.set(true); this.error.set(null);
    this.service.update({ expected_version: catalog.version ?? 0, plans: this.draft() }).pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
      next: c => { this.catalog.set(c); this.saving.set(false); this.confirmOpen.set(false); this.editing.set(false); this.success.set(true); this.loadHistory(); },
      error: (error: unknown) => {
        this.saving.set(false); this.confirmOpen.set(false);
        this.error.set(error instanceof HttpErrorResponse && error.status === 409 ? 'Gói đã được cập nhật ở phiên khác. Hủy chỉnh sửa và tải lại trước khi lưu.' : 'Không lưu được cấu hình. Kiểm tra dữ liệu và thử lại.');
      },
    });
  }
}
