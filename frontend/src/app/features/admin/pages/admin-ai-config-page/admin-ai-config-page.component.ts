import { ChangeDetectionStrategy, Component, DestroyRef, computed, inject, signal } from '@angular/core';
import { DatePipe } from '@angular/common';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { HttpErrorResponse } from '@angular/common/http';
import { FormsModule } from '@angular/forms';
import { forkJoin } from 'rxjs';
import { ConfirmationService } from 'primeng/api';
import { DialogModule } from 'primeng/dialog';
import { PageHeaderComponent } from '@shared/ui/page-header/page-header.component';
import {
  AdminAIConfigService,
  AIConfigRequest,
  AIConfigResponse,
  AIConnectionResult,
  SupportedAIProvider,
} from '../../data/admin-ai-config.service';

@Component({
  selector: 'ff-admin-ai-config-page',
  standalone: true,
  imports: [DatePipe, FormsModule, DialogModule, PageHeaderComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  styleUrl: '../../styles/admin-page.scss',
  templateUrl: './admin-ai-config-page.component.html',
})
export class AdminAIConfigPageComponent {
  private readonly api = inject(AdminAIConfigService);
  private readonly destroyRef = inject(DestroyRef);
  private readonly confirm = inject(ConfirmationService);
  private revision = 0;

  readonly editing = signal(false);
  readonly saved = signal<AIConfigResponse | null>(null);
  readonly supportedProviders = signal<SupportedAIProvider[]>([]);

  readonly form = signal<AIConfigRequest>({
    provider: 'gemini',
    model: '',
    thinking_control: 'model_suffix',
    version: 0,
    api_key: '',
    clear_api_key: false,
  });

  readonly providerChoice = computed(() =>
    this.form().provider === 'gemini' && this.form().thinking_control === 'model_suffix'
      ? 'cobhub'
      : this.form().provider,
  );

  readonly providerOptions = computed<SupportedAIProvider[]>(() => {
    const list = this.supportedProviders();
    if (list.length > 0) {
      return list;
    }
    const current = this.providerChoice();
    return [{ id: current, label: current === 'cobhub' ? 'CobHub' : current, suggested_models: [] }];
  });

  readonly activeProviderLabel = computed<string>(() => {
    const choice = this.providerChoice();
    const match = this.providerOptions().find((p) => p.id === choice);
    return match?.label ?? (choice === 'cobhub' ? 'CobHub' : choice);
  });

  readonly suggestedModels = computed<string[]>(() => {
    const choice = this.providerChoice();
    const match = this.providerOptions().find((p) => p.id === choice);
    return match?.suggested_models ?? [];
  });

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
  readonly successMessage = signal('Đã lưu cấu hình.');

  readonly rollbackTarget = signal<AIConfigResponse | null>(null);
  readonly rollbackReason = signal('');
  readonly rollingBack = signal(false);
  readonly rollbackError = signal<string | null>(null);

  readonly priceFields = [
    { key: 'input_price_per_million', label: 'Input' },
    { key: 'cached_input_price_per_million', label: 'Cached input' },
    { key: 'output_price_per_million', label: 'Output (gồm thinking)' },
  ] as const;

  readonly pricesValid = computed(() => {
    const values = this.priceFields.map((price) => this.form()[price.key]);
    return (
      values.every((value) => value == null) ||
      values.every(
        (value) => value != null && /^\d+(\.\d{1,8})?$/.test(String(value)) && Number(value) <= 1000000,
      )
    );
  });

  readonly valid = computed(
    () =>
      this.pricesValid() &&
      !!this.form().model.trim() &&
      (this.providerChoice() !== 'cobhub' || !!this.form().base_url?.trim()) &&
      !(this.form().clear_api_key && this.form().api_key),
  );

  readonly tiers = [
    { key: 'model_low', label: 'Model suy luận thấp' },
    { key: 'model_medium', label: 'Model suy luận trung bình' },
    { key: 'model_high', label: 'Model suy luận cao' },
  ] as const;

  constructor() {
    this.load();
  }

  cancelEdit(config: AIConfigResponse): void {
    this.accept(config);
    this.error.set('');
  }

  update<K extends keyof AIConfigRequest>(key: K, value: AIConfigRequest[K]): void {
    this.form.update((current) => ({
      ...current,
      [key]: value,
      ...(key === 'model' || key === 'provider'
        ? { input_price_per_million: null, cached_input_price_per_million: null, output_price_per_million: null }
        : {}),
    }));
    this.revision++;
    this.testResult.set(null);
    this.success.set(false);
  }

  chooseProvider(choice: string): void {
    const match = this.providerOptions().find((p) => p.id === choice);
    const provider = choice === 'openai' || choice === 'anthropic' ? choice : 'gemini';
    this.update('provider', provider);
    this.update('thinking_control', choice === 'cobhub' ? 'model_suffix' : 'param');
    if (choice !== 'cobhub') {
      this.update('base_url', match?.default_base_url ?? null);
      for (const tier of this.tiers) this.update(tier.key, null);
    } else if (match?.default_base_url && !this.form().base_url) {
      this.update('base_url', match.default_base_url);
    }
  }

  load(): void {
    this.loading.set(true);
    this.error.set('');
    this.conflict.set(false);
    forkJoin({ config: this.api.get(), history: this.api.history() })
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: ({ config, history }) => {
          this.accept(config);
          this.history.set(history);
          this.loading.set(false);
        },
        error: () => {
          this.error.set('Không tải được cấu hình. Kiểm tra kết nối và quyền quản trị.');
          this.loading.set(false);
        },
      });
  }

  private accept(config: AIConfigResponse): void {
    this.saved.set(config);
    this.editing.set(false);
    if (config.supported_providers && config.supported_providers.length > 0) {
      this.supportedProviders.set(config.supported_providers);
    }
    const provider = config.provider === 'openai' || config.provider === 'anthropic' ? config.provider : 'gemini';
    this.form.set({
      provider,
      model: config.model,
      base_url: config.base_url,
      model_low: config.model_low,
      model_medium: config.model_medium,
      model_high: config.model_high,
      thinking_control: config.thinking_control === 'param' ? 'param' : 'model_suffix',
      version: config.version,
      api_key: '',
      clear_api_key: false,
      input_price_per_million: config.input_price_per_million,
      cached_input_price_per_million: config.cached_input_price_per_million,
      output_price_per_million: config.output_price_per_million,
    });
    this.pricing.set(config.pricing ?? []);
    this.last4.set(config.api_key_last4);
    this.source.set(config.source);
    this.revision++;
    this.testResult.set(null);
  }

  private payload(): AIConfigRequest {
    const value = this.form();
    return {
      ...value,
      model_low: value.model_low?.trim() || null,
      model_medium: value.model_medium?.trim() || null,
      model_high: value.model_high?.trim() || null,
    };
  }

  testConnection(): void {
    if (!this.valid() || this.testing() || this.saving()) return;
    const revision = this.revision;
    this.testing.set(true);
    this.error.set('');
    this.api
      .test(this.payload())
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (result) => {
          if (revision === this.revision) this.testResult.set(result);
          this.testing.set(false);
        },
        error: () => {
          this.error.set('Kiểm tra chưa hoàn tất. Hãy kiểm tra mạng hoặc thử lại sau.');
          this.testing.set(false);
        },
      });
  }

  requestSave(): void {
    if (!this.valid() || this.saving() || this.testing() || this.conflict()) return;
    if (this.testResult()?.ok) {
      this.save();
      return;
    }
    this.confirm.confirm({
      header: 'Lưu dù chưa kiểm tra?',
      message: 'Cấu hình chưa vượt qua kiểm tra kết nối. Bạn vẫn muốn lưu?',
      acceptLabel: 'Lưu cấu hình',
      rejectLabel: 'Kiểm tra lại',
      accept: () => this.save(),
    });
  }

  private save(): void {
    if (!this.valid() || this.saving() || this.testing() || this.conflict()) return;
    this.saving.set(true);
    this.error.set('');
    this.api
      .save(this.payload())
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (config) => {
          this.accept(config);
          this.history.update((items) => [config, ...items.filter((item) => item.version !== config.version)]);
          this.successMessage.set('Đã lưu cấu hình.');
          this.success.set(true);
          this.saving.set(false);
        },
        error: (error: unknown) => {
          this.conflict.set(error instanceof HttpErrorResponse && error.status === 409);
          this.error.set(
            this.conflict()
              ? 'Người khác vừa sửa cấu hình. Hãy tải lại và đối chiếu trước khi lưu.'
              : 'Không lưu được cấu hình. Kiểm tra dữ liệu, mạng và quyền quản trị.',
          );
          this.saving.set(false);
        },
      });
  }

  openRollbackDialog(entry: AIConfigResponse): void {
    this.rollbackTarget.set(entry);
    this.rollbackReason.set('');
    this.rollbackError.set(null);
  }

  closeRollbackDialog(): void {
    if (this.rollingBack()) return;
    this.rollbackTarget.set(null);
    this.rollbackReason.set('');
    this.rollbackError.set(null);
  }

  confirmRollback(): void {
    const target = this.rollbackTarget();
    const current = this.saved();
    if (!target || !current || this.rollingBack()) return;

    this.rollingBack.set(true);
    this.rollbackError.set(null);
    this.error.set('');
    this.api
      .rollback({
        target_version: target.version,
        expected_version: current.version,
        reason: this.rollbackReason().trim(),
      })
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (config) => {
          this.rollingBack.set(false);
          this.rollbackTarget.set(null);
          this.accept(config);
          this.history.update((items) => [config, ...items.filter((item) => item.version !== config.version)]);
          this.successMessage.set(`Đã khôi phục từ phiên bản ${target.version} (tạo phiên bản ${config.version}).`);
          this.success.set(true);
        },
        error: (err: unknown) => {
          this.rollingBack.set(false);
          if (err instanceof HttpErrorResponse && err.status === 409) {
            this.conflict.set(true);
            this.rollbackTarget.set(null);
            this.error.set('Người khác vừa sửa cấu hình. Hãy tải lại và đối chiếu trước khi khôi phục.');
            return;
          }
          this.rollbackError.set('Không thể khôi phục cấu hình. Vui lòng thử lại.');
        },
      });
  }
}
