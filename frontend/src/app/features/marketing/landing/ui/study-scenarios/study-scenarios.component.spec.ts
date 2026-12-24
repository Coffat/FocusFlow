import { ComponentFixture, TestBed } from '@angular/core/testing';
import { StudyScenariosComponent } from './study-scenarios.component';

describe('StudyScenariosComponent', () => {
  let component: StudyScenariosComponent;
  let fixture: ComponentFixture<StudyScenariosComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [StudyScenariosComponent],
    }).compileComponents();

    fixture = TestBed.createComponent(StudyScenariosComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should initialize with thesis scenario and domain attributes', () => {
    expect(component).toBeTruthy();
    expect(component.activeScenario()).toBe('thesis');

    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('Khóa luận Tốt nghiệp CNTT');
    expect(el.textContent).toContain('Khung giờ cố định: T2–T6 (19:30–21:30) • T7 (09:00–11:30)');
    expect(el.textContent).toContain('72 giờ');
    expect(el.textContent).toContain('Khả thi • Tải 78% quỹ giờ rảnh');
    expect(el.textContent).toContain('6h/tuần');
    const progressbar = el.querySelector('[role="progressbar"]');
    expect(progressbar?.getAttribute('aria-valuenow')).toBe('78');
    expect(el.textContent).toContain('Tài liệu đặc tả chuẩn');
    expect(el.textContent).toContain('Phân tích Yêu cầu & Kiến trúc Hệ thống');
    expect(el.textContent).toContain('24 giờ • 16 buổi học');
    expect(el.textContent).toContain('Kiểm chứng: Phản biện đặc tả & Thiết kế dữ liệu');
    expect(el.textContent).toContain('Phân tích ca sử dụng & Ràng buộc nghiệp vụ');
  });

  it('should switch to aws and ai scenarios when setScenario is called', async () => {
    component.setScenario('aws');
    fixture.detectChanges();
    await fixture.whenStable();

    let el = fixture.nativeElement as HTMLElement;
    expect(component.activeScenario()).toBe('aws');
    expect(el.textContent).toContain('Chinh phục chứng chỉ AWS SAA-C03');
    expect(el.textContent).toContain('40 giờ');
    expect(el.textContent).toContain('AWS SAA-C03 Exam Guide');
    expect(el.textContent).toContain('IAM, VPC & Mạng Đám Mây Toàn Diện');
    expect(el.textContent).toContain('Kiểm chứng: Lab thiết kế VPC Multi-AZ');

    component.setScenario('ai');
    fixture.detectChanges();
    await fixture.whenStable();

    el = fixture.nativeElement as HTMLElement;
    expect(component.activeScenario()).toBe('ai');
    expect(el.textContent).toContain('Chuyển dịch năng lực AI Engineer');
    expect(el.textContent).toContain('96 giờ');
    expect(el.textContent).toContain('Tài liệu nghiên cứu RAG');
    expect(el.textContent).toContain('Tinh chỉnh mô hình & Triển khai Production');
    expect(el.textContent).toContain('Kiểm chứng: Dịch vụ hỏi đáp tài liệu hoàn chỉnh');
  });
});
