import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  signal,
} from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { ScrollRevealDirective } from '../../shared/directives/scroll-reveal.directive';
import { AuthService } from '../../core/services/auth.service';
import { FloatingNavbarComponent } from '../../shared/components/floating-navbar/floating-navbar.component';
import { LandingFooterComponent } from '../../shared/components/landing-footer/landing-footer.component';

export type DisciplineKey = 'thesis' | 'certificate' | 'language';

export interface DisciplineInfo {
  id: DisciplineKey;
  tabLabel: string;
  badge: string;
  icon: string;
  title: string;
  desc: string;
  highlights: string[];
  codeOrDataTitle: string;
  codeOrDataBadge: string;
  previewType: DisciplineKey;
  milestoneTitle: string;
  milestoneDesc: string;
}

export interface WorkspaceTimerModeInfo {
  id: 'pomodoro' | 'mvs' | 'stopwatch';
  label: string;
  duration: string;
  active: boolean;
}

@Component({
  selector: 'app-features',
  standalone: true,
  imports: [RouterLink, FloatingNavbarComponent, LandingFooterComponent, ScrollRevealDirective],
  templateUrl: './features.component.html',
  styleUrl: './features.component.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class FeaturesComponent {
  protected readonly authService = inject(AuthService);
  private readonly router = inject(Router);

  // Active Scenario Tab Signal
  readonly activeDisciplineTab = signal<DisciplineKey>('thesis');

  // Real Study Workspace Studio Timer Modes
  readonly timerModes: readonly WorkspaceTimerModeInfo[] = [
    { id: 'pomodoro', label: 'Pomodoro', duration: '25:00', active: true },
    { id: 'mvs', label: 'Phiên nhanh', duration: '15:00', active: false },
    { id: 'stopwatch', label: 'Bấm giờ', duration: '00:00', active: false },
  ];

  // 3 Real FocusFlow Scenarios
  readonly disciplinesData: Record<DisciplineKey, DisciplineInfo> = {
    thesis: {
      id: 'thesis',
      tabLabel: 'Đồ án & Nghiên cứu CNTT',
      badge: 'Tài liệu cá nhân • Thứ tự logic • Kiểm chứng',
      icon: 'account_tree',
      title: 'Chia nhỏ đồ án phức tạp thành lộ trình khả thi và chứng minh năng lực thực chứng.',
      desc: 'Tải lên tài liệu đặc tả, PDF/DOCX hoặc liên kết bài giảng của bạn. Hệ thống đảm bảo thứ tự bài học hợp lý, đối chiếu quỹ giờ cố định và mở Chế độ Kiểm chứng ở cuối mỗi cột mốc.',
      highlights: [
        'Phỏng vấn mục tiêu (0–3 câu hỏi) làm rõ trình độ nền tảng và ràng buộc thời gian',
        'Kiểm tra thứ tự học tập chặt chẽ, không đảo ngược bài học tiên quyết',
        'Chế độ Kiểm chứng đối chiếu ghi chú đúc kết để phát hiện điểm mù & độ lệch tự tin',
      ],
      codeOrDataTitle: 'Tóm tắt kiểm tra lộ trình',
      codeOrDataBadge: '● Đã kiểm duyệt',
      previewType: 'thesis',
      milestoneTitle: 'Phê duyệt 2 bước & Kiểm tra độ khả thi',
      milestoneDesc: 'Lịch chính thức chỉ thay đổi khi bạn bấm Áp dụng từ bản nháp đề xuất.',
    },
    certificate: {
      id: 'certificate',
      tabLabel: 'Chứng chỉ & Người đi làm',
      badge: 'Lịch người đi làm • Thu gọn phạm vi • Phiên nhanh',
      icon: 'schedule',
      title: 'Giữ vững tiến độ chứng chỉ dài hạn ngay cả trong những tuần tăng ca bận rộn.',
      desc: 'Thiết lập nhanh theo mẫu lịch người đi làm và tùy chọn thu gọn phạm vi vừa quỹ giờ thực tế. Ngày bận chỉ cần 10–15 phút Phiên học tối thiểu giữ nhịp mà không gãy lịch.',
      highlights: [
        'Tối ưu lại lịch khi đổi giờ rảnh không tiêu tốn lượt AI',
        'Tự động lưu mỗi 60s & bảo toàn phiên học dở dang từ 10 phút trở lên',
        'Tạm dừng và tịnh tiến lịch an toàn mà không tính phạt dời lịch',
      ],
      codeOrDataTitle: 'Thông số phiên học linh hoạt',
      codeOrDataBadge: '● Lưu tự động 60s',
      previewType: 'certificate',
      milestoneTitle: 'Bảo Toàn Nhịp Học Không Áp Lực',
      milestoneDesc: 'Ghi chú đúc kết yêu cầu tối thiểu 30 ký tự & 6 từ phân biệt (0 lượt AI).',
    },
    language: {
      id: 'language',
      tabLabel: 'Ngoại ngữ & Tự học Dài hạn',
      badge: 'Tập trung sâu • Âm thanh nền • Tổng kết tuần',
      icon: 'psychology',
      title: 'Học sâu theo khung năng lượng sinh học và phản tư định kỳ mỗi tuần.',
      desc: 'Phân bổ các bài học đòi hỏi tập trung cao vào khung giờ năng lượng tốt nhất trong ngày. Kết hợp không gian học tập với 5 kênh âm thanh nền, cảnh báo rời tab và Báo cáo tổng kết tuần bằng AI.',
      highlights: [
        '5 kênh âm thanh nền phát trực tiếp (Mưa, Cafe, Tiếng ồn nâu/hồng, Lò sưởi)',
        'Lá chắn tập trung đếm lần rời tab, tính Điểm tập trung, hỗ trợ Khóa tĩnh lặng',
        'Hồ sơ năng lực cá nhân lưu giữ điểm mạnh & thói quen xuyên suốt nhiều lộ trình',
      ],
      codeOrDataTitle: 'Báo cáo tổng kết tuần',
      codeOrDataBadge: '● Tự phản tư',
      previewType: 'language',
      milestoneTitle: 'Khép Kín Chu Trình Tự Học Hiệu Quả',
      milestoneDesc: 'Đo lường 4 chỉ số: Tổng giờ tập trung, Hoàn thành bài học, Bám sát lịch và Phục hồi tuần.',
    },
  };

  readonly currentDiscipline = computed(() => this.disciplinesData[this.activeDisciplineTab()]);

  setDiscipline(discipline: DisciplineKey): void {
    this.activeDisciplineTab.set(discipline);
  }

  getStarted(): void {
    if (this.authService.isAuthenticated()) {
      this.router.navigate(['/roadmaps']);
    } else {
      this.router.navigate(['/sign-up']);
    }
  }
}
