import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { parseScheduleChanges } from '../../data/roadmap.service';
import { ScheduleScenarioCardComponent } from './schedule-scenario-card.component';

describe('ScheduleScenarioCardComponent', () => {
  const render = async (raw: Record<string, unknown>) => {
    TestBed.configureTestingModule({
      imports: [ScheduleScenarioCardComponent],
      providers: [provideRouter([])],
    });
    const changes = parseScheduleChanges({ moved_tasks: [], ...raw })!;
    const fixture = TestBed.createComponent(ScheduleScenarioCardComponent);
    fixture.componentRef.setInput('whatIf', changes.whatIf);
    fixture.componentRef.setInput('reset', changes.reset);
    await fixture.whenStable();
    return fixture.nativeElement as HTMLElement;
  };

  const whatIf = {
    daily_minutes: 90, target_date: null, current_end_date: '2027-02-10', projected_end_date: '2027-01-31',
    end_date_shift_days: -10, days_before_target: 5, unscheduled_count: 0, study_days_count: 20,
    fits_current_availability: true,
  };

  it('so sánh ngày học xong với lịch hiện tại', async () => {
    const text = (await render({ what_if: whatIf })).textContent;
    expect(text).toContain('31/01/2027');
    expect(text).toContain('Sớm hơn lịch hiện tại 10 ngày');
    expect(text).toContain('Sớm 5 ngày');
  });

  it('không khẳng định ngày xong khi còn bài chưa xếp, và nhắc cập nhật giờ rảnh', async () => {
    const root = await render({
      what_if: { ...whatIf, unscheduled_count: 3, fits_current_availability: false },
    });
    expect(root.querySelector('[data-testid="what-if-end-date"]')?.textContent).toContain('còn 3 bài');
    expect(root.textContent).not.toContain('31/01/2027');
    expect(root.querySelector('[data-testid="what-if-availability-note"] a')?.getAttribute('href')).toBe('/availability');
  });

  it('nêu tuần nhẹ và các chặng tạm chuyển vào Hàng chờ', async () => {
    const text = (await render({
      reset: {
        plan_title: 'Trở lại từng bước', rationale: 'Tuần đầu nhẹ để lấy lại nhịp.', idle_days: 12,
        light_daily_minutes: 30, light_days: 7, first_week_minutes: 120, unscheduled_count: 0,
        deferred_milestones: [{ id: 'm3', title: 'Triển khai nâng cao' }],
        target_date: null, projected_end_date: '2027-03-01', next_session_start: null,
      },
    })).textContent;
    expect(text).toContain('Trở lại từng bước');
    expect(text).toContain('Tối đa 30 phút mỗi ngày');
    expect(text).toContain('Triển khai nâng cao');
  });
});
