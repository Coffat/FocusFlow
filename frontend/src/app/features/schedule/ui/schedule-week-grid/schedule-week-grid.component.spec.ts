import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ScheduleWeekGridComponent } from './schedule-week-grid.component';
import {
  AvailabilityWindowResponse,
  ExternalBusyBlockResponse,
  ScheduleDayColumn,
  WeeklyScheduleItemResponse,
} from '../../models/schedule.model';

describe('ScheduleWeekGridComponent', () => {
  let fixture: ComponentFixture<ScheduleWeekGridComponent>;
  let component: ScheduleWeekGridComponent;

  const mockColumns: ScheduleDayColumn[] = [
    {
      localDate: '2026-11-16',
      dayOfWeek: 0,
      dayName: 'monday',
      shortLabel: 'T2',
      fullLabel: 'Thứ Hai',
      dateShort: '16/11',
      isToday: false,
      capacityMinutes: 120,
      scheduledMinutes: 60,
    },
    {
      localDate: '2026-11-17',
      dayOfWeek: 1,
      dayName: 'tuesday',
      shortLabel: 'T3',
      fullLabel: 'Thứ Ba',
      dateShort: '17/11',
      isToday: false,
      capacityMinutes: 120,
      scheduledMinutes: 0,
    },
  ];

  const mockWindows: AvailabilityWindowResponse[] = [
    {
      day_of_week: 0,
      day_name: 'monday',
      start_time: '19:00:00',
      end_time: '21:00:00',
      energy_level: 'HIGH',
      end_day_offset: 0,
      slot_type: 'FIXED',
    },
  ];

  const mockBusy: ExternalBusyBlockResponse[] = [
    {
      start_at: '2026-11-16T14:00:00',
      end_at: '2026-11-16T15:30:00',
      summary: 'Họp dự án',
      source: 'GOOGLE_CALENDAR',
    },
  ];

  const mockItems: WeeklyScheduleItemResponse[] = [
    {
      block_id: 'blk-1',
      roadmap_id: 'rm-1',
      roadmap_title: 'System Design',
      roadmap_status: 'ACTIVE',
      official_schedule_id: 'os-1',
      task_id: 'tsk-1',
      sequence_in_task: 1,
      block_type: 'STUDY',
      block_date: '2026-11-16',
      start_time: '2026-11-16T19:00:00',
      end_time: '2026-11-16T20:00:00',
      scheduled_duration_minutes: 60,
      block_status: 'SCHEDULED',
      sync_status: 'SYNCED',
      is_protected: true,
      task: {
        id: 'tsk-1',
        roadmap_id: 'rm-1',
        milestone_id: 'ms-1',
        title: 'Thiết kế Load Balancer',
        estimated_minutes: 60,
        status: 'TODO',
        reschedule_count: 0,
        is_overdue: true,
        is_blocked: false,
        is_stalled: false,
        created_at: '2026-11-16T00:00:00Z',
        updated_at: '2026-11-16T00:00:00Z',
      },
    },
  ];

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [ScheduleWeekGridComponent],
    }).compileComponents();

    fixture = TestBed.createComponent(ScheduleWeekGridComponent);
    component = fixture.componentInstance;
    fixture.componentRef.setInput('dayColumns', mockColumns);
    fixture.componentRef.setInput('items', mockItems);
    fixture.componentRef.setInput('availabilityMode', 'MODE_B');
    fixture.componentRef.setInput('availabilityWindows', mockWindows);
    fixture.componentRef.setInput('externalBusyBlocks', mockBusy);
    fixture.detectChanges();
  });

  it('hiển thị lớp Availability Mode B, lớp Google Calendar busy và thẻ block học kèm nhãn trạng thái', () => {
    const el = fixture.nativeElement as HTMLElement;
    const availLayer = el.querySelector('[data-testid="availability-window-layer"]');
    expect(el.querySelectorAll('[data-testid="availability-window-layer"]')).toHaveLength(1);
    expect(el.querySelectorAll('[data-testid="external-busy-layer"]')).toHaveLength(1);
    expect(el.querySelectorAll('[data-testid="schedule-grid-block"]')).toHaveLength(1);
    expect(availLayer?.getAttribute('title')).toContain('Năng lượng Cao');
    expect(availLayer?.getAttribute('aria-label')).toContain('Năng lượng Cao');
    expect(el.textContent).toContain('Họp dự án');
    expect(el.textContent).toContain('Thiết kế Load Balancer');
    expect(el.textContent).toContain('Quá hạn');
  });

  it('phát sự kiện selectBlock khi người dùng bấm vào một block học', () => {
    let emitted: WeeklyScheduleItemResponse | undefined;
    component.selectBlock.subscribe((item) => (emitted = item));

    const btn = fixture.nativeElement.querySelector(
      '[data-testid="schedule-grid-block"]'
    ) as HTMLButtonElement;
    btn.click();

    expect(emitted?.block_id).toBe('blk-1');
  });

  it('chế độ Ngày chỉ hiển thị 1 cột ngày đang chọn và cho phép chọn ngày khác', () => {
    fixture.componentRef.setInput('mode', 'day');
    fixture.componentRef.setInput('selectedDay', '2026-11-17');
    fixture.detectChanges();

    expect(component.visibleColumns()).toHaveLength(1);
    expect(component.visibleColumns()[0].localDate).toBe('2026-11-17');
  });

  it('tự động co giãn khung giờ hiển thị từ mặc định 07:00-22:00 khi có buổi học sớm hoặc khuya', () => {
    expect(component.visibleRange()).toEqual({ startHour: 7, endHour: 22 });

    const earlyLateItems: WeeklyScheduleItemResponse[] = [
      {
        ...mockItems[0],
        block_id: 'blk-early',
        start_time: '2026-11-16T06:00:00',
        end_time: '2026-11-16T07:00:00',
      },
      {
        ...mockItems[0],
        block_id: 'blk-late',
        start_time: '2026-11-16T22:15:00',
        end_time: '2026-11-16T23:00:00',
        scheduled_duration_minutes: 45,
      },
    ];
    fixture.componentRef.setInput('items', earlyLateItems);
    fixture.detectChanges();

    expect(component.visibleRange()).toEqual({ startHour: 6, endHour: 23 });
  });

  it('footer chú thích chỉ hiển thị các trạng thái và lớp thực sự xuất hiện trong tuần', () => {
    const el = fixture.nativeElement as HTMLElement;
    const legend = el.querySelector('[data-testid="schedule-grid-legend"]');
    expect(legend?.textContent).toContain('Quá hạn');
    expect(legend?.textContent).toContain('Khung bảo vệ');
    expect(legend?.textContent).toContain('Giờ rảnh');
    expect(legend?.textContent).toContain('Lịch ngoài');
    expect(legend?.textContent).not.toContain('Đình trệ');
    expect(legend?.textContent).not.toContain('MVS 15p');
  });

  it('vạch giờ hiện tại chỉ hiển thị bên trong cột Hôm nay', () => {
    const todayCols: ScheduleDayColumn[] = [
      { ...mockColumns[0], isToday: true },
      { ...mockColumns[1], isToday: false },
    ];
    fixture.componentRef.setInput('dayColumns', todayCols);
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    const mondayCol = el.querySelector('[data-testid="grid-day-2026-11-16"]');
    const tuesdayCol = el.querySelector('[data-testid="grid-day-2026-11-17"]');
    const indicatorVisible = component.currentTimeIndicator().visible;

    expect(tuesdayCol?.querySelector('[data-testid="live-time-indicator"]')).toBeNull();
    if (indicatorVisible) {
      expect(mondayCol?.querySelector('[data-testid="live-time-indicator"]')).toBeTruthy();
    }
  });

  it('sticky header nằm dưới tầng z-40 của navbar để không đè dropdown và block hoàn thành không có line-through', () => {
    const completedItems: WeeklyScheduleItemResponse[] = [
      {
        ...mockItems[0],
        block_id: 'blk-done',
        block_status: 'COMPLETED',
        start_time: '2026-11-16T09:00:00',
        end_time: '2026-11-16T10:00:00',
        task: {
          ...mockItems[0].task!,
          status: 'COMPLETED',
          is_overdue: false,
        },
      },
    ];
    fixture.componentRef.setInput('items', completedItems);
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    const stickyHeader = el.querySelector('[data-testid="schedule-sticky-day-header"]');
    expect(stickyHeader?.className).toContain('z-20');
    expect(stickyHeader?.className).not.toContain('z-50');

    const block = el.querySelector('[data-testid="schedule-grid-block"]');
    expect(block?.querySelector('.line-through')).toBeNull();
  });
});
