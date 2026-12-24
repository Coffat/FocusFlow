import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { DashboardWeeklyGridComponent } from './dashboard-weekly-grid.component';
import { DashboardScheduleBlock } from '../../models/dashboard.model';

describe('DashboardWeeklyGridComponent', () => {
  let component: DashboardWeeklyGridComponent;
  let fixture: ComponentFixture<DashboardWeeklyGridComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [DashboardWeeklyGridComponent],
      providers: [provideRouter([])],
    }).compileComponents();

    fixture = TestBed.createComponent(DashboardWeeklyGridComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('khởi tạo thành công với ngày và tuần động theo thời gian thực', () => {
    expect(component).toBeTruthy();
    const days = component.days();
    expect(days.length).toBe(7);
    expect(days[0].label).toBe('T2');
    expect(days[6].label).toBe('CN');

    // Có ít nhất 1 ngày là isToday nếu weekOffset = 0
    const todayDays = days.filter((d) => d.isToday);
    expect(todayDays.length).toBe(1);

    // weekLabel có định dạng Tuần X (DD/MM – DD/MM)
    expect(component.weekLabel()).toMatch(/Tuần \d+ \(\d{2}\/\d{2} – \d{2}\/\d{2}\)/);
  });

  it('thay đổi weekOffset cập nhật tuần và ngày tương ứng', () => {
    fixture.componentRef.setInput('weekOffset', 1);
    fixture.detectChanges();

    const daysNextWeek = component.days();
    // Tuần kế tiếp không có isToday (vì hôm nay thuộc tuần hiện tại)
    expect(daysNextWeek.filter((d) => d.isToday).length).toBe(0);
  });

  it('badge Domino Shift chỉ hiển thị khi hasDominoShift = true', () => {
    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).not.toContain('Lịch đã tự động điều chỉnh');

    fixture.componentRef.setInput('hasDominoShift', true);
    fixture.detectChanges();

    expect(el.textContent).toContain('Lịch đã tự động điều chỉnh');
  });

  it('hiển thị ca học và tính toán phân cấp hiển thị chính xác', () => {
    const mockBlock: DashboardScheduleBlock = {
      id: 'blk-1',
      title: 'Full IELTS Mock Test',
      dayOfWeek: 1,
      dayLabel: 'T2',
      startTime: '08:00',
      endTime: '10:00',
      type: 'upcoming',
      code: 'RD-IELTS-75',
      pomodoroCount: 4,
      durationMinutes: 120,
    };

    fixture.componentRef.setInput('scheduleBlocks', [mockBlock]);
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('Full IELTS Mock Test');
    expect(el.textContent).toContain('08:00 – 10:00');
    expect(el.textContent).toContain('RD-IELTS-75');
    expect(el.textContent).toContain('4 phiên');
  });

  it('khung giờ co giãn theo dữ liệu để buổi tối không bị cắt', () => {
    const evening: DashboardScheduleBlock = {
      id: 'blk-eve', title: 'Ôn tập', dayOfWeek: 3, dayLabel: 'T4',
      startTime: '19:00', endTime: '21:30', type: 'upcoming',
    };
    fixture.componentRef.setInput('weekOffset', 1);
    fixture.componentRef.setInput('scheduleBlocks', [evening]);
    fixture.detectChanges();

    const range = component.visibleRange();
    expect(range.startHour).toBeLessThanOrEqual(18);
    expect(range.endHour).toBeGreaterThanOrEqual(22);
    expect(range.endHour - range.startHour).toBeGreaterThanOrEqual(6);
  });

  it('các buổi trùng giờ được chia làn song song, không đè lên nhau', () => {
    const a: DashboardScheduleBlock = {
      id: 'a', title: 'A', dayOfWeek: 2, dayLabel: 'T3', startTime: '09:00', endTime: '10:00', type: 'upcoming',
    };
    const b: DashboardScheduleBlock = { ...a, id: 'b', title: 'B', startTime: '09:30', endTime: '10:30' };
    const c: DashboardScheduleBlock = { ...a, id: 'c', title: 'C', startTime: '11:00', endTime: '12:00' };
    fixture.componentRef.setInput('scheduleBlocks', [a, b, c]);
    fixture.detectChanges();

    const placed = component.positionedForDay(2);
    const byId = new Map(placed.map((p) => [p.block.id, p]));
    expect(byId.get('a')?.leftPct).toBe(0);
    expect(byId.get('b')?.leftPct).toBe(50);
    expect(byId.get('b')?.widthPct).toBe(50);
    expect(byId.get('c')?.widthPct).toBe(100);
  });
});
