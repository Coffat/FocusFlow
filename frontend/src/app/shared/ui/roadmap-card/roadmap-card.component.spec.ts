import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { Component, signal } from '@angular/core';
import {
  RoadmapCardComponent,
  RoadmapCardInput,
  RoadmapCardVariant,
} from './roadmap-card.component';

@Component({
  standalone: true,
  imports: [RoadmapCardComponent],
  template: `
    <app-roadmap-card
      [roadmap]="roadmap()"
      [variant]="variant()"
      (pauseRoadmap)="onPause($event)"
      (resumeRoadmap)="onResume($event)"
      (archive)="onArchive($event)"
    />
  `,
})
class TestHostComponent {
  roadmap = signal<RoadmapCardInput>({
    id: 'rm-101',
    title: 'Mastering FastAPI Clean Architecture',
    description: 'Chinh phục Ports & Adapters và Asyncpg.',
    status: 'ACTIVE',
    target_date: '2026-12-31',
    tags: ['Backend', 'Python'],
  });
  variant = signal<RoadmapCardVariant>('full');

  pausedId = signal<string | null>(null);
  resumedId = signal<string | null>(null);
  archivedId = signal<string | null>(null);

  onPause(id: string): void {
    this.pausedId.set(id);
  }

  onResume(id: string): void {
    this.resumedId.set(id);
  }

  onArchive(id: string): void {
    this.archivedId.set(id);
  }
}

describe('RoadmapCardComponent', () => {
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

  it('khởi tạo thành công RoadmapCardComponent ở dạng full', () => {
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('.roadmap-card-full')).toBeTruthy();
    expect(el.textContent).toContain('Mastering FastAPI Clean Architecture');
    expect(el.textContent).toContain('ĐANG KÍCH HOẠT');
    expect(el.textContent).toContain('Tiếp tục học');
  });

  it('hiển thị chính xác thẻ lộ trình ở dạng compact', () => {
    host.variant.set('compact');
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('.roadmap-card-compact')).toBeTruthy();
    expect(el.querySelector('.roadmap-card-full')).toBeFalsy();
    expect(el.textContent).toContain('Chi tiết →');
  });

  it('hiển thị đúng huy hiệu khi lộ trình ở trạng thái PAUSED', () => {
    host.roadmap.set({
      id: 'rm-102',
      title: 'AWS SAA Cloud Certification',
      status: 'PAUSED',
      tags: ['Cloud', 'AWS'],
    });
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('ĐANG TẠM DỪNG');
    expect(el.textContent).toContain('Kích hoạt lại lộ trình');
    expect(el.textContent).toContain('Lịch học đã được tạm dời an toàn');
    expect(el.textContent).not.toContain('reschedule_count');
    expect(el.textContent).not.toContain('Domino Shift');
    expect(el.textContent).not.toContain('DOMINO SHIFT');
  });

  it('mở menu 3 chấm và phát sự kiện pause khi chọn Tạm dừng', () => {
    const cardInstance = fixture.debugElement.children[0].componentInstance as RoadmapCardComponent;
    cardInstance.toggleMenu(new MouseEvent('click'));
    fixture.detectChanges();

    expect(cardInstance.showMenu()).toBe(true);
    cardInstance.onPause();
    expect(host.pausedId()).toBe('rm-101');
  });

  it('phát sự kiện archive khi chọn Lưu trữ', () => {
    const cardInstance = fixture.debugElement.children[0].componentInstance as RoadmapCardComponent;
    cardInstance.onArchive();
    expect(host.archivedId()).toBe('rm-101');
  });

  it('tính toán progress và taskRatio thực tế, không dùng số liệu mock hardcoded', () => {
    const cardInstance = fixture.debugElement.children[0].componentInstance as RoadmapCardComponent;

    // Không có metrics -> nói rõ chưa có số liệu, không báo 0% (0/0 Tasks)
    expect(cardInstance.progressLabel()).toBe('—');
    expect(cardInstance.taskRatio()).toBe('(Chưa có số liệu)');

    // Có metrics thực tế -> tính toán chuẩn xác
    host.roadmap.set({
      id: 'rm-103',
      title: 'Fullstack Go Angular',
      status: 'ACTIVE',
      totalTasks: 20,
      completedTasks: 15,
    });
    fixture.detectChanges();

    expect(cardInstance.progress()).toBe(75);
    expect(cardInstance.taskRatio()).toBe('(15/20 Tasks)');

    // Một chữ số thập phân, cùng cách làm tròn với progress_pct của dashboard
    host.roadmap.set({ id: 'rm-105', title: 'Backend', completedTasks: 3, totalTasks: 9 });
    fixture.detectChanges();
    expect(cardInstance.progressLabel()).toBe('33.3%');
  });

  it('không hiển thị dữ liệu giả hardcoded khi thiếu nextTaskTitle và description', () => {
    host.roadmap.set({
      id: 'rm-104',
      title: 'Học Tiếng Nhật N3',
      status: 'ACTIVE',
    });
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    const text = el.textContent ?? '';
    expect(text).not.toContain('FastAPI');
    expect(text).not.toContain('Taskiq');
    expect(text).not.toContain('Mốc 2: Ports & Adapters');
    expect(text).not.toContain('Evening Flow');
    expect(text).toContain('Đang thực thi theo lịch chính thức');
    expect(text).toContain('Lộ trình học tập cá nhân hóa sắp xếp theo thứ tự bài học hợp lý và đồng bộ với lịch rảnh của bạn.');
    expect(text).toContain('Quỹ giờ linh hoạt / cố định');
  });
});
