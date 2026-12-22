import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { LandingFooterComponent } from './landing-footer.component';

describe('LandingFooterComponent', () => {
  let component: LandingFooterComponent;
  let fixture: ComponentFixture<LandingFooterComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [LandingFooterComponent],
      providers: [provideRouter([])],
    }).compileComponents();

    fixture = TestBed.createComponent(LandingFooterComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should render default brand logo, copyright, and 5 public links without decorative status pill', () => {
    expect(component).toBeTruthy();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('FocusFlow');
    expect(el.querySelector('img[src="assets/logo.svg"]')).toBeTruthy();
    expect(el.textContent).toContain(
      '© 2026 FocusFlow — Nền tảng lập lộ trình và điều phối tự học thông minh.'
    );
    expect(el.textContent).not.toContain('Lộ trình cá nhân hóa • Xếp lịch thông minh');

    const anchorHrefs = Array.from(el.querySelectorAll('a')).map((a) => a.getAttribute('href'));
    expect(anchorHrefs).toEqual([
      '/',
      '/how-it-works',
      '/features',
      '/pricing',
      '/faq',
    ]);
  });

  it('should accept custom links', () => {
    fixture.componentRef.setInput('links', [{ label: 'Liên hệ', href: '/contact' }]);
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('Liên hệ');
    const link = el.querySelector('a');
    expect(link?.getAttribute('href')).toBe('/contact');
  });
});
