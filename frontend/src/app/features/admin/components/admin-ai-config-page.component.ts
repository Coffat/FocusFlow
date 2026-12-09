import { ChangeDetectionStrategy, Component, DestroyRef, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { HttpErrorResponse } from '@angular/common/http';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { forkJoin } from 'rxjs';
import { ConfirmationService } from 'primeng/api';
import { ConfirmDialog } from 'primeng/confirmdialog';
import { AdminAIConfigService, AIConfigRequest, AIConfigResponse, AIConnectionResult } from '../services/admin-ai-config.service';

@Component({
  selector: 'ff-admin-ai-config-page',
  standalone: true,
  imports: [FormsModule, RouterLink, ConfirmDialog],
  providers: [ConfirmationService],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <main class="max-w-4xl mx-auto p-4 sm:p-6 space-y-6 text-[var(--on-surface)]">
      <a routerLink="/admin" class="underline">← Quản trị</a>
      <div class="flex flex-wrap items-center justify-between gap-3">
        <h1 class="text-2xl font-semibold">Cấu hình AI</h1>
        <span class="text-sm">Nguồn: {{ source() === 'DATABASE' ? 'Cơ sở dữ liệu' : 'Biến môi trường' }}</span>
      </div>
      <p class="text-sm text-[var(--on-surface-variant)]">Cấu hình mới áp dụng cho lượt chạy tiếp theo trong tối đa 15 giây. Lượt đang chạy giữ nguyên cấu hình.</p>
      <p class="text-sm text-[var(--on-surface-variant)]">Kiểm tra kết nối có thể phát sinh phí LLM nhưng không trừ hạn mức người học. Model chưa có giá vẫn được lưu với trạng thái UNPRICED. Giá niêm yết và giá admin nhập là ước tính, chưa đối soát hóa đơn gateway.</p>
      @if (error()) {
        <div role="alert" class="p-3 border border-[var(--error)] rounded-lg">
          {{ error() }}
          @if (conflict()) { <button type="button" class="underline ml-2" (click)="load()">Tải lại cấu hình</button> }
          @else { <button type="button" class="underline ml-2" (click)="load()">Thử tải lại</button> }
        </div>
      }
      @if (loading()) { <p role="status" aria-live="polite">Đang tải cấu hình…</p> }
      @else {
        <form (ngSubmit)="requestSave()" class="space-y-4" [attr.aria-busy]="saving() || testing()">
          <fieldset [disabled]="saving() || testing()" class="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label for="ai-provider" class="block mb-1">Nhà cung cấp</label>
              <select id="ai-provider" name="provider" [ngModel]="providerChoice()" (ngModelChange)="chooseProvider($event)" class="w-full p-2 rounded border bg-[var(--surface-container-lowest)]">
                <option value="cobhub">CobHub</option><option value="gemini">Gemini trực tiếp</option>
                <option value="openai">OpenAI</option><option value="anthropic">Anthropic</option>
              </select>
            </div>
            <div>
              <label for="ai-model" class="block mb-1">Model *</label>
              <input id="ai-model" name="model" required maxlength="200" [ngModel]="form().model" (ngModelChange)="update('model', $event)" class="w-full p-2 rounded border bg-[var(--surface-container-lowest)]" />
            </div>
            <div class="sm:col-span-2">
              <label for="ai-url" class="block mb-1">Base URL {{ providerChoice() === 'cobhub' ? '*' : '(tùy chọn)' }}</label>
              <input id="ai-url" name="base_url" type="url" [required]="providerChoice() === 'cobhub'" [ngModel]="form().base_url" (ngModelChange)="update('base_url', $event)" class="w-full p-2 rounded border bg-[var(--surface-container-lowest)]" />
            </div>
            <div class="sm:col-span-2">
              <label for="ai-key" class="block mb-1">API key {{ last4() ? '(đang lưu: ••••' + last4() + ')' : '' }}</label>
              <p class="text-sm mb-2">Khi đổi nhà cung cấp hoặc host Base URL, cần nhập lại khóa để tránh gửi khóa cũ sang dịch vụ khác.</p>
              <input id="ai-key" name="api_key" type="password" autocomplete="new-password" [ngModel]="form().api_key" (ngModelChange)="update('api_key', $event)" placeholder="Để trống để giữ khóa hiện tại" class="w-full p-2 rounded border bg-[var(--surface-container-lowest)]" />
              <label class="flex items-center gap-2 mt-2 text-sm"><input type="checkbox" name="clear_api_key" [ngModel]="form().clear_api_key" (ngModelChange)="update('clear_api_key', $event)" /> Xóa khóa (chỉ dùng với gateway không yêu cầu key)</label>
            </div>
            @if (providerChoice() === 'cobhub') {
              @for (tier of tiers; track tier.key) {
                <div><label [for]="'ai-' + tier.key" class="block mb-1">{{ tier.label }}</label>
                  <input [id]="'ai-' + tier.key" [name]="tier.key" [ngModel]="form()[tier.key]" (ngModelChange)="update(tier.key, $event)" class="w-full p-2 rounded border bg-[var(--surface-container-lowest)]" />
                </div>
              }
            }
            <div class="sm:col-span-2 space-y-2">
              <h2 class="font-semibold">Giá tùy chọn cho model chính</h2>
              <p class="text-sm">USD mỗi triệu token. Nhập đủ ba mức giá để thay bảng giá mặc định, hoặc để trống tất cả. Chỉ áp dụng cho cùng model chính và các hậu tố suy luận; model khác ở từng mức được định giá riêng.</p>
              <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
                @for (price of priceFields; track price.key) {
                  <div><label [for]="price.key" class="block mb-1">{{ price.label }}</label>
                    <input [id]="price.key" [name]="price.key" type="text" inputmode="decimal" [ngModel]="form()[price.key]" (ngModelChange)="update(price.key, $event === '' ? null : $event)" class="w-full p-2 rounded border bg-[var(--surface-container-lowest)]" />
                  </div>
                }
              </div>
              @if (!pricesValid()) { <p role="alert">Nhập đủ ba giá hợp lệ, từ 0 đến 1000000, tối đa 8 chữ số thập phân; hoặc xóa cả ba.</p> }
            </div>
          </fieldset>
          @if (testResult(); as result) {
            <p role="status" aria-live="polite">{{ result.message }} · {{ result.latency_ms }} ms · {{ result.model }}</p>
          }
          @if (success()) { <p role="status" aria-live="polite">Đã lưu cấu hình. API key được mã hóa trên máy chủ.</p> }
          <div class="flex flex-wrap gap-3">
            <button type="button" (click)="testConnection()" [disabled]="!valid() || testing() || saving()" class="px-4 py-2 rounded border">{{ testing() ? 'Đang kiểm tra…' : 'Kiểm tra kết nối' }}</button>
            <button type="submit" [disabled]="!valid() || saving() || testing() || conflict()" class="px-4 py-2 rounded bg-[var(--primary)] text-[var(--on-primary)]">{{ saving() ? 'Đang lưu…' : 'Lưu cấu hình' }}</button>
          </div>
        </form>
        <section aria-labelledby="pricing-heading" class="space-y-3">
          <h2 id="pricing-heading" class="text-lg font-semibold">Giá của cấu hình đã lưu</h2>
          <p class="text-sm">Danh sách này cập nhật sau khi lưu. UNPRICED nghĩa là chưa xác định chi phí, không phải miễn phí. Thay model hoặc nhà cung cấp sẽ xóa giá tùy chọn trong bản đang sửa.</p>
          <div class="overflow-x-auto"><table class="w-full text-sm text-left"><caption class="sr-only">Giá USD mỗi triệu token</caption>
            <thead><tr><th class="p-2">Model</th><th class="p-2">Trạng thái</th><th class="p-2">Input / cache / output</th><th class="p-2">Nguồn</th></tr></thead>
            <tbody>@for (price of pricing(); track price.model) {
              <tr class="border-t"><td class="p-2 break-all">{{ price.model }}</td><td class="p-2">{{ price.cost_status }}</td>
                <td class="p-2">{{ price.input_price_per_million ?? '—' }} / {{ price.cached_input_price_per_million ?? '—' }} / {{ price.output_price_per_million ?? '—' }}</td>
                <td class="p-2">@if (price.source_url) { <a [href]="price.source_url" target="_blank" rel="noopener noreferrer" class="underline">Bảng giá provider</a> } @else { {{ price.pricing_version ?? 'Chưa có giá' }} } · Gateway UNVERIFIED</td></tr>
            }</tbody>
          </table></div>
        </section>
        <section aria-labelledby="history-heading" class="space-y-3">
          <h2 id="history-heading" class="text-lg font-semibold">Lịch sử cấu hình</h2>
          @if (history().length === 0) { <p>Chưa có cấu hình được lưu. Hệ thống dùng biến môi trường.</p> }
          @else {
            <div class="overflow-x-auto"><table class="w-full text-sm text-left"><caption class="sr-only">Các phiên bản cấu hình AI</caption>
              <thead><tr><th class="p-2">Phiên bản</th><th class="p-2">Nhà cung cấp</th><th class="p-2">Model</th><th class="p-2">Khóa</th></tr></thead>
              <tbody>@for (entry of history(); track entry.version) {
                <tr class="border-t"><td class="p-2">{{ entry.version }}</td><td class="p-2">{{ entry.provider }}</td><td class="p-2 break-all">{{ entry.model }}</td><td class="p-2">{{ entry.api_key_last4 ? '••••' + entry.api_key_last4 : 'Không có' }}</td></tr>
              }</tbody>
            </table></div>
          }
        </section>
      }
    </main>
    <p-confirmDialog />
  `,
})
export class AdminAIConfigPageComponent {
  private readonly api = inject(AdminAIConfigService);
  private readonly destroyRef = inject(DestroyRef);
  private readonly confirm = inject(ConfirmationService);
  private revision = 0;
  readonly form = signal<AIConfigRequest>({ provider: 'gemini', model: '', thinking_control: 'model_suffix', version: 0, api_key: '', clear_api_key: false });
  readonly providerChoice = computed(() => this.form().provider === 'gemini' && this.form().thinking_control === 'model_suffix' ? 'cobhub' : this.form().provider);
  readonly source = signal('ENV');
  readonly pricing = signal<NonNullable<AIConfigResponse['pricing']>>([]);
  readonly last4 = signal<string | null>(null);
  readonly history = signal<AIConfigResponse[]>([]);
  readonly testResult = signal<AIConnectionResult | null>(null);
  readonly loading = signal(true);
  readonly saving = signal(false);
  readonly testing = signal(false);
  readonly error = signal('');
  readonly conflict = signal(false);
  readonly success = signal(false);
  readonly priceFields = [
    { key: 'input_price_per_million', label: 'Input' },
    { key: 'cached_input_price_per_million', label: 'Cached input' },
    { key: 'output_price_per_million', label: 'Output (gồm thinking)' },
  ] as const;
  readonly pricesValid = computed(() => {
    const values = this.priceFields.map(price => this.form()[price.key]);
    return values.every(value => value == null) || values.every(value => value != null && /^\d+(\.\d{1,8})?$/.test(String(value)) && Number(value) <= 1000000);
  });
  readonly valid = computed(() => this.pricesValid() && !!this.form().model.trim() && (this.providerChoice() !== 'cobhub' || !!this.form().base_url?.trim()) && !(this.form().clear_api_key && this.form().api_key));
  readonly tiers = [
    { key: 'model_low', label: 'Model suy luận thấp' },
    { key: 'model_medium', label: 'Model suy luận trung bình' },
    { key: 'model_high', label: 'Model suy luận cao' },
  ] as const;

  constructor() { this.load(); }

  update<K extends keyof AIConfigRequest>(key: K, value: AIConfigRequest[K]): void {
    this.form.update(current => ({ ...current, [key]: value,
      ...(key === 'model' || key === 'provider' ? { input_price_per_million: null, cached_input_price_per_million: null, output_price_per_million: null } : {}),
    }));
    this.revision++;
    this.testResult.set(null);
    this.success.set(false);
  }

  chooseProvider(choice: string): void {
    const provider = choice === 'openai' || choice === 'anthropic' ? choice : 'gemini';
    this.update('provider', provider);
    this.update('thinking_control', choice === 'cobhub' ? 'model_suffix' : 'param');
    if (choice !== 'cobhub') {
      this.update('base_url', null);
      for (const tier of this.tiers) this.update(tier.key, null);
    }
  }

  load(): void {
    this.loading.set(true); this.error.set(''); this.conflict.set(false);
    forkJoin({ config: this.api.get(), history: this.api.history() }).pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
      next: ({ config, history }) => { this.accept(config); this.history.set(history); this.loading.set(false); },
      error: () => { this.error.set('Không tải được cấu hình. Kiểm tra kết nối và quyền quản trị.'); this.loading.set(false); },
    });
  }

  private accept(config: AIConfigResponse): void {
    const provider = config.provider === 'openai' || config.provider === 'anthropic' ? config.provider : 'gemini';
    this.form.set({ provider, model: config.model, base_url: config.base_url,
      model_low: config.model_low, model_medium: config.model_medium, model_high: config.model_high,
      thinking_control: config.thinking_control === 'param' ? 'param' : 'model_suffix',
      version: config.version, api_key: '', clear_api_key: false,
      input_price_per_million: config.input_price_per_million,
      cached_input_price_per_million: config.cached_input_price_per_million,
      output_price_per_million: config.output_price_per_million });
    this.pricing.set(config.pricing ?? []);
    this.last4.set(config.api_key_last4); this.source.set(config.source);
    this.revision++; this.testResult.set(null);
  }

  private payload(): AIConfigRequest {
    const value = this.form();
    return { ...value, model_low: value.model_low?.trim() || null, model_medium: value.model_medium?.trim() || null, model_high: value.model_high?.trim() || null };
  }

  testConnection(): void {
    if (!this.valid() || this.testing() || this.saving()) return;
    const revision = this.revision;
    this.testing.set(true); this.error.set('');
    this.api.test(this.payload()).pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
      next: result => { if (revision === this.revision) this.testResult.set(result); this.testing.set(false); },
      error: () => { this.error.set('Kiểm tra chưa hoàn tất. Hãy kiểm tra mạng hoặc thử lại sau.'); this.testing.set(false); },
    });
  }

  requestSave(): void {
    if (!this.valid() || this.saving() || this.testing() || this.conflict()) return;
    if (this.testResult()?.ok) { this.save(); return; }
    this.confirm.confirm({ header: 'Lưu dù chưa kiểm tra?', message: 'Cấu hình chưa vượt qua kiểm tra kết nối. Bạn vẫn muốn lưu?', acceptLabel: 'Lưu cấu hình', rejectLabel: 'Kiểm tra lại', accept: () => this.save() });
  }

  private save(): void {
    if (!this.valid() || this.saving() || this.testing() || this.conflict()) return;
    this.saving.set(true); this.error.set('');
    this.api.save(this.payload()).pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
      next: config => { this.accept(config); this.history.update(items => [config, ...items.filter(item => item.version !== config.version)]); this.success.set(true); this.saving.set(false); },
      error: (error: unknown) => { this.conflict.set(error instanceof HttpErrorResponse && error.status === 409); this.error.set(this.conflict() ? 'Người khác vừa sửa cấu hình. Hãy tải lại và đối chiếu trước khi lưu.' : 'Không lưu được cấu hình. Kiểm tra dữ liệu, mạng và quyền quản trị.'); this.saving.set(false); },
    });
  }
}
