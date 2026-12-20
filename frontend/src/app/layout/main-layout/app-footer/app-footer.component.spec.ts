import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { AppFooterComponent } from './app-footer.component';

describe('AppFooterComponent', () => {
  let component: AppFooterComponent;
  let fixture: ComponentFixture<AppFooterComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [AppFooterComponent],
      providers: [provideRouter([])],
    }).compileComponents();

    fixture = TestBed.createComponent(AppFooterComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('khởi tạo thành công AppFooterComponent', () => {
    expect(component).toBeTruthy();
  });

  it('hiển thị bản quyền FocusFlow tối giản không fixed', () => {
    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('FocusFlow © 2026');
    expect(el.textContent).not.toContain('2-Stage SSE');
    const footer = el.querySelector('footer');
    expect(footer?.className).not.toContain('fixed');
  });

  it('hiển thị các liên kết hỗ trợ có đích thực', () => {
    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('Cách hoạt động');
    expect(el.textContent).toContain('Câu hỏi thường gặp');
    expect(el.textContent).not.toContain('·');
  });
});
