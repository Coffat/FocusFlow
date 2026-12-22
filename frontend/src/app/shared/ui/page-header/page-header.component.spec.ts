import { ChangeDetectionStrategy, Component, signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { PageHeaderComponent } from './page-header.component';

@Component({
  standalone: true,
  imports: [PageHeaderComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <ff-page-header
      [title]="title()"
      [subtitle]="subtitle()"
      [headingId]="headingId()"
    >
      <nav ffPageHeaderTop data-testid="projected-top" aria-label="Breadcrumb">
        Lộ trình / Chi tiết
      </nav>
      <span ffPageHeaderMeta data-testid="projected-meta">
        Cập nhật 2 phút trước
      </span>
      <button ffPageHeaderActions type="button" data-testid="projected-action">
        Tạo mới
      </button>
    </ff-page-header>
  `,
})
class PageHeaderProjectionHostComponent {
  readonly title = signal('Lịch học tuần này');
  readonly subtitle = signal<string | null>('Theo dõi và điều chỉnh các khối học của bạn.');
  readonly headingId = signal<string | null>('schedule-page-heading');
}

describe('PageHeaderComponent', () => {
  let fixture: ComponentFixture<PageHeaderComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [PageHeaderComponent, PageHeaderProjectionHostComponent],
    }).compileComponents();

    fixture = TestBed.createComponent(PageHeaderComponent);
    fixture.componentRef.setInput('title', 'Tổng quan học tập');
    fixture.detectChanges();
  });

  it('should render required title and omit subtitle and heading id when unset', () => {
    const el = fixture.nativeElement as HTMLElement;
    const heading = el.querySelector<HTMLHeadingElement>('h1');

    expect(heading?.textContent?.trim()).toBe('Tổng quan học tập');
    expect(heading?.getAttribute('id')).toBeNull();
    expect(el.querySelector('p')).toBeNull();
  });

  it('should render subtitle and headingId when provided', () => {
    fixture.componentRef.setInput('subtitle', 'Các nhiệm vụ cần ưu tiên hôm nay.');
    fixture.componentRef.setInput('headingId', 'dashboard-heading');
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    const heading = el.querySelector<HTMLHeadingElement>('h1');
    const subtitle = el.querySelector<HTMLParagraphElement>('p');

    expect(heading?.getAttribute('id')).toBe('dashboard-heading');
    expect(subtitle?.textContent?.trim()).toBe('Các nhiệm vụ cần ưu tiên hôm nay.');
  });

  it('should project ffPageHeaderTop, ffPageHeaderMeta, and ffPageHeaderActions slots', () => {
    const hostFixture = TestBed.createComponent(PageHeaderProjectionHostComponent);
    hostFixture.detectChanges();

    const el = hostFixture.nativeElement as HTMLElement;
    const heading = el.querySelector<HTMLHeadingElement>('h1');
    const topSlot = el.querySelector<HTMLElement>('.ff-page-header-top [data-testid="projected-top"]');
    const metaSlot = el.querySelector<HTMLElement>('.ff-page-header-meta [data-testid="projected-meta"]');
    const actionsSlot = el.querySelector<HTMLButtonElement>('.ff-page-header-actions [data-testid="projected-action"]');

    expect(heading?.getAttribute('id')).toBe('schedule-page-heading');
    expect(heading?.textContent?.trim()).toBe('Lịch học tuần này');
    expect(topSlot?.textContent?.trim()).toBe('Lộ trình / Chi tiết');
    expect(metaSlot?.textContent?.trim()).toBe('Cập nhật 2 phút trước');
    expect(actionsSlot?.textContent?.trim()).toBe('Tạo mới');
  });
});
