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

    expect(el.textContent).not.toContain('TÍNH NĂNG CỐT LÕI');
    expect(el.textContent).toContain('Hệ sinh thái tự học');
    expect(el.textContent).toContain('Chu trình 6 bước khép kín');
    expect(el.textContent).not.toContain('SRS v1.3');
    expect(el.textContent).not.toContain('4 Bounded Contexts');
  });

  it('should render all 6 learner-facing FocusFlow subsystems in the Bento Grid without backend jargon', () => {
    const el = fixture.nativeElement as HTMLElement;
    const text = el.textContent ?? '';

    expect(text).toContain('6 phân hệ trọng tâm');
    expect(text).toContain('Công Cụ Học Tập & Điều Phối Lịch Linh Hoạt');

    expect(text).toContain('01 / Lập lộ trình & tài liệu');
    expect(text).toContain('Khởi tạo lộ trình bám sát tài liệu & hỏi rõ mục tiêu');
    expect(el.querySelector('a[href="/how-it-works"]')).toBeTruthy();

    expect(text).toContain('02 / Xếp lịch chính xác');
    expect(text).toContain('Xếp lịch theo giờ rảnh & kiểm tra 3 lớp');
    expect(text).toContain('Đổi giờ rảnh xếp lại lịch không tốn lượt AI');

    expect(text).toContain('03 / Không gian học tập');
    expect(text).toContain('Đồng hồ tập trung, phiên nhanh & đúc kết');
    expect(text).toContain('25 / 45 / 60 / 90p');
    expect(text).toContain('10–15 phút');
    expect(text).toContain('Lưu tự động mỗi 60s · Đúc kết ≥ 30 ký tự & ≥ 6 từ');

    expect(text).toContain('04 / Môi trường tập trung');
    expect(text).toContain('Bảo vệ tập trung, ghi chú dán & âm thanh nền');

    expect(text).toContain('05 / Phục hồi thích ứng');
    expect(text).toContain('Dời lịch an toàn, gỡ bù trễ hạn & chống trì hoãn');
    expect(text).toContain('danh sách chờ');
    expect(text).not.toContain('Backlog');

    expect(text).toContain('06 / Kiểm chứng & đánh giá');
    expect(text).toContain('Chế độ kiểm chứng, hồ sơ năng lực & tổng kết tuần bằng AI');
    expect(text).toContain('Mục tiêu ≥ 70%');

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

    expect(el.textContent).toContain('Phù hợp với từng bối cảnh tự học');
    expect(el.textContent).toContain('Cách FocusFlow hỗ trợ');
    expect(el.textContent).toContain('Sẵn sàng áp dụng');

    expect(component.activeDisciplineTab()).toBe('thesis');
    expect(component.currentDiscipline().tabLabel).toBe('Đồ án & nghiên cứu CNTT');
    expect(el.textContent).toContain('Tài liệu cá nhân · Thứ tự logic · Kiểm chứng');
    expect(el.textContent).toContain('Tài liệu đính kèm');
    expect(el.textContent).toContain('Bạn luôn xem trước bản nháp và bấm Áp dụng trước khi lịch chính thức thay đổi.');

    component.setDiscipline('certificate');
    fixture.detectChanges();

    expect(component.activeDisciplineTab()).toBe('certificate');
    expect(component.currentDiscipline().tabLabel).toBe('Chứng chỉ & người đi làm');
    expect(el.textContent).toContain('Lịch người đi làm · Thu gọn phạm vi · Phiên nhanh');
    expect(el.textContent).toContain('Phiên giữ nhịp ngày bận');
    expect(el.textContent).toContain('0 lượt AI');

    component.setDiscipline('language');
    fixture.detectChanges();

    expect(component.activeDisciplineTab()).toBe('language');
    expect(component.currentDiscipline().tabLabel).toBe('Ngoại ngữ & tự học dài hạn');
    expect(el.textContent).toContain('Tập trung sâu · Âm thanh nền · Tổng kết tuần');
    expect(el.textContent).toContain('Âm thanh tập trung');
    expect(el.textContent).toContain('Tổng kết cuối tuần');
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
