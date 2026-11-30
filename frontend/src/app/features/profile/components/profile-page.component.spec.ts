import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { computed, signal } from '@angular/core';
import { MessageService, ConfirmationService } from 'primeng/api';
import { ProfilePageComponent } from './profile-page.component';
import { ProfileService } from '../services/profile.service';
import type {
  ProfileResponseDTO,
  LearnerMemoryResponseDTO,
  LearnerSrlProfileDTO,
} from '../models/profile.model';

describe('ProfilePageComponent', () => {
  let component: ProfilePageComponent;
  let fixture: ComponentFixture<ProfilePageComponent>;

  const coldStartSrl: LearnerSrlProfileDTO = {
    total_completed_sessions: 1,
    is_cold_start: true,
    min_sessions_required: 3,
    optimal_focus_duration_mins: null,
    estimation_bias_factor: null,
    weekly_completion_rate: 0,
    peak_productivity_slots: [],
    last_aggregated_at: null,
  };

  const adaptiveSrl: LearnerSrlProfileDTO = {
    total_completed_sessions: 6,
    is_cold_start: false,
    min_sessions_required: 3,
    optimal_focus_duration_mins: 32,
    estimation_bias_factor: 1.18,
    weekly_completion_rate: 0.85,
    peak_productivity_slots: ['MORNING', 'EVENING'],
    last_aggregated_at: '2026-01-05T10:00:00Z',
  };

  const mockProfile: ProfileResponseDTO = {
    id: '11111111-1111-1111-1111-111111111111',
    email: 'learner@focusflow.ai',
    full_name: 'Minh Hoàng',
    timezone: 'Asia/Ho_Chi_Minh',
    role: 'learner',
    tier: 'PRO',
    created_at: '2026-01-01T00:00:00Z',
    srl_profile: coldStartSrl,
  };

  const mockMemory: LearnerMemoryResponseDTO = {
    id: '22222222-2222-2222-2222-222222222222',
    memory_key: 'session_capacity',
    value: { capacity_minutes: 45 },
    category: 'BEHAVIOR',
    epistemic_level: 'OBSERVED',
    confidence: 0.9,
    sample_size: 15,
    evidence: [],
    status: 'PENDING',
    created_at: '2026-01-01T00:00:00Z',
    updated_at: '2026-01-01T00:00:00Z',
  };

  const goalClarificationMemory: LearnerMemoryResponseDTO = {
    id: '33333333-3333-3333-3333-333333333333',
    memory_key: 'preference:learning_style',
    value: {
      summary: 'Ưu tiên học qua dự án thực hành ngắn và sơ đồ tư duy',
      question_text: 'Bạn tiếp thu kiến thức mới tốt nhất theo cách nào?',
      dimension: 'LEARNING_PREFERENCE',
      goal_id: 'goal-1',
      source_workflow: 'GOAL_CLARIFICATION',
    },
    category: 'PREFERENCE',
    epistemic_level: 'EXPLICIT',
    confidence: 1.0,
    sample_size: 1,
    evidence: [],
    status: 'CONFIRMED',
    created_at: '2026-01-02T00:00:00Z',
    updated_at: '2026-01-02T00:00:00Z',
  };

  const proveModeMemory: LearnerMemoryResponseDTO = {
    id: '44444444-4444-4444-4444-444444444444',
    memory_key: 'prove_mode:milestone:0195a3b2-1111-7000-8000-000000000001',
    value: {
      summary: 'Prove Mode FastAPI Async: NEEDS_REVIEW',
      source_workflow: 'PROVE_MODE',
      score: 68,
      confidence: 0.8,
      confidence_pct: 80,
      calibration_error: 0.12,
      milestone_title: 'FastAPI Async & Dependency Injection',
      required_concepts: [
        'py-collections-comprehensions',
        'asyncio_event_loop',
        'rest_api_jwt_rbac',
        'ci_cd_k8s_cli',
        'Depends',
      ],
      corrective_action: 'Viết thêm 2 ví dụ thực hành về async generator dependency.',
    },
    category: 'KNOWLEDGE',
    epistemic_level: 'OBSERVED',
    confidence: 0.9,
    sample_size: 2,
    evidence: [],
    status: 'PENDING',
    created_at: '2026-01-03T00:00:00Z',
    updated_at: '2026-01-03T00:00:00Z',
  };

  const conceptMasteryMemory: LearnerMemoryResponseDTO = {
    id: '45454545-4545-4545-4545-454545454545',
    memory_key: 'prove_mode:asyncio_event_loop',
    value: {
      confidence: 0.85,
      concept_key: 'asyncio_event_loop',
      mastery_score: 0.9,
    },
    category: 'KNOWLEDGE',
    epistemic_level: 'OBSERVED',
    confidence: 0.9,
    sample_size: 3,
    evidence: [],
    status: 'CONFIRMED',
    created_at: '2026-11-10T00:00:00Z',
    updated_at: '2026-11-12T00:00:00Z',
  };

  const quantitativeWeeklyReviewMemory: LearnerMemoryResponseDTO = {
    id: '56565656-5656-5656-5656-565656565656',
    memory_key: 'weekly_review:0195a3b2-3333-7000-8000-000000000003:2026-11-15',
    value: {
      period_end: '2026-11-15',
      completed_minutes: 164,
      adherence_rate_pct: 100.0,
    },
    category: 'BEHAVIOR',
    epistemic_level: 'OBSERVED',
    confidence: 0.95,
    sample_size: 4,
    evidence: [],
    status: 'CONFIRMED',
    created_at: '2026-11-15T00:00:00Z',
    updated_at: '2026-11-15T00:00:00Z',
  };

  const weeklyReviewMemory: LearnerMemoryResponseDTO = {
    id: '55555555-5555-5555-5555-555555555555',
    memory_key: 'weekly_review:0195a3b2-2222-7000-8000-000000000002:2026-01-07',
    value: {
      summary: 'Duy trì đều 5 phiên Pomodoro mỗi sáng và hoàn thành đúng hạn 85% nhiệm vụ.',
      bottleneck: 'Các task vào tối thứ Tư thường bị kéo dài quá 45 phút.',
      action_recommendations: [
        'Chia nhỏ task lý thuyết buổi tối xuống 25 phút',
        'Đặt mốc kiểm chứng vào cuối tuần',
      ],
      source_workflow: 'WEEKLY_REVIEW',
    },
    category: 'BEHAVIOR',
    epistemic_level: 'OBSERVED',
    confidence: 0.85,
    sample_size: 5,
    evidence: [],
    status: 'PENDING',
    created_at: '2026-01-07T00:00:00Z',
    updated_at: '2026-01-07T00:00:00Z',
  };

  let mockProfileService: {
    profile: ReturnType<typeof signal<ProfileResponseDTO | null>>;
    profileLoading: ReturnType<typeof signal<boolean>>;
    profileSaving: ReturnType<typeof signal<boolean>>;
    learnerMemory: ReturnType<typeof signal<readonly LearnerMemoryResponseDTO[]>>;
    memoryLoading: ReturnType<typeof signal<boolean>>;
    memoryError: ReturnType<typeof signal<string | null>>;
    srlProfile: ReturnType<typeof computed<LearnerSrlProfileDTO | null>>;
    isSrlColdStart: ReturnType<typeof computed<boolean>>;
    loadProfile: ReturnType<typeof vi.fn>;
    updateProfile: ReturnType<typeof vi.fn>;
    loadLearnerMemory: ReturnType<typeof vi.fn>;
    updateMemory: ReturnType<typeof vi.fn>;
    resetLearnerMemory: ReturnType<typeof vi.fn>;
  };

  let mockMessageService: { add: ReturnType<typeof vi.fn> };
  let mockConfirmationService: { confirm: ReturnType<typeof vi.fn> };

  beforeEach(async () => {
    const profileSignal = signal<ProfileResponseDTO | null>(mockProfile);
    const srlProfileComputed = computed<LearnerSrlProfileDTO | null>(
      () => profileSignal()?.srl_profile ?? null,
    );
    const isSrlColdStartComputed = computed<boolean>(
      () => srlProfileComputed()?.is_cold_start ?? true,
    );

    mockProfileService = {
      profile: profileSignal,
      profileLoading: signal(false),
      profileSaving: signal(false),
      learnerMemory: signal<readonly LearnerMemoryResponseDTO[]>([mockMemory]),
      memoryLoading: signal(false),
      memoryError: signal(null),
      srlProfile: srlProfileComputed,
      isSrlColdStart: isSrlColdStartComputed,
      loadProfile: vi.fn().mockResolvedValue(undefined),
      updateProfile: vi.fn().mockResolvedValue(mockProfile),
      loadLearnerMemory: vi.fn().mockResolvedValue(undefined),
      updateMemory: vi.fn().mockResolvedValue(undefined),
      resetLearnerMemory: vi.fn().mockResolvedValue(undefined),
    };

    mockMessageService = { add: vi.fn() };
    mockConfirmationService = { confirm: vi.fn() };

    await TestBed.configureTestingModule({
      imports: [ProfilePageComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: ProfileService, useValue: mockProfileService },
        { provide: MessageService, useValue: mockMessageService },
        { provide: ConfirmationService, useValue: mockConfirmationService },
      ],
    }).compileComponents();

    fixture = TestBed.createComponent(ProfilePageComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('khởi tạo thành công ProfilePageComponent', () => {
    expect(component).toBeTruthy();
    expect(component.userInitials()).toBe('MH');
  });

  it('tải profile và điền sẵn vào form khi khởi động', () => {
    expect(mockProfileService.loadProfile).toHaveBeenCalled();
    expect(component.profileForm.get('full_name')?.value).toBe('Minh Hoàng');
    expect(component.profileForm.get('timezone')?.value).toBe('Asia/Ho_Chi_Minh');
  });

  it('lọc danh sách Learner Memory đúng theo enum PREFERENCE và BEHAVIOR', () => {
    mockProfileService.learnerMemory.set([
      goalClarificationMemory,
      proveModeMemory,
      weeklyReviewMemory,
    ]);
    fixture.detectChanges();

    expect(component.filteredMemories().length).toBe(3);

    const el: HTMLElement = fixture.nativeElement;
    const preferenceFilterBtn = el.querySelector<HTMLButtonElement>(
      '[data-testid="memory-filter-preference"]',
    );
    const behaviorFilterBtn = el.querySelector<HTMLButtonElement>(
      '[data-testid="memory-filter-behavior"]',
    );
    expect(preferenceFilterBtn).toBeTruthy();
    expect(behaviorFilterBtn).toBeTruthy();

    preferenceFilterBtn?.click();
    fixture.detectChanges();
    expect(component.selectedCategory()).toBe('PREFERENCE');
    expect(component.filteredMemories().map((item) => item.id)).toEqual([
      goalClarificationMemory.id,
    ]);

    behaviorFilterBtn?.click();
    fixture.detectChanges();
    expect(component.selectedCategory()).toBe('BEHAVIOR');
    expect(component.filteredMemories().map((item) => item.id)).toEqual([
      weeklyReviewMemory.id,
    ]);

    component.selectedCategory.set('INTERACTION');
    expect(component.filteredMemories().length).toBe(0);
  });

  it('hiển thị tiếng Việt thân thiện cho thẻ GOAL_CLARIFICATION, PROVE_MODE và WEEKLY_REVIEW mà không có JSON hay thông tin kỹ thuật', () => {
    mockProfileService.learnerMemory.set([
      goalClarificationMemory,
      proveModeMemory,
      weeklyReviewMemory,
      mockMemory,
    ]);
    fixture.detectChanges();

    const el: HTMLElement = fixture.nativeElement;
    const memorySection = el.querySelector<HTMLElement>('#learner-memory');
    const memorySectionText = memorySection?.textContent ?? '';
    expect(el.querySelector('[data-testid="memory-technical-details"]')).toBeNull();
    expect(el.querySelector('[data-testid="memory-raw-json"]')).toBeNull();
    expect(memorySectionText).not.toContain('{');
    expect(memorySectionText).not.toContain('"source_workflow"');
    expect(memorySectionText).not.toContain('Mã khóa:');

    const cards = Array.from(el.querySelectorAll<HTMLElement>('[data-testid="memory-card"]'));
    expect(cards.length).toBe(4);

    // 1. GOAL_CLARIFICATION card
    const goalCard = cards[0];
    expect(goalCard.querySelector('[data-testid="memory-card-title"]')?.textContent?.trim()).toBe(
      'Phong cách học ưa thích',
    );
    expect(goalCard.querySelector('[data-testid="memory-category-badge"]')?.textContent?.trim()).toBe(
      'Sở thích học tập',
    );
    expect(goalCard.querySelector('[data-testid="memory-epistemic-badge"]')?.textContent?.trim()).toBe(
      'Bạn khai báo',
    );
    expect(goalCard.querySelector('[data-testid="memory-status-badge"]')?.textContent?.trim()).toContain(
      'Đã xác nhận',
    );
    expect(goalCard.querySelector('[data-testid="memory-goal-summary"]')?.textContent).toContain(
      'Ưu tiên học qua dự án thực hành ngắn và sơ đồ tư duy',
    );
    expect(goalCard.querySelector('[data-testid="memory-goal-question"]')?.textContent).toContain(
      'Bạn tiếp thu kiến thức mới tốt nhất theo cách nào?',
    );
    expect(goalCard.querySelector('[data-testid="memory-card-footer-meta"]')?.textContent).toContain(
      'Quan sát 1 lần',
    );
    expect(goalCard.querySelector('[data-testid="memory-updated-at"]')?.textContent).toContain(
      'Cập nhật 02/01/2026',
    );
    const goalBodyText = goalCard.querySelector('[data-testid="memory-card-body"]')?.textContent ?? '';
    expect(goalBodyText).not.toContain('"source_workflow"');
    expect(goalBodyText).not.toContain('GOAL_CLARIFICATION');

    // 2. PROVE_MODE milestone-level card
    const proveCard = cards[1];
    expect(proveCard.querySelector('[data-testid="memory-card-title"]')?.textContent?.trim()).toBe(
      'Kiểm chứng cột mốc: FastAPI Async & Dependency Injection',
    );
    expect(proveCard.querySelector('[data-testid="memory-epistemic-badge"]')?.textContent?.trim()).toBe(
      'Hệ thống quan sát',
    );
    const proveMetrics = proveCard.querySelector('[data-testid="memory-prove-metrics"]')?.textContent ?? '';
    expect(proveMetrics).toContain('Điểm: 68/100');
    expect(proveMetrics).toContain('Tự tin: 80%');
    expect(proveMetrics).toContain('Độ lệch: +0.12');
    const proveConcepts = proveCard.querySelector('[data-testid="memory-prove-concepts"]')?.textContent ?? '';
    expect(proveConcepts).toContain('Py Collections Comprehensions');
    expect(proveConcepts).toContain('AsyncIO Event Loop');
    expect(proveConcepts).toContain('REST API JWT RBAC');
    expect(proveConcepts).toContain('CI/CD K8s CLI');
    expect(proveConcepts).toContain('Depends');
    const correctiveBox =
      proveCard.querySelector('[data-testid="memory-prove-corrective-action"]')?.textContent ?? '';
    expect(correctiveBox).toContain('Gợi ý hành động');
    expect(correctiveBox).toContain('Viết thêm 2 ví dụ thực hành về async generator dependency.');
    expect(proveCard.querySelector('[data-testid="memory-technical-details"]')).toBeNull();
    expect(proveCard.textContent).not.toContain('"calibration_error"');

    // 3. WEEKLY_REVIEW narrative card
    const weeklyCard = cards[2];
    expect(weeklyCard.querySelector('[data-testid="memory-card-title"]')?.textContent?.trim()).toBe(
      'Đánh giá tiến độ tuần',
    );
    expect(weeklyCard.querySelector('[data-testid="memory-weekly-strengths"]')?.textContent).toContain(
      'Duy trì đều 5 phiên Pomodoro mỗi sáng',
    );
    expect(weeklyCard.querySelector('[data-testid="memory-weekly-bottleneck"]')?.textContent).toContain(
      'Các task vào tối thứ Tư thường bị kéo dài quá 45 phút.',
    );
    const recommendationsText =
      weeklyCard.querySelector('[data-testid="memory-weekly-recommendations"]')?.textContent ?? '';
    expect(recommendationsText).toContain('Chia nhỏ task lý thuyết buổi tối xuống 25 phút');
    expect(recommendationsText).toContain('Đặt mốc kiểm chứng vào cuối tuần');
    expect(weeklyCard.textContent).not.toContain('"action_recommendations"');

    // 4. Generic fallback card
    const genericCard = cards[3];
    expect(genericCard.querySelector('[data-testid="memory-card-title"]')?.textContent?.trim()).toBe(
      'Thời lượng phiên học phù hợp',
    );
    const genericRowsText = genericCard.querySelector('[data-testid="memory-generic-rows"]')?.textContent ?? '';
    expect(genericRowsText).toContain('Thời lượng phiên tối ưu');
    expect(genericRowsText).toContain('45 phút');
    expect(genericCard.textContent).not.toContain('{');
  });

  it('hiển thị thẻ kiến thức concept-level prove_mode với thanh tiến trình làm chủ, tự tin và cảnh báo tự tin quá mức', () => {
    const overconfidentConceptMemory: LearnerMemoryResponseDTO = {
      ...conceptMasteryMemory,
      id: '46464646-4646-4646-4646-464646464646',
      memory_key: 'prove_mode:b_tree_composite_index',
      value: {
        confidence: 0.85,
        concept_key: 'b_tree_composite_index',
        mastery_score: 0.45,
      },
      updated_at: '',
    };

    mockProfileService.learnerMemory.set([
      conceptMasteryMemory,
      overconfidentConceptMemory,
    ]);
    fixture.detectChanges();

    const el: HTMLElement = fixture.nativeElement;
    const cards = Array.from(el.querySelectorAll<HTMLElement>('[data-testid="memory-card"]'));
    expect(cards.length).toBe(2);

    // Mastered concept: asyncio_event_loop (90% mastery, 85% confidence)
    const asyncioCard = cards[0];
    expect(asyncioCard.querySelector('[data-testid="memory-card-title"]')?.textContent?.trim()).toBe(
      'Kiến thức: AsyncIO Event Loop',
    );
    expect(asyncioCard.querySelector('[data-testid="memory-concept-status"]')?.textContent).toContain(
      'Thành thạo',
    );
    expect(asyncioCard.querySelector('[data-testid="memory-concept-mastery"]')?.textContent).toContain(
      'Mức độ làm chủ',
    );
    expect(asyncioCard.querySelector('[data-testid="memory-concept-mastery"]')?.textContent).toContain(
      '90%',
    );
    expect(asyncioCard.querySelector('[data-testid="memory-concept-confidence"]')?.textContent).toContain(
      'Độ tự tin',
    );
    expect(asyncioCard.querySelector('[data-testid="memory-concept-confidence"]')?.textContent).toContain(
      '85%',
    );
    expect(asyncioCard.querySelector('[data-testid="memory-concept-overconfidence"]')).toBeNull();
    expect(asyncioCard.querySelector('[data-testid="memory-updated-at"]')?.textContent).toContain(
      'Cập nhật 12/11/2026',
    );

    // Needs work + overconfident concept: b_tree_composite_index (45% mastery, 85% confidence -> +40%)
    const btreeCard = cards[1];
    expect(btreeCard.querySelector('[data-testid="memory-card-title"]')?.textContent?.trim()).toBe(
      'Kiến thức: B-Tree Composite Index',
    );
    expect(btreeCard.querySelector('[data-testid="memory-concept-status"]')?.textContent).toContain(
      'Cần củng cố',
    );
    expect(btreeCard.querySelector('[data-testid="memory-concept-overconfidence"]')?.textContent).toContain(
      '+40%',
    );
    expect(btreeCard.querySelector('[data-testid="memory-updated-at"]')).toBeNull();
    expect(el.querySelector('[data-testid="memory-technical-details"]')).toBeNull();
    expect(el.querySelector('#learner-memory')?.textContent ?? '').not.toContain('{');
  });

  it('hiển thị thẻ weekly_review chỉ có số liệu định lượng mà không bị trống và hỗ trợ quantitative_summary', () => {
    const nestedQuantWeeklyMemory: LearnerMemoryResponseDTO = {
      ...weeklyReviewMemory,
      id: '57575757-5757-5757-5757-575757575757',
      memory_key: 'weekly_review:0195a3b2-4444-7000-8000-000000000004:2026-11-22',
      value: {
        summary: 'Hoàn thành ổn định cả tuần.',
        quantitative_summary: {
          period_end: '2026-11-22',
          completed_minutes: 95,
          adherence_rate_pct: 88.5,
        },
        source_workflow: 'WEEKLY_REVIEW',
      },
    };

    mockProfileService.learnerMemory.set([
      quantitativeWeeklyReviewMemory,
      nestedQuantWeeklyMemory,
    ]);
    fixture.detectChanges();

    const el: HTMLElement = fixture.nativeElement;
    const cards = Array.from(el.querySelectorAll<HTMLElement>('[data-testid="memory-card"]'));
    expect(cards.length).toBe(2);

    // Quantitative-only weekly_review card
    const quantCard = cards[0];
    expect(quantCard.querySelector('[data-testid="memory-card-title"]')?.textContent?.trim()).toBe(
      'Đánh giá tiến độ tuần',
    );
    expect(quantCard.querySelector('[data-testid="memory-weekly-period"]')?.textContent).toContain(
      '15/11/2026',
    );
    expect(quantCard.querySelector('[data-testid="memory-weekly-duration"]')?.textContent).toContain(
      '2g 44p (164 phút)',
    );
    expect(quantCard.querySelector('[data-testid="memory-weekly-adherence"]')?.textContent).toContain(
      '100%',
    );
    expect(quantCard.querySelector('[data-testid="memory-card-body"]')?.textContent?.trim().length).toBeGreaterThan(
      0,
    );

    // Nested quantitative_summary + narrative weekly_review card
    const nestedCard = cards[1];
    expect(nestedCard.querySelector('[data-testid="memory-weekly-period"]')?.textContent).toContain(
      '22/11/2026',
    );
    expect(nestedCard.querySelector('[data-testid="memory-weekly-duration"]')?.textContent).toContain(
      '1g 35p (95 phút)',
    );
    expect(nestedCard.querySelector('[data-testid="memory-weekly-adherence"]')?.textContent).toContain(
      '88.5%',
    );
    expect(nestedCard.querySelector('[data-testid="memory-weekly-strengths"]')?.textContent).toContain(
      'Hoàn thành ổn định cả tuần.',
    );
    expect(el.querySelector('[data-testid="memory-technical-details"]')).toBeNull();
    expect(el.querySelector('#learner-memory')?.textContent ?? '').not.toContain('{');
  });

  it('thu gọn văn bản dài bằng line-clamp-3 và chuyển đổi Xem thêm / Thu gọn đúng trạng thái', () => {
    const longSummary =
      'Người học duy trì tốc độ học tập rất ổn định vào khung giờ sáng sớm từ 6h00 đến 8h00, ưu tiên thực hành bài tập thực tế kết hợp viết ghi chú tổng kết ngay sau mỗi phiên Pomodoro để củng cố trí nhớ dài hạn và hạn chế tình trạng quên kiến thức nền tảng khi bước sang các chủ đề nâng cao phức tạp hơn.';
    const longMemory: LearnerMemoryResponseDTO = {
      ...goalClarificationMemory,
      id: '88888888-8888-8888-8888-888888888888',
      value: {
        ...goalClarificationMemory.value,
        summary: longSummary,
      },
    };

    mockProfileService.learnerMemory.set([longMemory, goalClarificationMemory]);
    fixture.detectChanges();

    const el: HTMLElement = fixture.nativeElement;
    const cards = Array.from(el.querySelectorAll<HTMLElement>('[data-testid="memory-card"]'));
    expect(cards.length).toBe(2);

    const longCard = cards[0];
    const shortCard = cards[1];
    expect(shortCard.querySelector('[data-testid="memory-expand-btn"]')).toBeNull();

    const summaryParagraph = longCard.querySelector<HTMLElement>('[data-testid="memory-goal-summary"]');
    const expandBtn = longCard.querySelector<HTMLButtonElement>('[data-testid="memory-expand-btn"]');
    expect(summaryParagraph?.classList.contains('line-clamp-3')).toBe(true);
    expect(expandBtn?.textContent).toContain('Xem thêm');
    expect(expandBtn?.getAttribute('aria-expanded')).toBe('false');
    expect(component.isExpanded(longMemory.id)).toBe(false);

    expandBtn?.click();
    fixture.detectChanges();

    expect(component.isExpanded(longMemory.id)).toBe(true);
    expect(summaryParagraph?.classList.contains('line-clamp-3')).toBe(false);
    expect(expandBtn?.textContent).toContain('Thu gọn');
    expect(expandBtn?.getAttribute('aria-expanded')).toBe('true');

    expandBtn?.click();
    fixture.detectChanges();

    expect(component.isExpanded(longMemory.id)).toBe(false);
    expect(summaryParagraph?.classList.contains('line-clamp-3')).toBe(true);
    expect(expandBtn?.textContent).toContain('Xem thêm');
    expect(expandBtn?.getAttribute('aria-expanded')).toBe('false');
  });

  it('ẩn hoặc hiện nút Xác nhận và Không chính xác đúng theo status và epistemic_level', () => {
    const confirmedInferredMemory: LearnerMemoryResponseDTO = {
      ...mockMemory,
      id: '66666666-6666-6666-6666-666666666666',
      epistemic_level: 'INFERRED',
      status: 'CONFIRMED',
    };
    const rejectedInferredMemory: LearnerMemoryResponseDTO = {
      ...mockMemory,
      id: '77777777-7777-7777-7777-777777777777',
      epistemic_level: 'INFERRED',
      status: 'REJECTED',
    };

    mockProfileService.learnerMemory.set([
      goalClarificationMemory, // EXPLICIT + CONFIRMED
      proveModeMemory, // OBSERVED + PENDING
      confirmedInferredMemory, // INFERRED + CONFIRMED
      rejectedInferredMemory, // INFERRED + REJECTED
    ]);
    fixture.detectChanges();

    const el: HTMLElement = fixture.nativeElement;
    const cards = Array.from(el.querySelectorAll<HTMLElement>('[data-testid="memory-card"]'));

    // EXPLICIT + CONFIRMED: hide Confirm, show Reject
    expect(cards[0].querySelector('[data-testid="memory-confirm-btn"]')).toBeNull();
    expect(cards[0].querySelector('[data-testid="memory-reject-btn"]')?.textContent).toContain(
      'Không chính xác',
    );

    // OBSERVED + PENDING: show both Confirm and Reject
    expect(cards[1].querySelector('[data-testid="memory-confirm-btn"]')?.textContent).toContain(
      'Xác nhận',
    );
    expect(cards[1].querySelector('[data-testid="memory-reject-btn"]')?.textContent).toContain(
      'Không chính xác',
    );

    // INFERRED + CONFIRMED: hide Confirm, show Reject
    expect(cards[2].querySelector('[data-testid="memory-confirm-btn"]')).toBeNull();
    expect(cards[2].querySelector('[data-testid="memory-reject-btn"]')).toBeTruthy();

    // INFERRED + REJECTED: show Confirm, hide Reject
    expect(cards[3].querySelector('[data-testid="memory-confirm-btn"]')).toBeTruthy();
    expect(cards[3].querySelector('[data-testid="memory-reject-btn"]')).toBeNull();
    expect(cards[3].querySelector('[data-testid="memory-status-badge"]')?.textContent).toContain(
      'Đã từ chối',
    );
    expect(cards[3].querySelector('[data-testid="memory-epistemic-badge"]')?.textContent?.trim()).toBe(
      'AI suy luận',
    );
  });

  it('gọi onSaveProfile cập nhật hồ sơ khi form hợp lệ', async () => {
    component.profileForm.patchValue({
      full_name: 'Hoàng Minh',
      timezone: 'Asia/Tokyo',
    });
    component.profileForm.markAsDirty();

    await component.onSaveProfile();

    expect(mockProfileService.updateProfile).toHaveBeenCalledWith({
      full_name: 'Hoàng Minh',
      timezone: 'Asia/Tokyo',
    });
    expect(mockMessageService.add).toHaveBeenCalledWith(
      expect.objectContaining({ severity: 'success' })
    );
  });

  it('gọi onConfirmMemory và hiển thị thông báo thành công', async () => {
    await component.onConfirmMemory(mockMemory.id);

    expect(mockProfileService.updateMemory).toHaveBeenCalledWith(mockMemory.id, {
      action: 'confirm',
      value: null,
    });
    expect(mockMessageService.add).toHaveBeenCalledWith(
      expect.objectContaining({ severity: 'success' })
    );
  });

  it('gọi onRejectMemory và hiển thị thông báo info', async () => {
    await component.onRejectMemory(mockMemory.id);

    expect(mockProfileService.updateMemory).toHaveBeenCalledWith(mockMemory.id, {
      action: 'reject',
      value: null,
    });
    expect(mockMessageService.add).toHaveBeenCalledWith(
      expect.objectContaining({ severity: 'info' })
    );
  });

  it('mở hộp thoại xác nhận khi bấm onRequestReset', () => {
    component.onRequestReset();
    expect(mockConfirmationService.confirm).toHaveBeenCalledWith(
      expect.objectContaining({
        header: 'Xác nhận Đặt lại Cold Start',
      })
    );
  });

  it('hiển thị banner chưa đủ dữ liệu và không hiển thị số liệu giả lập khi is_cold_start = true', () => {
    const el: HTMLElement = fixture.nativeElement;
    const banner = el.querySelector('[data-testid="srl-insufficient-data-banner"]');
    const badge = el.querySelector('[data-testid="srl-state-badge"]');
    const optimalFocus = el.querySelector('[data-testid="srl-optimal-focus"]');
    const estimationBias = el.querySelector('[data-testid="srl-estimation-bias"]');
    const peakSlots = el.querySelector('[data-testid="srl-peak-slots"]');

    expect(banner).toBeTruthy();
    expect(banner?.textContent).toContain('Chưa đủ dữ liệu học tập (1/3 phiên hoàn thành)');
    expect(badge?.textContent).toContain('SRL: Chưa đủ dữ liệu');
    expect(optimalFocus?.textContent?.trim()).toBe('—');
    expect(estimationBias?.textContent?.trim()).toBe('—');
    expect(peakSlots?.textContent?.trim()).toBe('—');

    const fullText = el.textContent ?? '';
    expect(fullText).not.toContain('Sequential Deep Work');
    expect(fullText).not.toContain('1.05x');
    expect(fullText).not.toContain('45 phút / phiên');
  });

  it('hiển thị các chỉ số SRL thật từ backend khi is_cold_start = false', () => {
    mockProfileService.profile.set({
      ...mockProfile,
      srl_profile: adaptiveSrl,
    });
    fixture.detectChanges();

    const el: HTMLElement = fixture.nativeElement;
    const banner = el.querySelector('[data-testid="srl-insufficient-data-banner"]');
    const badge = el.querySelector('[data-testid="srl-state-badge"]');
    const optimalFocus = el.querySelector('[data-testid="srl-optimal-focus"]');
    const estimationBias = el.querySelector('[data-testid="srl-estimation-bias"]');
    const peakSlots = el.querySelector('[data-testid="srl-peak-slots"]');

    expect(banner).toBeNull();
    expect(badge?.textContent).toContain('SRL: Đang thích ứng');
    expect(optimalFocus?.textContent).toContain('32');
    expect(optimalFocus?.textContent).toContain('phút / phiên');
    expect(estimationBias?.textContent?.trim()).toBe('1.18x');
    expect(peakSlots?.textContent?.trim()).toBe('Buổi sáng, Buổi tối');
  });

  it('triển khai HasPendingChanges dựa trên profileForm.dirty và reset về clean sau khi lưu', async () => {
    expect(component.hasPendingChanges()).toBe(false);

    component.profileForm.patchValue({ full_name: 'Tên Mới' });
    component.profileForm.markAsDirty();
    expect(component.hasPendingChanges()).toBe(true);

    await component.onSaveProfile();
    expect(component.hasPendingChanges()).toBe(false);
  });
});
