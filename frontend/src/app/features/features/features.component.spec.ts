import { ComponentFixture, DeferBlockBehavior, DeferBlockState, TestBed } from '@angular/core/testing';
import { provideRouter, Router } from '@angular/router';
import { signal } from '@angular/core';
import { FeaturesComponent } from './features.component';
import { AuthService, DefaultHomeRoute } from '../../core/services/auth.service';

describe('FeaturesComponent', () => {
  let component: FeaturesComponent;
  let fixture: ComponentFixture<FeaturesComponent>;
  let router: Router;
  let authServiceMock: {
    isAuthenticated: ReturnType<typeof signal<boolean>>;
    defaultHomeRoute: ReturnType<typeof signal<DefaultHomeRoute>>;
  };

  beforeEach(async () => {
    authServiceMock = {
      isAuthenticated: signal<boolean>(false),
      defaultHomeRoute: signal<DefaultHomeRoute>('/dashboard'),
    };

    await TestBed.configureTestingModule({
      imports: [FeaturesComponent],
      deferBlockBehavior: DeferBlockBehavior.Manual,
      providers: [
        provideRouter([]),
        { provide: AuthService, useValue: authServiceMock },
      ],
    }).compileComponents();

    fixture = TestBed.createComponent(FeaturesComponent);
    component = fixture.componentInstance;
    router = TestBed.inject(Router);
    vi.spyOn(router, 'navigate').mockImplementation(() => Promise.resolve(true));
    fixture.detectChanges();
    for (const block of await fixture.getDeferBlocks()) {
      await block.render(DeferBlockState.Complete);
    }
  });

  it('should create and render Hero Section with learner-friendly copy', () => {
    expect(component).toBeTruthy();
    const el = fixture.nativeElement as HTMLElement;

    expect(el.textContent).toContain('TÍNH NĂNG CỐT LÕI');
    expect(el.textContent).toContain('HỆ SINH THÁI TỰ HỌC');
    expect(el.textContent).toContain('Chu trình 6 bước khép kín');
    expect(el.textContent).not.toContain('SRS v1.3');
    expect(el.textContent).not.toContain('4 Bounded Contexts');
  });

  it('should render all 6 learner-facing FocusFlow subsystems in the Bento Grid without backend jargon', () => {
    const el = fixture.nativeElement as HTMLElement;
    const text = el.textContent ?? '';

    expect(text).toContain('01 / Lập Lộ Trình & Tài Liệu');
    expect(text).toContain('Khởi tạo Lộ trình Bám Sát Tài Liệu & Phỏng Vấn Mục Tiêu');
    expect(el.querySelector('a[href="/how-it-works"]')).toBeTruthy();

    expect(text).toContain('02 / Xếp Lịch Chính Xác');
    expect(text).toContain('Lịch Linh Hoạt / Cố Định & Kiểm Duyệt 3 Lớp');
    expect(text).toContain('Đổi giờ rảnh xếp lại lịch không tốn lượt AI');

    expect(text).toContain('03 / Không Gian Học Tập');
    expect(text).toContain('Đồng hồ Thời Gian Thực, Phiên Nhanh & Đúc Kết');
    expect(text).toContain('Pomodoro 25:00 | Phiên nhanh 15:00 | Bấm giờ');

    expect(text).toContain('04 / Môi Trường Tập Trung');
    expect(text).toContain('Lá Chắn Tập Trung, Ghi Chú Nhanh & Âm Thanh Nền');

    expect(text).toContain('05 / Phục Hồi Thích Ứng');
    expect(text).toContain('Dời Lịch An Toàn, Gỡ Bù Trễ Hạn & Chống Trì Hoãn');

    expect(text).toContain('06 / Kiểm Chứng & Đánh Giá');
    expect(text).toContain('Chế Độ Kiểm Chứng, Hồ Sơ Năng Lực & Tổng Kết Tuần Bằng AI');

    expect(text).not.toContain('pgvector');
    expect(text).not.toContain('tsvector');
    expect(text).not.toContain('<untrusted_knowledge_context>');
    expect(text).not.toContain('FIT_CAPACITY');
    expect(text).not.toContain('PARTIAL_COMPLETED');
    expect(text).not.toContain('reschedule_count');
    expect(text).not.toContain('TakeawayGuard');
    expect(text).not.toContain('Web Audio API');
  });

  it('should default to thesis scenario and allow switching to certificate and language', () => {
    const el = fixture.nativeElement as HTMLElement;

    expect(component.activeDisciplineTab()).toBe('thesis');
    expect(component.currentDiscipline().tabLabel).toBe('Đồ án & Nghiên cứu CNTT');
    expect(el.textContent).toContain('Tài liệu cá nhân • Thứ tự logic • Kiểm chứng');
    expect(el.textContent).toContain('Tóm tắt kiểm tra lộ trình');
    expect(el.textContent).toContain('Phê duyệt 2 bước & Kiểm tra độ khả thi');

    component.setDiscipline('certificate');
    fixture.detectChanges();

    expect(component.activeDisciplineTab()).toBe('certificate');
    expect(component.currentDiscipline().tabLabel).toBe('Chứng chỉ & Người đi làm');
    expect(el.textContent).toContain('Lịch người đi làm • Thu gọn phạm vi • Phiên nhanh');
    expect(el.textContent).toContain('Thông số phiên học linh hoạt');
    expect(el.textContent).toContain('Bảo Toàn Nhịp Học Không Áp Lực');

    component.setDiscipline('language');
    fixture.detectChanges();

    expect(component.activeDisciplineTab()).toBe('language');
    expect(component.currentDiscipline().tabLabel).toBe('Ngoại ngữ & Tự học Dài hạn');
    expect(el.textContent).toContain('Tập trung sâu • Âm thanh nền • Tổng kết tuần');
    expect(el.textContent).toContain('Báo cáo tổng kết tuần');
    expect(el.textContent).toContain('Khép Kín Chu Trình Tự Học Hiệu Quả');
  });

  it('should navigate unauthenticated users to sign-up on getStarted()', () => {
    authServiceMock.isAuthenticated.set(false);

    component.getStarted();
    expect(router.navigate).toHaveBeenCalledWith(['/sign-up']);
  });

  it('should navigate authenticated users to roadmaps on getStarted()', () => {
    authServiceMock.isAuthenticated.set(true);

    component.getStarted();
    expect(router.navigate).toHaveBeenCalledWith(['/roadmaps']);
  });

  it('should render Zimmerman spotlight, pricing CTA, and zero fabricated Stitch strings', () => {
    const el = fixture.nativeElement as HTMLElement;
    const text = el.textContent ?? '';

    expect(text).toContain('Barry J. Zimmerman (2002)');
    expect(text).toContain('Mô hình Tự điều chỉnh học tập — Nền tảng phương pháp của FocusFlow');

    expect(text).toContain('Sẵn sàng xây dựng lộ trình tự học có kiểm soát và thích ứng theo nhịp sống thực?');
    expect(text).toContain('30 lượt điều phối AI miễn phí mỗi tháng');
    expect(text).toContain('Bắt đầu miễn phí');
    expect(text).toContain('Xem bảng giá gói');
    expect(el.querySelector('a[href="/pricing"]')).toBeTruthy();

    expect(text).not.toContain('Elena Rostova');
    expect(text).not.toContain('ETH Zürich');
    expect(text).not.toContain('CognitiveBlock');
    expect(text).not.toContain('weekly_review_summary.json');
  });
});
