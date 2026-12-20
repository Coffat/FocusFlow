import { ChangeDetectionStrategy, Component } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter, Router } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { ConfirmationService, MessageService } from 'primeng/api';
import { MainLayoutComponent } from './main-layout.component';

@Component({ standalone: true, template: '<p>Dummy</p>', changeDetection: ChangeDetectionStrategy.OnPush })
class DummyPageComponent {}

describe('MainLayoutComponent', () => {
  let component: MainLayoutComponent;
  let fixture: ComponentFixture<MainLayoutComponent>;
  let router: Router;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [MainLayoutComponent],
      providers: [
        provideRouter([
          { path: 'dashboard', component: DummyPageComponent },
          { path: 'workspace', component: DummyPageComponent },
        ]),
        provideHttpClient(),
        provideHttpClientTesting(),
        ConfirmationService,
        MessageService,
      ],
    }).compileComponents();

    router = TestBed.inject(Router);
    fixture = TestBed.createComponent(MainLayoutComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('khởi tạo thành công MainLayoutComponent', () => {
    expect(component).toBeTruthy();
  });

  it('chứa đầy đủ app-navbar, router-outlet, app-footer ở trang thường', () => {
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('app-navbar')).toBeTruthy();
    expect(el.querySelector('router-outlet')).toBeTruthy();
    expect(el.querySelector('app-footer')).toBeTruthy();
    expect(el.querySelector('p-toast')).toBeNull();
    expect(el.querySelector('p-confirmdialog')).toBeNull();
  });

  it('ẩn app-navbar và app-footer khi vào chế độ tập trung /workspace', async () => {
    await router.navigateByUrl('/workspace');
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    const container = el.querySelector('.main-layout-container');
    const main = el.querySelector('main');
    expect(component.isFocusWorkspace()).toBe(true);
    expect(el.querySelector('app-navbar')).toBeNull();
    expect(el.querySelector('app-footer')).toBeNull();
    expect(el.querySelector('router-outlet')).toBeTruthy();
    expect(container?.classList.contains('min-h-dvh')).toBe(true);
    expect(container?.classList.contains('pt-3')).toBe(false);
    expect(main?.classList.contains('pb-8')).toBe(false);
  });
});

describe('MainLayoutComponent fullCanvas mode', () => {
  it('mở dashboard và cập nhật layout khi chuyển sang route con fullCanvas rồi quay lại', async () => {
    await TestBed.configureTestingModule({
      imports: [MainLayoutComponent],
      providers: [
        provideRouter([
          {
            path: '',
            component: MainLayoutComponent,
            children: [
              { path: 'dashboard', component: DummyPageComponent },
              { path: 'full-canvas', component: DummyPageComponent, data: { fullCanvas: true } },
            ],
          },
        ]),
        provideHttpClient(),
        provideHttpClientTesting(),
        ConfirmationService,
        MessageService,
      ],
    }).compileComponents();

    const harness = await RouterTestingHarness.create();
    await harness.navigateByUrl('/dashboard', MainLayoutComponent);
    expect(harness.routeNativeElement?.querySelector('app-navbar')).toBeTruthy();
    expect(harness.routeNativeElement?.querySelector('app-footer')).toBeTruthy();
    expect(
      harness.routeNativeElement?.querySelector('.main-layout-container')?.classList.contains('min-h-dvh'),
    ).toBe(true);

    await harness.navigateByUrl('/full-canvas', MainLayoutComponent);
    expect(harness.routeNativeElement?.querySelector('app-navbar')).toBeTruthy();
    expect(harness.routeNativeElement?.querySelector('app-footer')).toBeNull();
    expect(
      harness.routeNativeElement?.querySelector('.main-layout-container')?.classList.contains('h-dvh'),
    ).toBe(true);
    expect(
      harness.routeNativeElement?.querySelector('main')?.classList.contains('inset-0'),
    ).toBe(true);

    await harness.navigateByUrl('/dashboard', MainLayoutComponent);
    expect(harness.routeNativeElement?.querySelector('app-footer')).toBeTruthy();
    expect(
      harness.routeNativeElement?.querySelector('.main-layout-container')?.classList.contains('min-h-dvh'),
    ).toBe(true);
  });
});
