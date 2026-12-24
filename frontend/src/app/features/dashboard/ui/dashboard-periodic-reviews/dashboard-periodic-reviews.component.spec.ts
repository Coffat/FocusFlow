import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { describe, expect, it, beforeEach } from 'vitest';
import { DashboardPeriodicReviewSummary } from '../../models/dashboard.model';
import {
  DashboardPeriodicReviewsComponent,
  formatMonthlyPeriodLabel,
  formatWeeklyPeriodRange,
  resolveTrendDisplay,
} from './dashboard-periodic-reviews.component';

describe('DashboardPeriodicReviewsComponent', () => {
  let fixture: ComponentFixture<DashboardPeriodicReviewsComponent>;

  const sampleWeeklyReview: DashboardPeriodicReviewSummary = {
    id: 'rev-w-1',
    roadmapId: 'rm-1',
    roadmapTitle: 'Lộ trình FastAPI Production',
    reviewCycle: 'WEEKLY',
    periodStart: '2026-12-14',
    periodEnd: '2026-12-20',
    generatedAt: '2026-12-20T20:00:00Z',
    adherenceRatePct: 91.5,
    totalStudyHours: 12.5,
    completedTasksCount: 8,
    completedSessionsCount: 15,
    trend: 'UP',
    mainBottleneck: null,
    strengthsSummary: 'Giữ nhịp học đều đặn buổi sáng và hoàn tất đúng kế hoạch.',
    bottlenecksSummary: 'Thiếu 1 phiên ôn tập cuối tuần.',
    actionItemsCount: 3,
  };

  const sampleMonthlyReview: DashboardPeriodicReviewSummary = {
    id: 'rev-m-1',
    roadmapId: 'rm-1',
    roadmapTitle: 'Lộ trình FastAPI Production',
    reviewCycle: 'MONTHLY',
    periodStart: '2026-12-01',
    periodEnd: '2026-12-31',
    generatedAt: '2026-12-21T08:00:00Z',
    adherenceRatePct: 76,
    totalStudyHours: 38,
    completedTasksCount: 24,
    completedSessionsCount: 49,
    trend: 'DOWN',
    mainBottleneck: 'Giảm tập trung vào giữa tuần',
    strengthsSummary: '',
    bottlenecksSummary: 'Nhịp học giảm ở tuần 3 do lịch thi xen ngang.',
    actionItemsCount: 2,
  };

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [DashboardPeriodicReviewsComponent],
      providers: [provideRouter([])],
    }).compileComponents();

    fixture = TestBed.createComponent(DashboardPeriodicReviewsComponent);
  });

  it('hiển thị cả hai thẻ đánh giá tuần và tháng với chỉ số tabular, xu hướng và liên kết đúng tab', () => {
    fixture.componentRef.setInput('weeklyReview', sampleWeeklyReview);
    fixture.componentRef.setInput('monthlyReview', sampleMonthlyReview);
    fixture.detectChanges();

    const host = fixture.nativeElement as HTMLElement;
    expect(host.textContent).toContain('Tổng kết tuần & tháng');

    const headerLink = host.querySelector<HTMLAnchorElement>(
      '[data-testid="periodic-reviews-open-analytics-link"]'
    );
    expect(headerLink?.getAttribute('href')).toBe('/analytics?tab=weekly');

    const weeklyCard = host.querySelector('[data-testid="periodic-review-weekly-card"]')!;
    expect(weeklyCard.textContent).toContain('Đánh giá tuần');
    expect(weeklyCard.textContent).toContain('14/12 – 20/12/2026');
    expect(weeklyCard.textContent).toContain('Lộ trình FastAPI Production');
    expect(weeklyCard.textContent).toContain('Tăng');
    expect(weeklyCard.textContent).toContain('12.5h');
    expect(weeklyCard.textContent).toContain('91.5%');
    expect(weeklyCard.textContent).toContain('8');
    expect(weeklyCard.textContent).toContain(
      'Giữ nhịp học đều đặn buổi sáng và hoàn tất đúng kế hoạch.'
    );
    expect(weeklyCard.textContent).toContain('3 cam kết hành động');
    expect(
      weeklyCard.querySelector<HTMLAnchorElement>('[data-testid="periodic-review-weekly-cta"]')?.getAttribute('href')
    ).toBe('/analytics?tab=weekly');

    const monthlyCard = host.querySelector('[data-testid="periodic-review-monthly-card"]')!;
    expect(monthlyCard.textContent).toContain('Đánh giá tháng');
    expect(monthlyCard.textContent).toContain('Tháng 12/2026');
    expect(monthlyCard.textContent).toContain('Giảm');
    expect(monthlyCard.textContent).toContain('38h');
    expect(monthlyCard.textContent).toContain('76%');
    expect(monthlyCard.textContent).toContain('49');
    // Falls back to bottlenecksSummary when strengthsSummary is empty
    expect(monthlyCard.textContent).toContain('Nhịp học giảm ở tuần 3 do lịch thi xen ngang.');
    expect(monthlyCard.textContent).toContain('2 cam kết hành động');
    expect(
      monthlyCard.querySelector<HTMLAnchorElement>('[data-testid="periodic-review-monthly-cta"]')?.getAttribute('href')
    ).toBe('/analytics?tab=monthly');
  });

  it('hiển thị trạng thái trống mời gọi với CTA tạo đánh giá tuần và tháng khi dữ liệu là null', () => {
    fixture.componentRef.setInput('weeklyReview', null);
    fixture.componentRef.setInput('monthlyReview', null);
    fixture.detectChanges();

    const host = fixture.nativeElement as HTMLElement;
    const weeklyEmptyCta = host.querySelector<HTMLAnchorElement>(
      '[data-testid="periodic-review-weekly-empty-cta"]'
    );
    const monthlyEmptyCta = host.querySelector<HTMLAnchorElement>(
      '[data-testid="periodic-review-monthly-empty-cta"]'
    );

    expect(weeklyEmptyCta?.textContent).toContain('Tạo đánh giá tuần');
    expect(weeklyEmptyCta?.getAttribute('href')).toBe('/analytics?tab=weekly');
    expect(monthlyEmptyCta?.textContent).toContain('Tạo đánh giá tháng');
    expect(monthlyEmptyCta?.getAttribute('href')).toBe('/analytics?tab=monthly');
  });

  it('định dạng đúng khoảng ngày tuần vắt qua năm, nhãn tháng và nhãn xu hướng ổn định', () => {
    expect(formatWeeklyPeriodRange('2026-12-28', '2027-01-03')).toBe('28/12/2026 – 03/01/2027');
    expect(formatMonthlyPeriodLabel('2026-09-01', '2026-09-30')).toBe('Tháng 09/2026');
    expect(resolveTrendDisplay('FLAT').label).toBe('Ổn định');
    expect(resolveTrendDisplay(null).label).toBe('Ổn định');
  });
});
