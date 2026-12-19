import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { provideRouter } from '@angular/router';
import { ConfirmationService, Confirmation } from 'primeng/api';
import { AdminAIConfigPageComponent } from './admin-ai-config-page.component';
import { AIConfigResponse } from '../services/admin-ai-config.service';

const url = '/api/v1/admin/ai-provider-config';
const supportedProviders = [
  { id: 'cobhub', label: 'CobHub Gateway', default_base_url: 'https://gateway.example.invalid', suggested_models: ['gemini-4-hydrogen-medium'] },
  { id: 'gemini', label: 'Gemini trực tiếp', default_base_url: null, suggested_models: ['gemini-2.5-flash', 'gemini-2.5-pro'] },
  { id: 'openai', label: 'OpenAI', default_base_url: null, suggested_models: ['gpt-4o'] },
  { id: 'anthropic', label: 'Anthropic', default_base_url: null, suggested_models: ['claude-3-7-sonnet'] },
];

const configV2: AIConfigResponse = {
  provider: 'gemini',
  model: 'gemini-4-hydrogen-medium',
  base_url: 'https://gateway.example.invalid',
  model_low: 'gemini-4-hydrogen-low',
  model_medium: 'gemini-4-hydrogen-medium',
  model_high: 'gemini-4-hydrogen-high',
  thinking_control: 'model_suffix',
  version: 2,
  api_key_last4: 'ABCD',
  source: 'DATABASE',
  updated_at: '2026-12-10T10:00:00Z',
  updated_by_user_id: 'admin-2',
  supported_providers: supportedProviders,
};

const configV1: AIConfigResponse = {
  ...configV2,
  model: 'gemini-2.5-flash',
  version: 1,
  updated_at: '2026-12-09T09:00:00Z',
  updated_by_user_id: 'admin-1',
};

describe('AdminAIConfigPageComponent', () => {
  let fixture: ComponentFixture<AdminAIConfigPageComponent>;
  let component: AdminAIConfigPageComponent;
  let http: HttpTestingController;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [AdminAIConfigPageComponent],
      providers: [ConfirmationService, provideHttpClient(), provideHttpClientTesting(), provideRouter([])],
    }).compileComponents();
    http = TestBed.inject(HttpTestingController);
    fixture = TestBed.createComponent(AdminAIConfigPageComponent);
    component = fixture.componentInstance;
    http.expectOne(url).flush(configV2);
    http.expectOne(`${url}/history`).flush([configV2, configV1]);
    fixture.detectChanges();
  });

  afterEach(() => http.verify());

  it('shows only last four characters, renders dynamic supported_providers and suggested model chips', () => {
    const element = fixture.nativeElement as HTMLElement;
    expect(element.querySelector('#ai-key')).toBeNull();
    element.querySelector<HTMLButtonElement>('.admin-action')!.click();
    fixture.detectChanges();
    expect(element.textContent).toContain('••••ABCD');
    expect(element.querySelector<HTMLInputElement>('#ai-key')?.type).toBe('password');
    expect(component.form().api_key).toBe('');
    const options = Array.from(element.querySelectorAll('#ai-provider option')).map((o) => o.textContent?.trim());
    expect(options).toEqual(['CobHub Gateway', 'Gemini trực tiếp', 'OpenAI', 'Anthropic']);
    expect(element.querySelector('[data-testid="ai-suggested-model-chips"]')?.textContent).toContain(
      'gemini-4-hydrogen-medium',
    );
    component.update('model', '');
    expect(component.valid()).toBe(false);
  });

  it('hides gateway-only models when selecting a direct provider', () => {
    component.editing.set(true);
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).querySelector('#ai-model_low')).not.toBeNull();
    component.chooseProvider('openai');
    fixture.detectChanges();
    expect(component.form().provider).toBe('openai');
    expect(component.form().thinking_control).toBe('param');
    expect((fixture.nativeElement as HTMLElement).querySelector('#ai-model_low')).toBeNull();
  });

  it('uses ConfirmDialog before saving an untested configuration', () => {
    const confirmation = fixture.debugElement.injector.get(ConfirmationService);
    const spy = vi.spyOn(confirmation, 'confirm').mockImplementation((options: Confirmation) => {
      expect(options.header).toContain('chưa kiểm tra');
      options.accept?.();
      return confirmation;
    });
    component.requestSave();
    const request = http.expectOne(url);
    expect(request.request.method).toBe('PUT');
    expect(request.request.withCredentials).toBe(true);
    expect(request.request.body.version).toBe(2);
    request.flush({ ...configV2, version: 3 });
    expect(component.success()).toBe(true);
    expect(component.form().api_key).toBe('');
    expect(spy).toHaveBeenCalledOnce();
  });

  it('allows tested save and handles optimistic concurrency conflict', () => {
    component.testConnection();
    const probe = http.expectOne(`${url}/test`);
    expect(probe.request.withCredentials).toBe(true);
    probe.flush({ ok: true, latency_ms: 20, model: configV2.model, message: 'Kết nối thành công' });
    component.requestSave();
    http.expectOne(url).flush({}, { status: 409, statusText: 'Conflict' });
    expect(component.conflict()).toBe(true);
    expect(component.error()).toContain('Người khác vừa sửa');
    expect(component.saving()).toBe(false);
  });

  it('does not validate edited fields with an earlier in-flight test result', () => {
    component.testConnection();
    const request = http.expectOne(`${url}/test`);
    component.update('model', 'changed-model');
    request.flush({ ok: true, latency_ms: 20, model: configV2.model, message: 'Kết nối thành công' });
    expect(component.testResult()).toBeNull();
    expect(component.testing()).toBe(false);
  });

  it('allows unknown models without prices and validates complete optional quotes', () => {
    component.update('model', 'unknown-model');
    expect(component.valid()).toBe(true);
    component.update('input_price_per_million', '1');
    expect(component.valid()).toBe(false);
    component.update('cached_input_price_per_million', '0');
    component.update('output_price_per_million', '5');
    expect(component.valid()).toBe(true);
    component.update('output_price_per_million', 'NaN');
    expect(component.valid()).toBe(false);
    component.update('model', 'another-model');
    expect(component.form().input_price_per_million).toBeNull();
    expect(component.valid()).toBe(true);
  });

  it('shows UNPRICED and gateway_cost_status after saving an unknown model', () => {
    component.update('model', 'unknown-model');
    const confirmation = fixture.debugElement.injector.get(ConfirmationService);
    vi.spyOn(confirmation, 'confirm').mockImplementation((options: Confirmation) => {
      options.accept?.();
      return confirmation;
    });
    component.requestSave();
    const request = http.expectOne({ url, method: 'PUT' });
    expect(request.request.body.input_price_per_million).toBeNull();
    request.flush({
      ...configV2,
      model: 'unknown-model',
      version: 3,
      pricing: [{ model: 'unknown-model', cost_status: 'UNPRICED', gateway_cost_status: 'UNVERIFIED' }],
    });
    fixture.detectChanges();
    expect(component.success()).toBe(true);
    expect(component.pricing()[0].cost_status).toBe('UNPRICED');
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Gateway UNVERIFIED');
  });

  it('displays updated_at, updated_by_user_id and supports rollback with 409 conflict handling', () => {
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('[data-testid="history-updated-by-1"]')?.textContent?.trim()).toBe('admin-1');
    expect(el.querySelector('[data-testid="ai-config-rollback-btn-2"]')).toBeNull();
    expect(el.querySelector('[data-testid="ai-config-rollback-btn-1"]')).toBeTruthy();

    component.openRollbackDialog(configV1);
    component.rollbackReason.set('Hoàn tác vì timeout');
    component.confirmRollback();

    const req = http.expectOne(`${url}/rollback`);
    expect(req.request.method).toBe('POST');
    expect(req.request.body).toEqual({
      target_version: 1,
      expected_version: 2,
      reason: 'Hoàn tác vì timeout',
    });
    req.flush({ ...configV1, version: 3 });
    fixture.detectChanges();

    expect(component.saved()?.version).toBe(3);
    expect(component.success()).toBe(true);

    // 409 conflict on rollback
    component.openRollbackDialog(configV2);
    component.confirmRollback();
    http.expectOne(`${url}/rollback`).flush({}, { status: 409, statusText: 'Conflict' });
    expect(component.conflict()).toBe(true);
    expect(component.error()).toContain('Người khác vừa sửa');
  });
});
