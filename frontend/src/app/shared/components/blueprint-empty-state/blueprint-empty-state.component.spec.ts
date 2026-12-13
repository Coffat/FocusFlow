import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import {
  BlueprintEmptyStateComponent,
  DEFAULT_STARTER_TEMPLATES,
  StarterTemplate,
} from './blueprint-empty-state.component';

describe('BlueprintEmptyStateComponent', () => {
  let component: BlueprintEmptyStateComponent;
  let fixture: ComponentFixture<BlueprintEmptyStateComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [BlueprintEmptyStateComponent],
      providers: [provideRouter([])],
    }).compileComponents();

    fixture = TestBed.createComponent(BlueprintEmptyStateComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('khởi tạo thành công BlueprintEmptyStateComponent', () => {
    expect(component).toBeTruthy();
  });

  it('hiển thị Split Editorial Hero với tiêu đề mặc định, mô tả, giá trị cốt lõi và icon SVG', () => {
    const el = fixture.nativeElement as HTMLElement;
    const hero = el.querySelector('[data-testid="empty-state-hero"]');
    expect(hero).toBeTruthy();
    expect(el.textContent).toContain('Chưa có lộ trình học tập nào');
    expect(el.textContent).toContain('Trợ lý Học tập Thích ứng AI');
    expect(el.textContent).toContain('Chia cột mốc rõ ràng');
    expect(el.textContent).toContain('Xếp lịch khớp giờ rảnh');
    expect(el.textContent).toContain('Tự điều chỉnh khi trễ');
    expect(el.querySelector('svg')).toBeTruthy();
  });

  it('hiển thị thẻ Mini Product Preview mang aria-hidden với 3 cột mốc và 3 khung giờ rảnh', () => {
    const el = fixture.nativeElement as HTMLElement;
    const preview = el.querySelector('[data-testid="empty-state-preview"]');
    expect(preview).toBeTruthy();
    expect(preview?.getAttribute('aria-hidden')).toBe('true');
    expect(preview?.textContent).toContain('Bản xem trước lộ trình');
    expect(preview?.textContent).toContain('AI Lập lịch');
    expect(preview?.textContent).toContain('4/4 bài');
    expect(preview?.textContent).toContain('60%');
    expect(preview?.textContent).toContain('Tuần 7–10');
    expect(preview?.textContent).toContain('T2 19:30 • 60p');
    expect(preview?.textContent).toContain('T4 19:30 • 45p');
    expect(preview?.textContent).toContain('T6 20:00 • 60p');
  });

  it('hiển thị 3 starter templates mặc định kèm data-testid tương ứng', () => {
    const el = fixture.nativeElement as HTMLElement;
    for (const tpl of DEFAULT_STARTER_TEMPLATES) {
      const card = el.querySelector(
        `[data-testid="starter-template-card-${tpl.id}"]`
      );
      expect(card).toBeTruthy();
      expect(card?.textContent).toContain(tpl.title);
    }
  });

  it('phát sự kiện selectTemplate khi bấm vào thẻ starter template trên DOM', () => {
    const spy = vi.fn();
    component.selectTemplate.subscribe(spy);

    const el = fixture.nativeElement as HTMLElement;
    const firstTpl = DEFAULT_STARTER_TEMPLATES[0];
    const card = el.querySelector<HTMLButtonElement>(
      `[data-testid="starter-template-card-${firstTpl.id}"]`
    );
    expect(card).toBeTruthy();
    card?.click();

    expect(spy).toHaveBeenCalledWith(firstTpl);
  });

  it('phát sự kiện selectTemplate khi gọi onSelectTemplate với mẫu tùy chỉnh', () => {
    const spy = vi.fn();
    component.selectTemplate.subscribe(spy);

    const testTpl: StarterTemplate = {
      id: 'custom-tpl',
      title: 'Data Science & MLOps',
      subtitle: 'Xây dựng pipeline ML',
      categoryTag: 'Data',
      weeksCount: 6,
      tasksCount: 40,
      tags: ['Data', 'MLOps'],
    };

    component.onSelectTemplate(testTpl);
    expect(spy).toHaveBeenCalledWith(testTpl);
  });

  it('phát sự kiện createCustomRoadmap khi bấm nút CTA chính', () => {
    const spy = vi.fn();
    component.createCustomRoadmap.subscribe(spy);

    const el = fixture.nativeElement as HTMLElement;
    const ctaBtn = el.querySelector<HTMLButtonElement>(
      '[data-testid="empty-state-cta-btn"]'
    );
    expect(ctaBtn).toBeTruthy();
    ctaBtn?.click();

    expect(spy).toHaveBeenCalledTimes(1);
  });

  it('ẩn danh sách starter templates khi showTemplates là false và hiển thị shortcutKey khi được cung cấp', () => {
    fixture.componentRef.setInput('showTemplates', false);
    fixture.componentRef.setInput('shortcutKey', 'N');
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    expect(
      el.querySelector('[data-testid="starter-template-card-fastapi-microservices"]')
    ).toBeNull();
    expect(el.querySelector('kbd')?.textContent?.trim()).toBe('N');
  });
});
