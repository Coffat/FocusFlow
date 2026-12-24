import { AppIconComponent } from '@shared/ui/app-icon/app-icon.component';
import { ChangeDetectionStrategy, Component, computed, model } from '@angular/core';

export interface ScenarioSampleTask {
  title: string;
  duration: string;
  dependency?: string;
}

export interface ScenarioMilestone {
  timeframe: string;
  title: string;
  description: string;
  effortLabel: string;
  deliverable: string;
  sampleTasks: ScenarioSampleTask[];
  status: string;
  statusType: 'completed' | 'in-progress' | 'upcoming';
}

export interface StudyScenario {
  id: 'thesis' | 'aws' | 'ai';
  tabTitle: string;
  title: string;
  objective: string;
  durationBadge: string;
  weeklyPace: string;
  availabilityMode: string;
  totalEffortHours: string;
  feasibilityStatus: string;
  capacityPercent: number;
  capacityTone: 'healthy' | 'warning';
  ragSources: string[];
  milestones: ScenarioMilestone[];
}

export type ScenarioId = 'thesis' | 'aws' | 'ai';

@Component({
  selector: 'app-study-scenarios',
  standalone: true,
  imports: [AppIconComponent],
  templateUrl: './study-scenarios.component.html',
  styleUrl: './study-scenarios.component.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class StudyScenariosComponent {
  readonly activeScenario = model<ScenarioId>('thesis');

  readonly scenarios: Record<ScenarioId, StudyScenario> = {
    thesis: {
      id: 'thesis',
      tabTitle: 'Khóa luận Tốt nghiệp CNTT',
      title: 'Kịch bản: Hoàn thành Đồ án Tốt nghiệp & Khóa luận (12 tuần)',
      objective: 'Mục tiêu: Đạt điểm A, kiến trúc sạch, tài liệu chuẩn IEEE',
      durationBadge: 'Thời lượng: 6h/tuần • Tự thích ứng',
      weeklyPace: '6h/tuần',
      availabilityMode: 'Khung giờ cố định: T2–T6 (19:30–21:30) • T7 (09:00–11:30)',
      totalEffortHours: '72 giờ',
      feasibilityStatus: 'Khả thi • Tải 78% quỹ giờ rảnh',
      capacityPercent: 78,
      capacityTone: 'healthy',
      ragSources: ['Tài liệu đặc tả chuẩn', 'Tài liệu chính thức'],
      milestones: [
        {
          timeframe: 'Tuần 1 - 4',
          title: 'Phân tích Yêu cầu & Kiến trúc Hệ thống',
          description: 'Xác lập phạm vi đề tài, thiết kế cơ sở dữ liệu chuẩn hóa và luồng xử lý hệ thống.',
          effortLabel: '24 giờ • 16 buổi học',
          deliverable: 'Kiểm chứng: Phản biện đặc tả & Thiết kế dữ liệu',
          sampleTasks: [
            { title: 'Phân tích ca sử dụng & Ràng buộc nghiệp vụ', duration: '90m' },
            { title: 'Thiết kế cơ sở dữ liệu chuẩn hóa & Chỉ mục', duration: '120m', dependency: 'Sau bước phân tích' },
          ],
          status: 'Đã xong ✓',
          statusType: 'completed',
        },
        {
          timeframe: 'Tuần 5 - 8',
          title: 'Xây dựng Kiến trúc & Core API',
          description: 'Hiện thực hóa logic nghiệp vụ, kiểm soát quyền truy cập và bảo mật phiên đăng nhập.',
          effortLabel: '28 giờ • 20 buổi học',
          deliverable: 'Kiểm chứng: Kiểm thử Nghiệp vụ & API',
          sampleTasks: [
            { title: 'Cài đặt mô hình nghiệp vụ & Giao dịch dữ liệu', duration: '90m', dependency: 'Sau thiết kế CSDL' },
            { title: 'Kiểm thử tích hợp API & Xử lý sự kiện', duration: '60m', dependency: 'Sau lớp nghiệp vụ' },
          ],
          status: 'Đang thực hiện (Tuần 6)',
          statusType: 'in-progress',
        },
        {
          timeframe: 'Tuần 9 - 12',
          title: 'Kiểm thử tải & Bảo vệ',
          description: 'Hoàn thiện luận văn, đo hiệu năng chịu tải và diễn tập phản biện cùng hội đồng.',
          effortLabel: '20 giờ • 14 buổi học',
          deliverable: 'Kiểm chứng: Diễn tập Demo & Hỏi đáp Hội đồng',
          sampleTasks: [
            { title: 'Chạy kịch bản kiểm thử tải & tối ưu truy vấn', duration: '90m', dependency: 'Sau Core API' },
            { title: 'Tổng hợp ghi chú đúc kết & Slide bảo vệ', duration: '60m' },
          ],
          status: 'Dự kiến',
          statusType: 'upcoming',
        },
      ],
    },
    aws: {
      id: 'aws',
      tabTitle: 'Luyện thi AWS Solutions Architect',
      title: 'Kịch bản: Chinh phục chứng chỉ AWS SAA-C03 (8 tuần)',
      objective: 'Mục tiêu: Đạt chứng chỉ SAA-C03 (800+ điểm), làm chủ kiến trúc đám mây',
      durationBadge: 'Thời lượng: 5h/tuần • Quỹ giờ linh hoạt',
      weeklyPace: '5h/tuần',
      availabilityMode: 'Quỹ giờ linh hoạt: Mục tiêu 5 giờ/tuần • Phân bổ tự do',
      totalEffortHours: '40 giờ',
      feasibilityStatus: 'Khả thi • Dư 12% đệm dự phòng',
      capacityPercent: 88,
      capacityTone: 'healthy',
      ragSources: ['AWS SAA-C03 Exam Guide', 'Well-Architected Docs'],
      milestones: [
        {
          timeframe: 'Tuần 1 - 3',
          title: 'IAM, VPC & Mạng Đám Mây Toàn Diện',
          description: 'Cấu hình CIDR, Subnet, Route Table, NAT Gateway và Security Group đa tầng.',
          effortLabel: '15 giờ • 10 buổi học',
          deliverable: 'Kiểm chứng: Lab thiết kế VPC Multi-AZ',
          sampleTasks: [
            { title: 'Chia dải CIDR & Public/Private Subnet', duration: '60m' },
            { title: 'Thực hành IAM Policy & Least Privilege', duration: '90m', dependency: 'Sau bài VPC' },
          ],
          status: 'Đã xong ✓',
          statusType: 'completed',
        },
        {
          timeframe: 'Tuần 4 - 6',
          title: 'Compute, Storage & High Availability',
          description: 'Thiết kế Auto Scaling EC2, S3 Tiering, Aurora Serverless v2 và DynamoDB.',
          effortLabel: '15 giờ • 11 buổi học',
          deliverable: 'Kiểm chứng: Sơ đồ kiến trúc High Availability',
          sampleTasks: [
            { title: 'Thiết kế ALB + Auto Scaling Group', duration: '90m', dependency: 'Sau VPC Multi-AZ' },
            { title: 'So sánh S3 Storage Classes & Lifecycle', duration: '45m' },
          ],
          status: 'Đang thực hiện (Tuần 5)',
          statusType: 'in-progress',
        },
        {
          timeframe: 'Tuần 7 - 8',
          title: 'Mock Exam & Tối Ưu Chi Phí (FinOps)',
          description: 'Giải đề thi thử theo áp lực thời gian thực và tổng hợp lỗ hổng qua ghi chú đúc kết.',
          effortLabel: '10 giờ • 8 buổi học',
          deliverable: 'Kiểm chứng: Đạt ≥ 82% Mock Exam',
          sampleTasks: [
            { title: 'Thi thử Full-length 65 câu SAA-C03', duration: '120m', dependency: 'Sau bài HA Lab' },
            { title: 'Phân tích câu sai & cập nhật hồ sơ năng lực', duration: '60m' },
          ],
          status: 'Dự kiến',
          statusType: 'upcoming',
        },
      ],
    },
    ai: {
      id: 'ai',
      tabTitle: 'Chuyển ngành AI Engineer',
      title: 'Kịch bản: Chuyển dịch năng lực AI Engineer (12 tuần)',
      objective: 'Mục tiêu: Làm chủ tìm kiếm ngữ nghĩa, đánh giá mô hình & triển khai thực tế',
      durationBadge: 'Thời lượng: 8h/tuần • Dự án Portfolio',
      weeklyPace: '8h/tuần',
      availabilityMode: 'Khung giờ cố định: T2/T4/T6 (20:00–22:00) • CN (09:00–11:00)',
      totalEffortHours: '96 giờ',
      feasibilityStatus: 'Sát ngưỡng • Khuyến nghị giữ đệm 15%',
      capacityPercent: 92,
      capacityTone: 'warning',
      ragSources: ['Tài liệu nghiên cứu RAG', 'Tài liệu Vector DB & Serving'],
      milestones: [
        {
          timeframe: 'Tuần 1 - 4',
          title: 'PyTorch, Transformers & Vector DBs',
          description: 'Nắm vững cơ chế chú ý, tách đoạn ngữ nghĩa và lập chỉ mục vector hiệu năng cao.',
          effortLabel: '32 giờ • 22 buổi học',
          deliverable: 'Kiểm chứng: Đánh giá tìm kiếm ngữ nghĩa',
          sampleTasks: [
            { title: 'Cài đặt luồng nhúng văn bản & chỉ mục HNSW', duration: '90m' },
            { title: 'Đo độ chính xác truy hồi trên tập mẫu', duration: '60m', dependency: 'Sau bài chỉ mục' },
          ],
          status: 'Đã xong ✓',
          statusType: 'completed',
        },
        {
          timeframe: 'Tuần 5 - 8',
          title: 'Tìm kiếm nâng cao & Kiểm soát chất lượng AI',
          description: 'Kết hợp tìm kiếm từ khóa + ngữ nghĩa, xếp hạng lại và chống sai lệch đầu ra.',
          effortLabel: '36 giờ • 24 buổi học',
          deliverable: 'Kiểm chứng: Bộ kiểm thử chuẩn không suy giảm',
          sampleTasks: [
            { title: 'Kết hợp tìm kiếm từ khóa, vector & xếp hạng lại', duration: '120m', dependency: 'Sau bài đo độ chính xác' },
            { title: 'Xây dựng bộ kiểm thử tự động đánh giá đầu ra', duration: '90m', dependency: 'Sau bài xếp hạng lại' },
          ],
          status: 'Đang thực hiện (Tuần 6)',
          statusType: 'in-progress',
        },
        {
          timeframe: 'Tuần 9 - 12',
          title: 'Tinh chỉnh mô hình & Triển khai Production',
          description: 'Tinh chỉnh mô hình trên dữ liệu riêng, tối ưu tốc độ phản hồi và đo độ trễ.',
          effortLabel: '28 giờ • 18 buổi học',
          deliverable: 'Kiểm chứng: Dịch vụ hỏi đáp tài liệu hoàn chỉnh',
          sampleTasks: [
            { title: 'Tinh chỉnh LoRA & đánh giá độ chính xác câu trả lời', duration: '120m', dependency: 'Sau bộ kiểm thử' },
            { title: 'Đóng gói API phản hồi trực tiếp theo thời gian thực', duration: '90m' },
          ],
          status: 'Dự kiến',
          statusType: 'upcoming',
        },
      ],
    },
  };

  readonly currentScenario = computed(() => this.scenarios[this.activeScenario()]);

  setScenario(scenario: ScenarioId): void {
    this.activeScenario.set(scenario);
  }
}
