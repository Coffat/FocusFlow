import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { Component, signal } from '@angular/core';
import {
  AiInsightBannerComponent,
  AiInsightBannerType,
} from './ai-insight-banner.component';

@Component({
  standalone: true,
  imports: [AiInsightBannerComponent],
  template: `
    <app-ai-insight-banner
      [type]="type()"
      [title]="title()"
      [message]="message()"
      [complianceBadge]="complianceBadge()"
      [recommendations]="recommendations()"
      [actionLabel]="actionLabel()"
      (actionClick)="onAction()"
    />
  `,
})
class TestHostComponent {
  type = signal<AiInsightBannerType>('insight');
  title = signal<string>('Gợi ý tối ưu nhịp học');
  message = signal<string>('Hiệu suất học buổi sáng tăng cao');
  complianceBadge = signal<string | undefined>('Phân tích AI');
  recommendations = signal<string[] | undefined>(['Chuyển bài khó vào 8h - 10h']);
  actionLabel = signal<string | undefined>('Tối ưu hóa lịch');

  clicked = signal<boolean>(false);
  onAction(): void {
    this.clicked.set(true);
  }
}

describe('AiInsightBannerComponent', () => {
  let fixture: ComponentFixture<TestHostComponent>;
  let host: TestHostComponent;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [TestHostComponent],
      providers: [provideRouter([])],
    }).compileComponents();

    fixture = TestBed.createComponent(TestHostComponent);
    host = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('khởi tạo thành công AiInsightBannerComponent dạng insight', () => {
    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('Gợi ý học tập thông minh');
    expect(el.textContent).not.toContain('Phân tích Thích ứng SRL');
    expect(el.textContent).not.toContain('Chu kỳ Zimmerman');
    expect(el.querySelector('.bg-purple-100')).toBeFalsy();
    expect(el.textContent).toContain('Gợi ý tối ưu nhịp học');
    expect(el.textContent).toContain('Phân tích AI');
    expect(el.textContent).toContain('Chuyển bài khó vào 8h - 10h');
  });

  it('hiển thị chính xác dạng domino_shift với biến ngữ nghĩa warning-soft', () => {
    host.type.set('domino_shift');
    host.title.set('Điều chỉnh lịch học tự động');
    host.message.set('3 bài học đã được tự động dời hạn hoàn thành');
    host.complianceBadge.set('3 bài học');
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('Điều chỉnh lịch học tự động');
    expect(el.textContent).toContain('3 bài học đã được tự động dời hạn hoàn thành');
    expect(el.textContent).not.toContain('Chu kỳ Zimmerman');
    expect(el.querySelector('[class*="bg-[var(--warning-soft)]"]')).toBeTruthy();
  });

  it('hiển thị dạng congratulation với biến ngữ nghĩa primary-soft', () => {
    host.type.set('congratulation');
    host.title.set('Xuất sắc! Bạn đã hoàn thành mục tiêu');
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('Xuất sắc! Bạn đã hoàn thành mục tiêu');
    expect(el.querySelector('[class*="bg-[var(--primary-soft)]"]')).toBeTruthy();
  });

  it('phát sự kiện actionClick khi nhấn nút hành động', () => {
    const btn = fixture.nativeElement.querySelector('button');
    btn?.click();
    expect(host.clicked()).toBe(true);
  });
});
