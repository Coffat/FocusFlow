import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideNoopAnimations } from '@angular/platform-browser/animations';
import { provideRouter } from '@angular/router';
import { vi } from 'vitest';
import { API_ENDPOINTS } from '@core/constants/api-endpoints';
import { AuthService } from '@core/services/auth.service';
import { WhatIfDialogComponent } from './what-if-dialog.component';

describe('WhatIfDialogComponent', () => {
  let fixture: ComponentFixture<WhatIfDialogComponent>;
  let http: HttpTestingController;

  const el = <T extends HTMLElement>(id: string) =>
    document.querySelector<T>(`[data-testid="${id}"]`);
  const type = async (id: string, value: string) => {
    const input = el<HTMLInputElement>(id)!;
    input.value = value;
    input.dispatchEvent(new Event('input'));
    await fixture.whenStable();
  };

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [WhatIfDialogComponent],
      providers: [
        provideNoopAnimations(),
        provideRouter([]),
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: AuthService, useValue: { userTimezone: () => 'Asia/Ho_Chi_Minh' } },
      ],
    }).compileComponents();
    fixture = TestBed.createComponent(WhatIfDialogComponent);
    http = TestBed.inject(HttpTestingController);
    fixture.componentRef.setInput('roadmapId', 'rm-1');
    fixture.componentRef.setInput('visible', true);
    await fixture.whenStable();
  });

  afterEach(() => {
    http.verify();
    fixture.destroy();
  });

  it('chỉ cho gửi khi có ít nhất một giả định hợp lệ', async () => {
    const submit = () => el<HTMLButtonElement>('what-if-submit')!;
    expect(submit().disabled).toBe(true);
    await type('what-if-minutes', '20');
    expect(submit().disabled).toBe(true);
    await type('what-if-minutes', '90');
    expect(submit().disabled).toBe(false);
    await type('what-if-date', '2020-01-01');
    expect(submit().disabled).toBe(true);
  });

  it('hỏi trước khi thay bản nháp đang có, rồi báo đã có kết quả', async () => {
    const simulated = vi.fn();
    fixture.componentInstance.simulated.subscribe(simulated);
    await type('what-if-minutes', '90');
    el<HTMLButtonElement>('what-if-submit')!.click();

    const first = http.expectOne(API_ENDPOINTS.ROADMAPS.WHAT_IF('rm-1'));
    expect(first.request.withCredentials).toBe(true);
    expect(first.request.body).toEqual({
      daily_minutes: 90,
      target_date: null,
      replace_existing_draft: false,
    });
    first.flush(
      { code: 'UNAPPLIED_DRAFT_EXISTS', message: 'Có bản nháp' },
      { status: 409, statusText: 'Conflict' }
    );
    await fixture.whenStable();
    expect(el('what-if-draft-warning')).not.toBeNull();
    expect(simulated).not.toHaveBeenCalled();

    el<HTMLButtonElement>('what-if-submit')!.click();
    const second = http.expectOne(API_ENDPOINTS.ROADMAPS.WHAT_IF('rm-1'));
    expect(second.request.body.replace_existing_draft).toBe(true);
    second.flush({ id: 'draft' });
    await fixture.whenStable();
    expect(simulated).toHaveBeenCalledOnce();
    expect(fixture.componentInstance.visible()).toBe(false);
  });
});
