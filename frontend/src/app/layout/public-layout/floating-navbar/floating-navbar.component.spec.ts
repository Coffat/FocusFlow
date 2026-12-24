import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { FloatingNavbarComponent } from './floating-navbar.component';

describe('FloatingNavbarComponent', () => {
  let component: FloatingNavbarComponent;
  let fixture: ComponentFixture<FloatingNavbarComponent>;

  beforeEach(async () => {
    Object.defineProperty(window, 'scrollY', { value: 0, writable: true, configurable: true });
    await TestBed.configureTestingModule({
      imports: [FloatingNavbarComponent],
      providers: [provideRouter([])],
    }).compileComponents();

    fixture = TestBed.createComponent(FloatingNavbarComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should initialize with default inputs, official logo, and mobile menu closed', () => {
    expect(component).toBeTruthy();
    expect(component.brandName()).toBe('FocusFlow');
    expect(component.isAuthenticated()).toBe(false);
    expect(component.mobileMenuOpen()).toBe(false);
    expect(component.navLinks().length).toBe(5);
    expect(component.navLinks()).toEqual([
      { label: 'Trang chủ', href: '/', exact: true },
      { label: 'Cách hoạt động', href: '/how-it-works' },
      { label: 'Tính năng', href: '/features' },
      { label: 'Bảng giá', href: '/pricing' },
      { label: 'Hỏi đáp (FAQ)', href: '/faq' },
    ]);

    const el = fixture.nativeElement as HTMLElement;
    const logoImg = el.querySelector('img[src="assets/logo.svg"]');
    expect(logoImg).toBeTruthy();
    expect(el.textContent).not.toContain('Kịch bản mẫu');
  });

  it('should render unauthenticated links and CTA', () => {
    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('Đăng nhập');
    expect(el.textContent).toContain('Bắt đầu ngay');
    expect(el.textContent).not.toContain('Vào Dashboard');

    for (const label of ['Đăng nhập', 'Bắt đầu ngay']) {
      const link = [...el.querySelectorAll('a')].find((anchor) => anchor.textContent?.trim() === label);
      expect(link?.getAttribute('target')).toBe('_self');
    }

    component.toggleMobileMenu();
    fixture.detectChanges();
    for (const label of ['Đăng nhập', 'Bắt đầu ngay']) {
      const links = [...el.querySelectorAll('a')].filter((anchor) => anchor.textContent?.trim() === label);
      expect(links).toHaveLength(2);
      expect(links.every((link) => link.getAttribute('target') === '_self')).toBe(true);
    }

    const startLink = [...el.querySelectorAll('a')].find((anchor) => anchor.textContent?.trim() === 'Bắt đầu ngay');
    expect(startLink?.classList.contains('bg-primary')).toBe(true);
  });

  it('should render authenticated CTA when isAuthenticated is true', () => {
    fixture.componentRef.setInput('isAuthenticated', true);
    fixture.detectChanges();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('Vào Dashboard');
  });

  it('should render Vào Admin Portal on desktop and mobile when dashboardUrl is /admin', () => {
    fixture.componentRef.setInput('isAuthenticated', true);
    fixture.componentRef.setInput('dashboardUrl', '/admin');
    component.toggleMobileMenu();
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    const matches = el.textContent?.match(/Vào Admin Portal/g) ?? [];
    expect(matches.length).toBe(2);
    expect(el.textContent).not.toContain('Vào Dashboard');
  });

  it('should toggle and close mobile menu', () => {
    expect(component.mobileMenuOpen()).toBe(false);

    component.toggleMobileMenu();
    expect(component.mobileMenuOpen()).toBe(true);

    component.closeMobileMenu();
    expect(component.mobileMenuOpen()).toBe(false);
  });

  it('should handle smooth scrolling and close mobile menu', () => {
    const scrollSpy = vi.fn();
    Element.prototype.scrollIntoView = scrollSpy;

    component.toggleMobileMenu();
    expect(component.mobileMenuOpen()).toBe(true);

    const fakeEvent = new Event('click');
    const preventSpy = vi.spyOn(fakeEvent, 'preventDefault');

    component.scrollTo('capabilities', fakeEvent);

    expect(preventSpy).toHaveBeenCalled();
    expect(component.mobileMenuOpen()).toBe(false);
  });

  it('should identify active router links correctly', () => {
    expect(component.isLinkActive('/', true)).toBe(true);
    expect(component.isLinkActive('#capabilities')).toBe(false);
    expect(component.isLinkActive('/#capabilities')).toBe(false);
    expect(component.isLinkActive('/how-it-works')).toBe(false);
    expect(component.isLinkActive('/features')).toBe(false);
    expect(component.isLinkActive('/pricing')).toBe(false);
    expect(component.isLinkActive('/faq')).toBe(false);
  });

  it('should initialize isScrolled synchronously from window.scrollY and update on scroll', () => {
    expect(component.isScrolled()).toBe(false);

    Object.defineProperty(window, 'scrollY', { value: 50, writable: true, configurable: true });
    const scrolledFixture = TestBed.createComponent(FloatingNavbarComponent);
    expect(scrolledFixture.componentInstance.isScrolled()).toBe(true);

    component.onWindowScroll();
    expect(component.isScrolled()).toBe(true);

    Object.defineProperty(window, 'scrollY', { value: 10, writable: true, configurable: true });
    component.onWindowScroll();
    expect(component.isScrolled()).toBe(false);
  });
});
