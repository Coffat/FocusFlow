import { AppIconComponent } from '../../shared/ui/app-icon/app-icon.component';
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

export interface DisciplineSpecRow {
  label: string;
  value: string;
  accent?: boolean;
}

export interface DisciplineInfo {
  id: DisciplineKey;
  tabLabel: string;
  eyebrow: string;
  title: string;
  desc: string;
  highlights: string[];
  specs: DisciplineSpecRow[];
  footnote: string;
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
  imports: [AppIconComponent, RouterLink, FloatingNavbarComponent, LandingFooterComponent, ScrollRevealDirective],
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
    { id: 'pomodoro', label: 'Pomodoro', duration: '25 / 45 / 60 / 90p', active: true },
    { id: 'mvs', label: 'Phiên nhanh', duration: '10–15 phút', active: false },
    { id: 'stopwatch', label: 'Bấm giờ', duration: 'Linh hoạt', active: false },
  ];

  // 3 Real FocusFlow Scenarios
  readonly disciplinesData: Record<DisciplineKey, DisciplineInfo> = {
    thesis: {
      id: 'thesis',
      tabLabel: 'Đồ án & nghiên cứu CNTT',
      eyebrow: 'Tài liệu cá nhân · Thứ tự logic · Kiểm chứng',
      title: 'Chia nhỏ đồ án thành lộ trình khả thi và kiểm chứng hiểu biết.',
      desc: 'Tải đặc tả, PDF/DOCX hoặc liên kết bài giảng để AI giữ đúng thứ tự tiên quyết, khớp giờ rảnh và kiểm chứng cuối chặng.',
      highlights: [
        'Hỏi nhanh 0–3 câu để nắm trình độ và quỹ thời gian',
        'Giữ chặt thứ tự tiên quyết, không đảo ngược bài học',
        'Đối chiếu ghi chú đúc kết để phát hiện điểm mù kiến thức',
      ],
      specs: [
        { label: 'Tài liệu đính kèm', value: 'PDF, DOCX & liên kết bài giảng' },
        { label: 'Thứ tự bài học', value: 'Tự kiểm tra logic tiên quyết', accent: true },
        { label: 'Cập nhật lịch học', value: 'Xem trước bản nháp → Áp dụng' },
        { label: 'Kiểm chứng cuối chặng', value: 'So chiếu mức độ hiểu bài', accent: true },
      ],
      footnote: 'Bạn luôn xem trước bản nháp và bấm Áp dụng trước khi lịch chính thức thay đổi.',
    },
    certificate: {
      id: 'certificate',
      tabLabel: 'Chứng chỉ & người đi làm',
      eyebrow: 'Lịch người đi làm · Thu gọn phạm vi · Phiên nhanh',
      title: 'Giữ vững tiến độ chứng chỉ dài hạn cả trong tuần tăng ca.',
      desc: 'Khởi tạo theo mẫu lịch người đi làm và thu gọn phạm vi vừa quỹ giờ. Ngày bận chỉ cần 10–15 phút giữ nhịp.',
      highlights: [
        'Đổi giờ rảnh xếp lại lịch không tốn lượt AI',
        'Tự lưu mỗi 60s, bảo toàn phiên học từ 10 phút',
        'Tạm dừng và nối tiếp lịch an toàn, không tính phạt',
      ],
      specs: [
        { label: 'Mẫu lịch khởi tạo', value: 'Dành cho người đi làm bận rộn' },
        { label: 'Chiến lược lộ trình', value: 'Thu gọn vừa quỹ giờ thực tế', accent: true },
        { label: 'Phiên giữ nhịp ngày bận', value: '10–15 phút không gãy lịch' },
        { label: 'Tối ưu lại giờ rảnh', value: '0 lượt AI', accent: true },
      ],
      footnote: 'Đúc kết tối thiểu 30 ký tự & 6 từ phân biệt giúp giữ mạch học, không tốn lượt AI.',
    },
    language: {
      id: 'language',
      tabLabel: 'Ngoại ngữ & tự học dài hạn',
      eyebrow: 'Tập trung sâu · Âm thanh nền · Tổng kết tuần',
      title: 'Học sâu theo khung năng lượng cao và tổng kết định kỳ mỗi tuần.',
      desc: 'Đặt bài học khó vào giờ năng lượng tốt nhất, kết hợp 5 âm thanh nền, cảnh báo rời tab và tổng kết tuần AI.',
      highlights: [
        '5 kênh âm thanh nền: mưa, quán cafe, tiếng ồn, lò sưởi',
        'Nhắc khi rời tab, tính điểm tập trung và khóa tĩnh lặng',
        'Hồ sơ năng lực lưu giữ thói quen xuyên suốt nhiều lộ trình',
      ],
      specs: [
        { label: 'Khung giờ ưu tiên', value: 'Phân bổ theo giờ năng lượng cao' },
        { label: 'Âm thanh tập trung', value: '5 kênh âm thanh nền tự nhiên' },
        { label: 'Bảo vệ sự chú ý', value: 'Nhắc rời tab & tập trung sâu', accent: true },
        { label: 'Tổng kết cuối tuần', value: 'Cập nhật hồ sơ năng lực', accent: true },
      ],
      footnote: 'Theo dõi 4 chỉ số cốt lõi: giờ tập trung, hoàn thành, bám lịch và phục hồi.',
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
