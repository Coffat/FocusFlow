import { AppIconComponent } from '../../shared/ui/app-icon/app-icon.component';
import {
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  HostListener,
  ViewChild,
  computed,
  inject,
  signal,
} from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { FormsModule } from '@angular/forms';
import { ScrollRevealDirective } from '../../shared/directives/scroll-reveal.directive';
import { AuthService } from '../../core/services/auth.service';
import { FloatingNavbarComponent } from '../../shared/components/floating-navbar/floating-navbar.component';
import { LandingFooterComponent } from '../../shared/components/landing-footer/landing-footer.component';

export type FaqCategoryId = 'all' | 'engine' | 'pedagogy' | 'calendar' | 'pricing';

export interface FaqQuestion {
  id: string;
  orderNumber: string;
  question: string;
  answer: string;
  tags: string[];
}

export interface FaqCategory {
  id: Exclude<FaqCategoryId, 'all'>;
  badge: string;
  title: string;
  subtitle: string;
  questions: FaqQuestion[];
}

@Component({
  selector: 'app-faq',
  standalone: true,
  imports: [AppIconComponent, FormsModule, RouterLink, FloatingNavbarComponent, LandingFooterComponent, ScrollRevealDirective],
  templateUrl: './faq.component.html',
  styleUrl: './faq.component.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class FaqComponent {
  protected readonly authService = inject(AuthService);
  private readonly router = inject(Router);

  @ViewChild('searchInput') searchInputElement?: ElementRef<HTMLInputElement>;

  // Interactive Signals
  readonly searchQuery = signal<string>('');
  readonly selectedCategory = signal<FaqCategoryId>('all');

  // Track accordion open state by question id
  readonly openQuestionIds = signal<Record<string, boolean>>({
    q1: true, // First question open by default
  });

  // 10 Core Questions grouped into 4 learner-friendly categories
  readonly faqCategories: readonly FaqCategory[] = [
    {
      id: 'engine',
      badge: '01 · Lộ trình & xếp lịch',
      title: 'Lộ trình & xếp lịch',
      subtitle: 'Chia mục tiêu và xếp lịch theo giờ rảnh',
      questions: [
        {
          id: 'q1',
          orderNumber: '01.',
          question: 'FocusFlow khác gì so với Notion hay Google Calendar thông thường?',
          answer:
            'Tách riêng lộ trình học, lịch học theo giờ rảnh và hồ sơ thói quen; mọi đề xuất đều ở dạng bản nháp để bạn xem trước rồi mới bấm Áp dụng.',
          tags: ['Lộ trình thông minh', 'Xếp lịch theo giờ rảnh', 'Bạn luôn làm chủ'],
        },
        {
          id: 'q2',
          orderNumber: '02.',
          question: 'Khi tôi bận đột xuất hoặc cần nghỉ vài ngày thì lịch học sẽ xử lý ra sao?',
          answer:
            'Bài quá hạn không bao giờ bị tự dời — nằm ở mục "Bài cần chú ý" để bạn dời tay hoặc nhờ AI gợi ý lịch bù. Khi chủ động Tạm dừng lộ trình, các buổi sắp tới tự nối tiếp sau ngày quay lại mà không tính trì hoãn.',
          tags: ['Tạm dừng & nối tiếp', 'Bài cần chú ý', 'Gợi ý lịch bù'],
        },
        {
          id: 'q3',
          orderNumber: '03.',
          question: 'FocusFlow có phù hợp để học các môn chuyên sâu hoặc làm đồ án, khóa luận không?',
          answer:
            'Có. FocusFlow chia mục tiêu theo 2 bước: duyệt cột mốc trước, rồi tách bài học 30–120 phút (tự tạo 15–240 phút) và hỗ trợ tải tài liệu PDF, DOCX, TXT hoặc đường dẫn.',
          tags: ['Lộ trình 2 bước', 'Bài học 30–120 phút', 'Học từ tài liệu riêng'],
        },
        {
          id: 'q4',
          orderNumber: '04.',
          question: 'Làm sao để yên tâm AI không xếp lịch vô lý, trùng giờ hay quá tải?',
          answer:
            'Mọi bản nháp đều qua bộ kiểm tra tự động: thời lượng 30–120 phút, trần 720 phút/ngày, chống trùng giờ, khớp quỹ giờ rảnh (vượt nhẹ ≤ 30 phút có xác nhận) và đúng thứ tự bài học. Đổi giờ rảnh chỉ xếp lại lịch, không tốn lượt AI.',
          tags: ['Kiểm tra lịch tự động', 'Không trùng giờ', 'Không tốn lượt AI'],
        },
      ],
    },
    {
      id: 'pedagogy',
      badge: '02 · Tập trung & ghi nhớ',
      title: 'Tập trung & ghi nhớ',
      subtitle: 'Phòng học tập trung và ghi chú đúc kết',
      questions: [
        {
          id: 'q5',
          orderNumber: '05.',
          question: 'Phiên học nhanh 10–15 phút dùng khi nào và phòng học hỗ trợ những chế độ đồng hồ nào?',
          answer:
            'Không bắt buộc — đó là chế độ phiên nhanh 10–15 phút cho ngày bận. Ngày thường bạn dùng Pomodoro (25/45/60/90 phút, tùy chỉnh 5–180 phút) hoặc đồng hồ bấm giờ.',
          tags: ['Phiên nhanh 10–15 phút', 'Pomodoro 25/45/60/90p', 'Đồng hồ bấm giờ'],
        },
        {
          id: 'q6',
          orderNumber: '06.',
          question: 'Vì sao cuối buổi học FocusFlow yêu cầu viết ghi chú đúc kết tối thiểu 30 ký tự?',
          answer:
            'Viết 1–2 câu đúc kết (tối thiểu 30 ký tự, 6 từ khác nhau, không lặp quá 5 ký tự) giúp bạn nhớ sâu hơn thay vì chỉ bấm hoàn thành cho xong. Bước kiểm tra này chạy tức thì, không tốn lượt AI.',
          tags: ['Ghi chú đúc kết', 'Không tốn lượt AI', 'Chế độ Kiểm chứng'],
        },
        {
          id: 'q7',
          orderNumber: '07.',
          question: 'Điều gì xảy ra nếu tôi cứ dời một bài học đi dời lại nhiều lần?',
          answer:
            'Khi một bài bị dời từ 3 lần trở lên, FocusFlow tạm khóa dời tự do để nhắc bạn chọn cam kết học lại từ đầu hoặc chuyển tạm sang danh sách chờ (bài tự tạo tối thiểu 15 phút).',
          tags: ['Cảnh báo hoãn từ 3 lần', 'Cam kết học lại', 'Danh sách chờ'],
        },
      ],
    },
    {
      id: 'calendar',
      badge: '03 · Đồng bộ & bảo mật',
      title: 'Đồng bộ & bảo mật',
      subtitle: 'Đồng bộ lịch cá nhân và bảo vệ dữ liệu',
      questions: [
        {
          id: 'q8',
          orderNumber: '08.',
          question: 'Tôi có thể đồng bộ lịch học với Google Calendar hay Apple Calendar không?',
          answer:
            'Có. Hỗ trợ đồng bộ 2 chiều gần tức thời với Google Calendar và đăng ký lịch cá nhân (.ics) cho Apple Calendar, Outlook (tự cập nhật theo chu kỳ ứng dụng lịch).',
          tags: ['Google Calendar 2 chiều', 'Lịch cá nhân (.ics)', 'Apple Calendar & Outlook'],
        },
        {
          id: 'q9',
          orderNumber: '09.',
          question: 'FocusFlow bảo vệ quyền riêng tư và dữ liệu học tập của tôi như thế nào?',
          answer:
            'FocusFlow tuân thủ Luật Bảo vệ dữ liệu cá nhân 91/2025/QH15 & NĐ 356/2025/NĐ-CP, mã hóa phiên đăng nhập và ẩn danh thông tin cá nhân trước khi gửi AI. Bạn có thể xuất dữ liệu hoặc xóa tài khoản bất cứ lúc nào (xác thực mật khẩu hoặc mã 6 số qua email).',
          tags: ['Luật Bảo vệ dữ liệu 91/2025/QH15', 'Ẩn danh thông tin', 'Xuất & xóa dữ liệu'],
        },
      ],
    },
    {
      id: 'pricing',
      badge: '04 · Tài khoản & bắt đầu',
      title: 'Tài khoản & bắt đầu',
      subtitle: 'Gói Miễn phí và cách bắt đầu nhanh',
      questions: [
        {
          id: 'q10',
          orderNumber: '10.',
          question: 'Tôi có thể dùng FocusFlow miễn phí không và bắt đầu như thế nào?',
          answer:
            'Có. Gói Miễn phí có 30 lượt AI/tháng và tối đa 3 lộ trình song song, kèm đủ phòng học và đồng bộ lịch. Chỉ cần đăng ký, nhập mục tiêu, trả lời 0–3 câu hỏi ngắn và chọn giờ rảnh để nhận bản nháp lịch học.',
          tags: ['Gói Miễn Phí', '30 lượt AI/tháng', 'Tối đa 3 lộ trình'],
        },
      ],
    },
  ];

  // Category Tab Items
  readonly categoryTabs: readonly { id: FaqCategoryId; label: string }[] = [
    { id: 'all', label: 'Tất cả câu hỏi' },
    { id: 'engine', label: 'Lộ trình & xếp lịch' },
    { id: 'pedagogy', label: 'Tập trung & ghi nhớ' },
    { id: 'calendar', label: 'Đồng bộ & bảo mật' },
    { id: 'pricing', label: 'Tài khoản & bắt đầu' },
  ];

  getCategoryCount(id: FaqCategoryId): number {
    if (id === 'all') {
      return this.faqCategories.reduce((acc, cat) => acc + cat.questions.length, 0);
    }
    return this.faqCategories.find((cat) => cat.id === id)?.questions.length ?? 0;
  }

  // Filtered Categories based on search query and active tab
  readonly filteredFaqCategories = computed(() => {
    const query = this.searchQuery().toLowerCase().trim();
    const category = this.selectedCategory();

    return this.faqCategories
      .filter((cat) => category === 'all' || cat.id === category)
      .map((cat) => {
        if (!query) {
          return cat;
        }

        const filteredQuestions = cat.questions.filter((q) => {
          return (
            q.question.toLowerCase().includes(query) ||
            q.answer.toLowerCase().includes(query) ||
            q.tags.some((t) => t.toLowerCase().includes(query))
          );
        });

        return {
          ...cat,
          questions: filteredQuestions,
        };
      })
      .filter((cat) => cat.questions.length > 0);
  });

  // Total count of matching questions
  readonly totalMatchingQuestions = computed(() =>
    this.filteredFaqCategories().reduce((acc, cat) => acc + cat.questions.length, 0)
  );

  @HostListener('window:keydown', ['$event'])
  onKeyDown(event: KeyboardEvent): void {
    if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
      event.preventDefault();
      this.searchInputElement?.nativeElement.focus();
    }
  }

  selectCategory(category: FaqCategoryId): void {
    this.selectedCategory.set(category);
  }

  updateSearchQuery(query: string): void {
    this.searchQuery.set(query);
  }

  clearSearch(): void {
    this.searchQuery.set('');
  }

  toggleQuestion(id: string): void {
    this.openQuestionIds.update((state) => ({
      ...state,
      [id]: !state[id],
    }));
  }

  isQuestionOpen(id: string): boolean {
    // When a search query is entered, auto-expand matching questions
    if (this.searchQuery().trim().length > 0) {
      return true;
    }
    return !!this.openQuestionIds()[id];
  }

  startFreeJourney(): void {
    if (this.authService.isAuthenticated()) {
      void this.router.navigate([this.authService.defaultHomeRoute()]);
    } else {
      void this.router.navigate(['/sign-up']);
    }
  }
}
