import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideNoopAnimations } from '@angular/platform-browser/animations';
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { AppToastService } from '../../../core/services/app-toast.service';
import { ScheduleSyncDialogComponent } from './schedule-sync-dialog.component';

describe('ScheduleSyncDialogComponent', () => {
  let fixture: ComponentFixture<ScheduleSyncDialogComponent>;
  let component: ScheduleSyncDialogComponent;
  let originalClipboard: Clipboard | undefined;

  beforeEach(async () => {
    originalClipboard = navigator.clipboard;
    await TestBed.configureTestingModule({
      imports: [ScheduleSyncDialogComponent],
      providers: [provideNoopAnimations()],
    }).compileComponents();

    fixture = TestBed.createComponent(ScheduleSyncDialogComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  afterEach(() => {
    Object.defineProperty(navigator, 'clipboard', {
      value: originalClipboard,
      configurable: true,
    });
  });

  it('bắn toast warn khi sao chép WebCal URL vào clipboard thất bại', async () => {
    const appToast = TestBed.inject(AppToastService);
    const warnSpy = vi.spyOn(appToast, 'warn');

    Object.defineProperty(navigator, 'clipboard', {
      value: {
        writeText: vi.fn().mockRejectedValue(new Error('Clipboard permission denied')),
      },
      configurable: true,
    });

    await component.copyWebcalUrl('webcal://focusflow.app/feed.ics');

    expect(component.copied()).toBe(false);
    expect(warnSpy).toHaveBeenCalledWith(
      'Không thể tự động sao chép',
      'Vui lòng bôi đen liên kết và nhấn Ctrl+C / Cmd+C.'
    );
  });

  it('cập nhật copied=true và phát copySuccess khi sao chép clipboard thành công', async () => {
    const copySpy = vi.fn();
    component.copySuccess.subscribe(copySpy);

    Object.defineProperty(navigator, 'clipboard', {
      value: {
        writeText: vi.fn().mockResolvedValue(undefined),
      },
      configurable: true,
    });

    await component.copyWebcalUrl('webcal://focusflow.app/feed.ics');

    expect(component.copied()).toBe(true);
    expect(copySpy).toHaveBeenCalledTimes(1);
  });
});
