import { ChangeDetectionStrategy, Component } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { ConfirmationService, MessageService } from 'primeng/api';
import { MainLayoutComponent } from './main-layout.component';

@Component({ template: '', changeDetection: ChangeDetectionStrategy.OnPush })
class TestPageComponent {}

describe('MainLayoutComponent', () => {
  let component: MainLayoutComponent;
  let fixture: ComponentFixture<MainLayoutComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [MainLayoutComponent],
      providers: [
        provideRouter([]),
        provideHttpClient(),
        provideHttpClientTesting(),
        ConfirmationService,
        MessageService,
      ],
    }).compileComponents();

    fixture = TestBed.createComponent(MainLayoutComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('khởi tạo thành công MainLayoutComponent', () => {
    expect(component).toBeTruthy();
  });

  it('chứa đầy đủ app-navbar, router-outlet, app-footer và không nhân đôi p-toast / p-confirmdialog', () => {
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('app-navbar')).toBeTruthy();
    expect(el.querySelector('router-outlet')).toBeTruthy();
    expect(el.querySelector('app-footer')).toBeTruthy();
    expect(el.querySelector('p-toast')).toBeNull();
    expect(el.querySelector('p-confirmdialog')).toBeNull();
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
              { path: 'dashboard', component: TestPageComponent },
              { path: 'full-canvas', component: TestPageComponent, data: { fullCanvas: true } },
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

    await harness.navigateByUrl('/full-canvas', MainLayoutComponent);
    expect(harness.routeNativeElement?.querySelector('app-footer')).toBeNull();
    expect(
      harness.routeNativeElement?.querySelector('.main-layout-container')?.classList.contains('h-dvh'),
    ).toBe(true);

    await harness.navigateByUrl('/dashboard', MainLayoutComponent);
    expect(harness.routeNativeElement?.querySelector('app-footer')).toBeTruthy();
  });
});
