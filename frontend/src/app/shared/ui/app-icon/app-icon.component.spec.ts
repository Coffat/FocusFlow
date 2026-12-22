import { ComponentFixture, TestBed } from '@angular/core/testing';
import { AppIconComponent } from './app-icon.component';

describe('AppIconComponent', () => {
  let fixture: ComponentFixture<AppIconComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({ imports: [AppIconComponent] }).compileComponents();
    fixture = TestBed.createComponent(AppIconComponent);
  });

  it('renders a local Lucide SVG with a consistent size and hides decoration from screen readers', () => {
    fixture.componentRef.setInput('name', 'arrow_forward');
    fixture.componentRef.setInput('size', 16);
    fixture.detectChanges();

    const host = fixture.nativeElement as HTMLElement;
    const svg = host.querySelector('svg');
    expect(host.getAttribute('aria-hidden')).toBe('true');
    expect(svg?.getAttribute('width')).toBe('16');
    expect(svg?.getAttribute('stroke-width')).toBe('1.75');
    expect(host.textContent).not.toContain('arrow_forward');
  });
});
