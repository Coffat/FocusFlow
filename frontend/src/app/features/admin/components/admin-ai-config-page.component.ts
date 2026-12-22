import { ChangeDetectionStrategy, Component, DestroyRef, computed, inject, signal } from '@angular/core';
import { DatePipe } from '@angular/common';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { HttpErrorResponse } from '@angular/common/http';
import { FormsModule } from '@angular/forms';
import { forkJoin } from 'rxjs';
import { ConfirmationService } from 'primeng/api';
import { DialogModule } from 'primeng/dialog';
import { PageHeaderComponent } from '../../../shared/ui/page-header/page-header.component';
import {
  AdminAIConfigService,
  AIConfigRequest,
  AIConfigResponse,
  AIConnectionResult,
  SupportedAIProvider,
} from '../services/admin-ai-config.service';

@Component({
  selector: 'ff-admin-ai-config-page',
  standalone: true,
  imports: [DatePipe, FormsModule, DialogModule, PageHeaderComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  styleUrl: './admin-page.scss',
  template: `
    <section class="admin-page" aria-labelledby="admin-ai-config-heading">
      <!-- Integrated Canvas Header -->
      <div class="admin-head">
        <ff-page-header
          title="Cấu hình AI"
          subtitle="Cấu hình mới áp dụng cho lượt chạy tiếp theo trong tối đa 15 giây. Lượt đang chạy giữ nguyên cấu hình."
          headingId="admin-ai-config-heading"
        >
          <span ffPageHeaderActions class="admin-badge-pill">
            Nguồn: {{ source() === 'DATABASE' ? 'Cơ sở dữ liệu' : 'Biến môi trường' }}
          </span>
        </ff-page-header>
      </div>

      <div class="admin-body">
        @if (error()) {
          <div
            role="alert"
            class="px-4 py-3.5 rounded-2xl border border-[var(--error)]/40 bg-[var(--error-soft)] flex flex-wrap items-center justify-between gap-3 text-sm text-[var(--on-surface)]"
          >
            <span>{{ error() }}</span>
            <button
              type="button"
              class="text-xs font-semibold underline text-[var(--primary)] cursor-pointer"
              (click)="load()"
            >
              {{ conflict() ? 'Tải lại cấu hình' : 'Thử tải lại' }}
            </button>
          </div>
        }

        @if (loading()) {
          <div
            role="status"
            aria-live="polite"
            class="admin-card text-sm text-[var(--on-surface-variant)]"
          >
            Đang tải cấu hình…
          </div>
        } @else if (saved(); as config) {
          @if (success()) {
            <div
              role="status"
              class="px-4 py-3 rounded-2xl border border-[var(--primary)]/25 bg-[var(--primary-soft)] text-sm font-medium text-[var(--primary)]"
            >
              {{ successMessage() }}
            </div>
          }

          <div class="admin-workbench">
            <!-- Left Sticky Workbench Rail -->
            <aside class="admin-workbench__rail">
              @if (!editing()) {
                <section class="admin-card space-y-5" aria-labelledby="active-config-heading">
                  <div class="flex items-center justify-between gap-2 pb-3 border-b border-[var(--outline-variant)]">
                    <h2 id="active-config-heading" class="text-sm font-semibold text-[var(--on-surface)] m-0">
                      Cấu hình đang áp dụng
                    </h2>
                    <span class="admin-badge-pill ff-tabular">v{{ config.version }}</span>
                  </div>

                  <dl class="divide-y divide-[var(--outline-variant)] text-sm m-0">
                    <div class="py-2.5 first:pt-0 flex items-baseline justify-between gap-3">
                      <dt class="text-xs text-[var(--on-surface-variant)] shrink-0">Nhà cung cấp</dt>
                      <dd class="font-medium text-[var(--on-surface)] text-right m-0">{{ activeProviderLabel() }}</dd>
                    </div>

                    <div class="py-2.5 flex items-baseline justify-between gap-3">
                      <dt class="text-xs text-[var(--on-surface-variant)] shrink-0">Model chính</dt>
                      <dd class="font-mono text-xs font-medium text-[var(--on-surface)] text-right break-all m-0">
                        {{ config.model }}
                      </dd>
                    </div>

                    @if (config.base_url) {
                      <div class="py-2.5 flex items-baseline justify-between gap-3">
                        <dt class="text-xs text-[var(--on-surface-variant)] shrink-0">Base URL</dt>
                        <dd class="font-mono text-xs text-[var(--on-surface)] text-right break-all m-0">
                          {{ config.base_url }}
                        </dd>
                      </div>
                    }

                    <div class="py-2.5 flex items-baseline justify-between gap-3">
                      <dt class="text-xs text-[var(--on-surface-variant)] shrink-0">API key</dt>
                      <dd class="font-mono text-xs text-[var(--on-surface)] text-right m-0">
                        {{ config.api_key_last4 ? '••••' + config.api_key_last4 : 'Không có' }}
                      </dd>
                    </div>

                    @if (providerChoice() === 'cobhub' && (config.model_low || config.model_medium || config.model_high)) {
                      @if (config.model_low) {
                        <div class="py-2.5 flex items-baseline justify-between gap-3">
                          <dt class="text-xs text-[var(--on-surface-variant)] shrink-0">Suy luận thấp</dt>
                          <dd class="font-mono text-xs text-[var(--on-surface)] text-right break-all m-0">
                            {{ config.model_low }}
                          </dd>
                        </div>
                      }
                      @if (config.model_medium) {
                        <div class="py-2.5 flex items-baseline justify-between gap-3">
                          <dt class="text-xs text-[var(--on-surface-variant)] shrink-0">Suy luận TB</dt>
                          <dd class="font-mono text-xs text-[var(--on-surface)] text-right break-all m-0">
                            {{ config.model_medium }}
                          </dd>
                        </div>
                      }
                      @if (config.model_high) {
                        <div class="py-2.5 flex items-baseline justify-between gap-3">
                          <dt class="text-xs text-[var(--on-surface-variant)] shrink-0">Suy luận cao</dt>
                          <dd class="font-mono text-xs text-[var(--on-surface)] text-right break-all m-0">
                            {{ config.model_high }}
                          </dd>
                        </div>
                      }
                    }

                    @if (config.input_price_per_million !== null && config.input_price_per_million !== undefined) {
                      <div class="py-2.5 flex items-baseline justify-between gap-3">
                        <dt class="text-xs text-[var(--on-surface-variant)] shrink-0">Giá tùy chọn</dt>
                        <dd class="text-xs ff-tabular text-[var(--on-surface)] text-right m-0">
                          {{ config.input_price_per_million }} / {{ config.cached_input_price_per_million }} / {{ config.output_price_per_million }}
                        </dd>
                      </div>
                    }

                    <div class="py-2.5 last:pb-0 flex items-center justify-between gap-3">
                      <dt class="text-xs text-[var(--on-surface-variant)] shrink-0">Trạng thái</dt>
                      <dd class="m-0">
                        <span class="admin-badge-pill !border-[var(--primary)]/25 !bg-[var(--primary-soft)] !text-[var(--primary)]">
                          Đang áp dụng
                        </span>
                      </dd>
                    </div>
                  </dl>

                  <div class="pt-3 border-t border-[var(--outline-variant)]">
                    <button
                      type="button"
                      class="admin-action admin-action--full"
                      (click)="editing.set(true); success.set(false)"
                    >
                      Chỉnh sửa
                    </button>
                  </div>
                </section>
              } @else {
                <form
                  (ngSubmit)="requestSave()"
                  class="admin-card--muted space-y-5"
                  [attr.aria-busy]="saving() || testing()"
                >
                  <div class="flex items-center justify-between gap-2 pb-3 border-b border-[var(--outline-variant)]">
                    <h2 class="text-sm font-semibold text-[var(--on-surface)] m-0">
                      Cấu hình đang áp dụng
                    </h2>
                    <span class="admin-badge-pill">Chỉnh sửa</span>
                  </div>

                  <fieldset [disabled]="saving() || testing()" class="space-y-4 border-0 p-0 m-0">
                    <div>
                      <label for="ai-provider" class="block text-xs font-medium text-[var(--on-surface-variant)] mb-1.5">
                        Nhà cung cấp
                      </label>
                      <select
                        id="ai-provider"
                        name="provider"
                        data-testid="ai-provider-select"
                        [ngModel]="providerChoice()"
                        (ngModelChange)="chooseProvider($event)"
                        class="w-full px-3 py-2 text-sm"
                      >
                        @for (p of providerOptions(); track p.id) {
                          <option [value]="p.id">{{ p.label }}</option>
                        }
                      </select>
                    </div>

                    <div>
                      <label for="ai-model" class="block text-xs font-medium text-[var(--on-surface-variant)] mb-1.5">
                        Model *
                      </label>
                      <input
                        id="ai-model"
                        name="model"
                        required
                        maxlength="200"
                        list="ai-suggested-models"
                        [ngModel]="form().model"
                        (ngModelChange)="update('model', $event)"
                        class="w-full px-3 py-2 font-mono text-xs"
                      />
                      <datalist id="ai-suggested-models">
                        @for (m of suggestedModels(); track m) {
                          <option [value]="m"></option>
                        }
                      </datalist>
                      @if (suggestedModels().length > 0) {
                        <div class="flex flex-wrap gap-1.5 mt-2" data-testid="ai-suggested-model-chips">
                          @for (m of suggestedModels(); track m) {
                            <button
                              type="button"
                              class="px-2.5 py-1 rounded-full text-[11px] font-mono border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] text-[var(--on-surface-variant)] hover:border-[var(--primary)] hover:text-[var(--primary)] transition-colors cursor-pointer"
                              (click)="update('model', m)"
                            >
                              {{ m }}
                            </button>
                          }
                        </div>
                      }
                    </div>

                    <div>
                      <label for="ai-url" class="block text-xs font-medium text-[var(--on-surface-variant)] mb-1.5">
                        Base URL {{ providerChoice() === 'cobhub' ? '*' : '(tùy chọn)' }}
                      </label>
                      <input
                        id="ai-url"
                        name="base_url"
                        type="url"
                        [required]="providerChoice() === 'cobhub'"
                        [ngModel]="form().base_url"
                        (ngModelChange)="update('base_url', $event)"
                        class="w-full px-3 py-2 font-mono text-xs"
                      />
                    </div>

                    <div>
                      <label for="ai-key" class="block text-xs font-medium text-[var(--on-surface-variant)] mb-1">
                        API key {{ last4() ? '(đang lưu: ••••' + last4() + ')' : '' }}
                      </label>
                      <p class="text-[11px] text-[var(--on-surface-variant)] leading-relaxed mb-2 mt-0">
                        Khi đổi nhà cung cấp hoặc host Base URL, cần nhập lại khóa để tránh gửi khóa cũ sang dịch vụ khác.
                      </p>
                      <input
                        id="ai-key"
                        name="api_key"
                        type="password"
                        autocomplete="new-password"
                        [ngModel]="form().api_key"
                        (ngModelChange)="update('api_key', $event)"
                        placeholder="Để trống để giữ khóa hiện tại"
                        class="w-full px-3 py-2 text-xs"
                      />
                      <label class="flex items-start gap-2 mt-2.5 text-xs text-[var(--on-surface-variant)] cursor-pointer">
                        <input
                          type="checkbox"
                          name="clear_api_key"
                          class="mt-0.5"
                          [ngModel]="form().clear_api_key"
                          (ngModelChange)="update('clear_api_key', $event)"
                        />
                        <span>Xóa khóa (chỉ dùng với gateway không yêu cầu key)</span>
                      </label>
                    </div>

                    @if (providerChoice() === 'cobhub') {
                      <div class="pt-3 border-t border-[var(--outline-variant)] space-y-3">
                        <h3 class="text-xs font-semibold text-[var(--on-surface)] m-0">
                          Phân tầng suy luận (CobHub)
                        </h3>
                        @for (tier of tiers; track tier.key) {
                          <div>
                            <label [for]="'ai-' + tier.key" class="block text-xs font-medium text-[var(--on-surface-variant)] mb-1">
                              {{ tier.label }}
                            </label>
                            <input
                              [id]="'ai-' + tier.key"
                              [name]="tier.key"
                              [ngModel]="form()[tier.key]"
                              (ngModelChange)="update(tier.key, $event)"
                              class="w-full px-3 py-2 font-mono text-xs"
                            />
                          </div>
                        }
                      </div>
                    }

                    <div class="pt-3 border-t border-[var(--outline-variant)] space-y-2.5">
                      <div>
                        <h3 class="text-xs font-semibold text-[var(--on-surface)] m-0">
                          Giá tùy chọn cho model chính
                        </h3>
                        <p class="text-[11px] text-[var(--on-surface-variant)] leading-relaxed mt-1 mb-0">
                          USD mỗi triệu token. Nhập đủ ba mức giá để thay bảng giá mặc định, hoặc để trống tất cả.
                        </p>
                      </div>
                      <div class="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
                        @for (price of priceFields; track price.key) {
                          <div>
                            <label [for]="price.key" class="block text-[11px] font-medium text-[var(--on-surface-variant)] mb-1">
                              {{ price.label }}
                            </label>
                            <input
                              [id]="price.key"
                              [name]="price.key"
                              type="text"
                              inputmode="decimal"
                              [ngModel]="form()[price.key]"
                              (ngModelChange)="update(price.key, $event === '' ? null : $event)"
                              class="w-full px-2.5 py-2 text-xs ff-tabular"
                            />
                          </div>
                        }
                      </div>
                      @if (!pricesValid()) {
                        <p role="alert" class="text-xs text-[var(--error)] m-0">
                          Nhập đủ ba giá hợp lệ, từ 0 đến 1000000, tối đa 8 chữ số thập phân; hoặc xóa cả ba.
                        </p>
                      }
                    </div>
                  </fieldset>

                  @if (testResult(); as result) {
                    <div
                      [attr.role]="result.ok ? 'status' : 'alert'"
                      aria-live="polite"
                      class="px-3.5 py-2.5 rounded-xl text-xs border"
                      [class]="
                        result.ok
                          ? 'border-[var(--primary)]/25 bg-[var(--primary-soft)] text-[var(--primary)]'
                          : 'border-[var(--error)]/30 bg-[var(--error-soft)] text-[var(--error)]'
                      "
                    >
                      {{ result.message }} · <span class="ff-tabular">{{ result.latency_ms }} ms</span> ·
                      <span class="font-mono">{{ result.model }}</span>
                    </div>
                  }

                  <div class="pt-4 border-t border-[var(--outline-variant)] space-y-2.5">
                    <button
                      type="submit"
                      [disabled]="!valid() || saving() || testing() || conflict()"
                      class="admin-action admin-action--full"
                    >
                      {{ saving() ? 'Đang lưu…' : 'Lưu cấu hình' }}
                    </button>
                    <div class="grid grid-cols-2 gap-2.5">
                      <button
                        type="button"
                        (click)="testConnection()"
                        [disabled]="!valid() || testing() || saving()"
                        class="admin-action admin-action--secondary admin-action--full !px-3 text-xs"
                      >
                        {{ testing() ? 'Đang kiểm tra…' : 'Kiểm tra kết nối' }}
                      </button>
                      <button
                        type="button"
                        [disabled]="saving() || testing()"
                        (click)="cancelEdit(config)"
                        class="admin-action admin-action--secondary admin-action--full !px-3 text-xs"
                      >
                        Hủy
                      </button>
                    </div>
                  </div>
                </form>
              }
            </aside>

            <!-- Right Reference & Audit Column -->
            <div class="admin-workbench__main">
              <!-- Pricing Table Card -->
              <section aria-labelledby="pricing-heading" class="admin-table-card">
                <div class="px-5 py-4 border-b border-[var(--outline-variant)] bg-[var(--surface-container-low)] space-y-1">
                  <h2 id="pricing-heading" class="text-sm font-semibold text-[var(--on-surface)] m-0">
                    Bảng giá model
                  </h2>
                  <p class="text-xs text-[var(--on-surface-variant)] m-0 leading-relaxed">
                    Danh sách này cập nhật sau khi lưu. Kiểm tra kết nối có thể phát sinh phí LLM nhưng không trừ hạn mức người học. UNPRICED nghĩa là chưa xác định chi phí, không phải miễn phí.
                  </p>
                </div>

                @if (pricing().length === 0) {
                  <p class="px-5 py-6 text-sm text-[var(--on-surface-variant)] m-0">
                    Chưa có dữ liệu bảng giá cho cấu hình hiện tại.
                  </p>
                } @else {
                  <div class="overflow-x-auto">
                    <table class="w-full text-sm text-left border-collapse">
                      <caption class="sr-only">Giá USD mỗi triệu token</caption>
                      <thead>
                        <tr>
                          <th class="px-5 py-3">Model</th>
                          <th class="px-4 py-3">Trạng thái</th>
                          <th class="px-4 py-3">Input / Cache / Output</th>
                          <th class="px-5 py-3">Nguồn</th>
                        </tr>
                      </thead>
                      <tbody>
                        @for (price of pricing(); track price.model) {
                          <tr class="hover:bg-[var(--surface-container-low)]/60 transition-colors">
                            <td class="px-5 py-3 font-mono text-xs break-all">{{ price.model }}</td>
                            <td class="px-4 py-3">
                              <span class="admin-badge-pill text-[11px]">{{ price.cost_status }}</span>
                            </td>
                            <td class="px-4 py-3 text-xs ff-tabular whitespace-nowrap">
                              {{ price.input_price_per_million ?? '—' }} / {{ price.cached_input_price_per_million ?? '—' }} / {{ price.output_price_per_million ?? '—' }}
                            </td>
                            <td class="px-5 py-3 text-xs text-[var(--on-surface-variant)]">
                              @if (price.source_url) {
                                <a
                                  [href]="price.source_url"
                                  target="_blank"
                                  rel="noopener noreferrer"
                                  class="underline text-[var(--primary)]"
                                >
                                  Bảng giá provider
                                </a>
                              } @else {
                                {{ price.pricing_version ?? 'Chưa có giá' }}
                              }
                              · Gateway {{ price.gateway_cost_status }}
                            </td>
                          </tr>
                        }
                      </tbody>
                    </table>
                  </div>
                }
              </section>

              <!-- Configuration History Table Card -->
              <section aria-labelledby="history-heading" class="admin-table-card">
                <div class="px-5 py-4 border-b border-[var(--outline-variant)] bg-[var(--surface-container-low)] flex flex-wrap items-center justify-between gap-2">
                  <h2 id="history-heading" class="text-sm font-semibold text-[var(--on-surface)] m-0">
                    Lịch sử cấu hình
                  </h2>
                  <span class="admin-badge-pill ff-tabular">{{ history().length }} phiên bản</span>
                </div>

                @if (history().length === 0) {
                  <p class="px-5 py-6 text-sm text-[var(--on-surface-variant)] m-0">
                    Chưa có cấu hình được lưu. Hệ thống dùng biến môi trường.
                  </p>
                } @else {
                  <div class="overflow-x-auto">
                    <table class="w-full text-sm text-left border-collapse">
                      <caption class="sr-only">Các phiên bản cấu hình AI</caption>
                      <thead>
                        <tr>
                          <th class="px-5 py-3">Phiên bản</th>
                          <th class="px-4 py-3">Nhà cung cấp</th>
                          <th class="px-4 py-3">Model</th>
                          <th class="px-4 py-3">Khóa</th>
                          <th class="px-4 py-3">Cập nhật lúc</th>
                          <th class="px-4 py-3">Người cập nhật</th>
                          <th class="px-5 py-3 text-right">Thao tác</th>
                        </tr>
                      </thead>
                      <tbody>
                        @for (entry of history(); track entry.version) {
                          <tr
                            class="hover:bg-[var(--surface-container-low)]/60 transition-colors"
                            [attr.data-testid]="'ai-config-history-row-' + entry.version"
                          >
                            <td class="px-5 py-3 text-xs font-semibold ff-tabular">v{{ entry.version }}</td>
                            <td class="px-4 py-3 text-xs">{{ entry.provider }}</td>
                            <td class="px-4 py-3 font-mono text-xs break-all">{{ entry.model }}</td>
                            <td class="px-4 py-3 font-mono text-xs whitespace-nowrap">
                              {{ entry.api_key_last4 ? '••••' + entry.api_key_last4 : 'Không có' }}
                            </td>
                            <td
                              class="px-4 py-3 ff-tabular text-xs whitespace-nowrap"
                              [attr.data-testid]="'history-updated-at-' + entry.version"
                            >
                              {{ entry.updated_at ? (entry.updated_at | date: 'HH:mm dd/MM/yyyy') : '—' }}
                            </td>
                            <td
                              class="px-4 py-3 font-mono text-xs break-all"
                              [attr.data-testid]="'history-updated-by-' + entry.version"
                            >
                              {{ entry.updated_by_user_id || '—' }}
                            </td>
                            <td class="px-5 py-3 text-right whitespace-nowrap">
                              @if (entry.version === config.version) {
                                <span class="admin-badge-pill !border-[var(--primary)]/25 !bg-[var(--primary-soft)] !text-[var(--primary)]">
                                  Đang áp dụng
                                </span>
                              } @else {
                                <button
                                  type="button"
                                  class="px-3 py-1 rounded-full border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] text-xs font-medium text-[var(--on-surface)] hover:border-[var(--primary)] hover:text-[var(--primary)] transition-colors cursor-pointer disabled:opacity-50"
                                  [attr.data-testid]="'ai-config-rollback-btn-' + entry.version"
                                  [disabled]="rollingBack() || conflict()"
                                  (click)="openRollbackDialog(entry)"
                                >
                                  Khôi phục
                                </button>
                              }
                            </td>
                          </tr>
                        }
                      </tbody>
                    </table>
                  </div>
                }
              </section>
            </div>
          </div>

          <!-- Rollback Confirmation Dialog -->
          <p-dialog
            header="Khôi phục phiên bản cấu hình AI"
            [modal]="true"
            [visible]="rollbackTarget() !== null"
            (visibleChange)="!$event && closeRollbackDialog()"
            [closable]="!rollingBack()"
            [closeOnEscape]="!rollingBack()"
            [style]="{ width: '30rem', maxWidth: '94vw' }"
            data-testid="ai-config-rollback-dialog"
          >
            @if (rollbackTarget(); as target) {
              <div class="space-y-4 text-sm">
                <p class="m-0 leading-relaxed text-[var(--on-surface)]">
                  Khôi phục cấu hình về <strong>phiên bản {{ target.version }}</strong>
                  ({{ target.provider }} · <code class="font-mono text-xs">{{ target.model }}</code>)?
                  Hệ thống sẽ tạo một phiên bản mới từ cấu hình này.
                </p>
                <div>
                  <label for="ai-rollback-reason" class="block text-xs font-medium text-[var(--on-surface-variant)] mb-1.5">
                    Lý do khôi phục (tùy chọn)
                  </label>
                  <input
                    id="ai-rollback-reason"
                    type="text"
                    class="w-full px-3 py-2 text-sm"
                    placeholder="Ví dụ: Model mới gặp lỗi timeout cao"
                    [ngModel]="rollbackReason()"
                    (ngModelChange)="rollbackReason.set($event)"
                    data-testid="ai-config-rollback-reason"
                  />
                </div>
                @if (rollbackError(); as rerr) {
                  <p role="alert" class="text-xs text-[var(--error)] m-0" data-testid="ai-config-rollback-error">
                    {{ rerr }}
                  </p>
                }
              </div>
            }
            <ng-template #footer>
              <div class="flex justify-end gap-2.5 pt-2">
                <button
                  type="button"
                  class="admin-action admin-action--secondary !min-h-[36px] text-xs"
                  [disabled]="rollingBack()"
                  (click)="closeRollbackDialog()"
                >
                  Hủy
                </button>
                <button
                  type="button"
                  class="admin-action !min-h-[36px] text-xs"
                  [disabled]="rollingBack()"
                  (click)="confirmRollback()"
                  data-testid="ai-config-rollback-confirm"
                >
                  {{ rollingBack() ? 'Đang khôi phục…' : 'Xác nhận khôi phục' }}
                </button>
              </div>
            </ng-template>
          </p-dialog>
        }
      </div>
    </section>
  `,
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
