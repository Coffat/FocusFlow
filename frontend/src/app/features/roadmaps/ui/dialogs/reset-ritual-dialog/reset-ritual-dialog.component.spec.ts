import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideNoopAnimations } from '@angular/platform-browser/animations';
import { provideRouter } from '@angular/router';
import { vi } from 'vitest';
import { AuthService } from '@core/services/auth.service';
import { ResetRitualDialogComponent } from './reset-ritual-dialog.component';

describe('ResetRitualDialogComponent', () => {
  let fixture: ComponentFixture<ResetRitualDialogComponent>;
  const el = <T extends HTMLElement>(id: string) =>
    document.querySelector<T>(`[data-testid="${id}"]`)!;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [ResetRitualDialogComponent],
      providers: [
        provideNoopAnimations(),
        provideRouter([]),
        { provide: AuthService, useValue: { userTimezone: () => 'Asia/Ho_Chi_Minh' } },
      ],
    }).compileComponents();
    fixture = TestBed.createComponent(ResetRitualDialogComponent);
    fixture.componentRef.setInput('idleDays', 12);
    fixture.componentRef.setInput('visible', true);
    await fixture.whenStable();
  });

  afterEach(() => fixture.destroy());

  it('cần chọn lý do trước khi dùng lượt AI, rồi gửi đúng lựa chọn', async () => {
    const start = vi.fn();
    fixture.componentInstance.startReset.subscribe(start);
    expect(el('reset-ritual-dialog').textContent).toContain('12 ngày');
    expect(el<HTMLButtonElement>('reset-submit').disabled).toBe(true);

    el('reset-reason-PLAN_OVERLOAD').click();
    el('reset-strategy-RESCOPE').click();
    await fixture.whenStable();
    el('reset-submit').click();

    expect(start).toHaveBeenCalledExactlyOnceWith({
      strategy: 'RESCOPE',
      disruption_category: 'PLAN_OVERLOAD',
      target_date: null,
    });
    expect(fixture.componentInstance.visible()).toBe(false);
  });

  it('cho phép lưu trữ thay vì học lại', () => {
    const archive = vi.fn();
    fixture.componentInstance.archive.subscribe(archive);
    el('reset-archive').click();
    expect(archive).toHaveBeenCalledOnce();
  });
});
