import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { provideRouter } from '@angular/router';
import { ConfirmationService, Confirmation } from 'primeng/api';
import { AdminAIConfigPageComponent } from './admin-ai-config-page.component';
import { AIConfigResponse } from '../services/admin-ai-config.service';

const url = '/api/v1/admin/ai-provider-config';
const config: AIConfigResponse = {
  provider: 'gemini', model: 'gemini-4-hydrogen-medium', base_url: 'https://gateway.example.invalid',
  model_low: 'gemini-4-hydrogen-low', model_medium: 'gemini-4-hydrogen-medium', model_high: 'gemini-4-hydrogen-high',
  thinking_control: 'model_suffix', version: 1, api_key_last4: 'ABCD', source: 'DATABASE', updated_at: null,
};

describe('AdminAIConfigPageComponent', () => {
  let fixture: ComponentFixture<AdminAIConfigPageComponent>;
  let component: AdminAIConfigPageComponent;
  let http: HttpTestingController;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [AdminAIConfigPageComponent], providers: [provideHttpClient(), provideHttpClientTesting(), provideRouter([])],
    }).compileComponents();
    http = TestBed.inject(HttpTestingController);
    fixture = TestBed.createComponent(AdminAIConfigPageComponent);
    component = fixture.componentInstance;
    http.expectOne(url).flush(config);
    http.expectOne(`${url}/history`).flush([config]);
    fixture.detectChanges();
  });

  afterEach(() => http.verify());

  it('shows only last four characters, keeps password empty and requires model', () => {
    const element = fixture.nativeElement as HTMLElement;
    expect(element.textContent).toContain('••••ABCD');
    expect(element.querySelector<HTMLInputElement>('#ai-key')?.type).toBe('password');
    expect(component.form().api_key).toBe('');
    component.update('model', '');
    expect(component.valid()).toBe(false);
  });

  it('hides gateway-only models when selecting a direct provider', () => {
    expect((fixture.nativeElement as HTMLElement).querySelector('#ai-model_low')).not.toBeNull();
    component.chooseProvider('openai'); fixture.detectChanges();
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
    expect(request.request.body.version).toBe(1);
    request.flush({ ...config, version: 2 });
    expect(component.success()).toBe(true);
    expect(component.form().api_key).toBe('');
    expect(spy).toHaveBeenCalledOnce();
  });

  it('allows tested save and handles optimistic concurrency conflict', () => {
    component.testConnection();
    const probe = http.expectOne(`${url}/test`);
    expect(probe.request.withCredentials).toBe(true);
    probe.flush({ ok: true, latency_ms: 20, model: config.model, message: 'Kết nối thành công' });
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
    request.flush({ ok: true, latency_ms: 20, model: config.model, message: 'Kết nối thành công' });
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

  it('shows UNPRICED after saving an unknown model without inventing zero prices', () => {
    component.update('model', 'unknown-model');
    const confirmation = fixture.debugElement.injector.get(ConfirmationService);
    vi.spyOn(confirmation, 'confirm').mockImplementation((options: Confirmation) => {
      options.accept?.(); return confirmation;
    });
    component.requestSave();
    const request = http.expectOne({ url, method: 'PUT' });
    expect(request.request.body.input_price_per_million).toBeNull();
    request.flush({ ...config, model: 'unknown-model', version: 2,
      pricing: [{ model: 'unknown-model', cost_status: 'UNPRICED', gateway_cost_status: 'UNVERIFIED' }] });
    fixture.detectChanges();
    expect(component.success()).toBe(true);
    expect(component.pricing()[0].cost_status).toBe('UNPRICED');
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('không phải miễn phí');
  });

});
