import { ChangeDetectionStrategy, Component, DestroyRef, computed, inject, signal } from '@angular/core';
import { DatePipe } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { HttpErrorResponse } from '@angular/common/http';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { DialogModule } from 'primeng/dialog';
import { PageHeaderComponent } from '../../../shared/ui/page-header/page-header.component';
import { AdminPlansService, BillingCatalog, ManagedBillingPlan } from '../services/admin-plans.service';

type NumericPlanField = 'amount_vnd' | 'duration_days' | 'ai_monthly_limit' | 'max_active_roadmaps';

@Component({
  selector: 'app-admin-plans-page', standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [DatePipe, FormsModule, DialogModule, PageHeaderComponent],
  styleUrl: './admin-page.scss',
  template: `
    <section class="admin-page" aria-labelledby="admin-plans-title">
      <div class="admin-head">
        <ff-page-header
          title="Gói đăng ký"
          subtitle="Quản lý giá bán, thời hạn và quyền lợi các gói Premium."
          headingId="admin-plans-title"
        >
          @if (catalog()) {
            @if (editing()) {
              <div ffPageHeaderActions class="flex flex-wrap items-center gap-2">
                <button class="admin-action admin-action--secondary" [disabled]="saving()" (click)="cancel()">Hủy</button>
                <button class="admin-action" [disabled]="saving() || !validDraft() || !hasChanges()" (click)="confirmOpen.set(true)">Xem thay đổi</button>
              </div>
            } @else {
              <button ffPageHeaderActions class="admin-action" (click)="startEdit()">Chỉnh sửa gói</button>
            }
          }
        </ff-page-header>
      </div>
      <div class="admin-body">
        @if (error(); as message) {
          <div role="alert" class="attention">
            <span>{{ message }}</span>
            @if (!editing()) { <button class="admin-action admin-action--secondary" (click)="load()">Thử lại</button> }
          </div>
        }
        @if (success()) { <p role="status" class="text-sm text-[var(--primary)]">Đã lưu cấu hình gói. Giá và quyền lợi mới áp dụng cho giao dịch được tạo từ bây giờ.</p> }
        @if (loading()) {
          <p class="admin-card" role="status">Đang tải danh mục gói…</p>
        } @else if (catalog(); as c) {
          <div class="flex flex-wrap justify-between gap-2 text-xs text-[var(--on-surface-variant)]">
            <span>Phiên bản {{ c.version }}{{ c.version === 0 ? ' · Cấu hình mặc định' : '' }}</span>
            @if (c.updated_at) { <span>Cập nhật {{ c.updated_at | date:'HH:mm dd/MM/yyyy' }}</span> }
          </div>
          <p class="text-sm text-[var(--on-surface-variant)]">Thay đổi áp dụng cho giao dịch mới. Đơn đã tạo và gói đã mua giữ nguyên điều khoản. Quyền lợi bổ sung là nội dung mô tả; hạn mức AI và số lộ trình được hệ thống kiểm soát.</p>
          <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
            @for (plan of displayedPlans(); track plan.plan_code; let i = $index) {
              <article class="admin-card space-y-4" [attr.data-testid]="'admin-plan-' + plan.plan_code">
                <div class="flex flex-wrap items-center justify-between gap-2">
                  <h2 class="font-semibold">{{ plan.name }}</h2>
                  <span class="admin-badge-pill">{{ plan.enabled ? 'Đang mở bán' : 'Ngừng bán' }}</span>
                </div>
                @if (editing()) {
                  <label class="block text-sm" [for]="'plan-name-' + i">Tên gói</label>
                  <input class="w-full p-3" [id]="'plan-name-' + i" maxlength="100" [ngModel]="plan.name" (ngModelChange)="setText(i, $event)" />
                  <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    @for (field of numericFields; track field.key) {
                      <div class="min-w-0">
                        <label class="block text-xs mb-2" [for]="'plan-' + field.key + '-' + i">{{ field.label }}</label>
                        <input type="number" class="w-full min-w-0 p-3" [id]="'plan-' + field.key + '-' + i" [min]="field.min" [max]="field.max" step="1" [ngModel]="plan[field.key]" (ngModelChange)="setNumber(i, field.key, $event)" />
                      </div>
                    }
                  </div>
                  <label class="block text-sm" [for]="'plan-features-' + i">Quyền lợi bổ sung (mỗi dòng một mục)</label>
                  <textarea rows="3" class="w-full p-3" [id]="'plan-features-' + i" [ngModel]="(plan.features ?? []).join('\n')" (ngModelChange)="setFeatures(i, $event)"></textarea>
                  <label class="flex items-center gap-2 text-sm"><input type="checkbox" [ngModel]="plan.enabled" (ngModelChange)="setEnabled(i, $event)" />Mở bán gói này</label>
                } @else {
                  <p class="text-3xl font-semibold ff-tabular">{{ plan.amount_vnd.toLocaleString('vi-VN') }} ₫ <span class="text-sm font-normal text-[var(--on-surface-variant)]">/ {{ plan.duration_days }} ngày</span></p>
                  <dl class="space-y-2 text-sm">
                    <div class="flex justify-between gap-2"><dt>Hạn mức AI mỗi tháng</dt><dd>{{ plan.ai_monthly_limit.toLocaleString('vi-VN') }} lượt</dd></div>
                    <div class="flex justify-between gap-2"><dt>Lộ trình hoạt động tối đa</dt><dd>{{ plan.max_active_roadmaps.toLocaleString('vi-VN') }}</dd></div>
                  </dl>
                  @if (plan.features?.length) { <ul class="list-disc pl-5 text-sm space-y-1">@for (feature of plan.features; track $index) { <li class="break-words">{{ feature }}</li> }</ul> }
                }
              </article>
            }
          </div>
          @if (editing() && !validDraft()) { <p role="alert" class="text-sm text-[var(--error)]">Kiểm tra lại tên và các giá trị nguyên dương trong giới hạn. Tối đa 20 quyền lợi, mỗi mục không quá 200 ký tự.</p> }
          <section class="admin-card">
            <h2 class="font-semibold mb-3">Lịch sử cập nhật</h2>
            @if (historyError()) {
              <p role="alert" class="text-sm">Không tải được lịch sử. <button class="underline" (click)="loadHistory()">Thử lại</button></p>
            } @else if (!history().length) {
              <p class="text-sm text-[var(--on-surface-variant)]">Chưa có thay đổi cấu hình.</p>
            } @else {
              <ul class="divide-y divide-[var(--outline-variant)]">
                @for (entry of history(); track entry.version) {
                  <li class="py-3 text-sm flex flex-wrap justify-between gap-2"><span>Phiên bản {{ entry.version }}</span><span>{{ entry.updated_at | date:'HH:mm dd/MM/yyyy' }}</span></li>
                }
              </ul>
            }
          </section>
        }
      </div>
      <p-dialog header="Xác nhận thay đổi gói" [visible]="confirmOpen()" (visibleChange)="confirmOpen.set($event)" [modal]="true" [closable]="!saving()" [style]="{ width: '600px', maxWidth: '94vw' }">
        <p class="text-sm mb-4">Các giao dịch mới sẽ dùng cấu hình dưới đây. Giao dịch cũ giữ nguyên giá và quyền lợi đã mua.</p>
        <ul class="space-y-2 text-sm">@for (change of changes(); track $index) { <li class="break-words">{{ change }}</li> }</ul>
        <ng-template #footer>
          <button class="admin-action admin-action--secondary" [disabled]="saving()" (click)="confirmOpen.set(false)">Quay lại</button>
          <button class="admin-action" [disabled]="saving()" (click)="save()">{{ saving() ? 'Đang lưu…' : 'Xác nhận lưu' }}</button>
        </ng-template>
      </p-dialog>
    </section>
  `,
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
