import { ComponentFixture, DeferBlockBehavior, DeferBlockState, TestBed } from '@angular/core/testing';
import { provideRouter, Router } from '@angular/router';
import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { HowItWorksComponent } from './how-it-works.component';
import { AuthService, DefaultHomeRoute } from '../../core/services/auth.service';
import { AmbientAudioService } from '../workspace/data/ambient-audio.service';

describe('HowItWorksComponent', () => {
  let component: HowItWorksComponent;
  let fixture: ComponentFixture<HowItWorksComponent>;
  let router: Router;
  let ambientAudioService: AmbientAudioService;

  const mockIsAuthenticated = signal<boolean>(false);
  const mockAuthService = {
    isAuthenticated: mockIsAuthenticated,
    defaultHomeRoute: signal<DefaultHomeRoute>('/dashboard'),
  };

  beforeEach(async () => {
    mockIsAuthenticated.set(false);

    await TestBed.configureTestingModule({
      imports: [HowItWorksComponent],
      deferBlockBehavior: DeferBlockBehavior.Manual,
      providers: [
        provideRouter([]),
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: AuthService, useValue: mockAuthService },
      ],
    }).compileComponents();

    router = TestBed.inject(Router);
    ambientAudioService = TestBed.inject(AmbientAudioService);
    fixture = TestBed.createComponent(HowItWorksComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
    for (const block of await fixture.getDeferBlocks()) {
      await block.render(DeferBlockState.Complete);
    }
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('should create and render all 5 core sections', () => {
    expect(component).toBeTruthy();
    const el = fixture.nativeElement as HTMLElement;

    // Section 1: Hero & Key Highlights Strip
    expect(el.querySelector('h1')?.textContent?.replace(/\s+/g, ' ').trim())
      .toBe('Cách FocusFlow Kiến Tạo Lộ Trình & Bảo Toàn Nhịp Độ Tự Học Chuyên Sâu');
    expect(el.textContent).toContain('6 bước khép kín');
    expect(el.textContent).toContain('3 lớp rà soát');
    expect(el.textContent).toContain('Không tốn lượt AI');

    // Section 2: 4-Step Learning Journey
    expect(el.textContent).toContain('4 bước từ mục tiêu đến kết quả thực tế');
    expect(el.textContent).toContain('Hiểu đúng trình độ & bám sát tài liệu của bạn');
    expect(el.textContent).toContain('Xếp lịch thông minh & kiểm tra tự động');
    expect(el.textContent).toContain('Tập trung sâu & đúc kết sau buổi học');
    expect(el.textContent).toContain('Kiểm chứng hiểu thật & thích ứng khi bận');

    // Section 3: Practical Comparison Table
    expect(el.textContent).toContain('FocusFlow vs. Tự học rời rạc');
    expect(el.textContent).toContain('1. Thứ tự bài học');

    // Section 4: Focus Space & Natural Ambient Sounds
    expect(el.textContent).toContain('Không gian học tập tĩnh lặng với 5 khung cảnh & 5 âm thanh nền.');
    expect(el.textContent).toContain('Trộn 5 âm thanh nền tự nhiên');

    // Section 5: Quick-Start CTA
    expect(el.textContent).toContain('Xây dựng nhịp độ tự học vừa sức của riêng bạn');
    expect(el.textContent).toContain('IELTS 7.5 (12 tuần)');
  });

  it('should switch between the 3 core pillar tabs correctly', () => {
    expect(component.activeEntityTab()).toBe('roadmap');

    component.setEntityTab('schedule');
    fixture.detectChanges();
    expect(component.activeEntityTab()).toBe('schedule');
    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('Trụ cột 2 · Lịch học');

    component.setEntityTab('learner-model');
    fixture.detectChanges();
    expect(component.activeEntityTab()).toBe('learner-model');
    expect(el.textContent).toContain('Trụ cột 3 · Hồ sơ thói quen học tập');

    component.setEntityTab('roadmap');
    fixture.detectChanges();
    expect(component.activeEntityTab()).toBe('roadmap');
    expect(el.textContent).toContain('Trụ cột 1 · Lộ trình học');
  });

  it('should validate takeaway inputs according to reflection rules', () => {
    // 1. Initial valid input
    expect(component.takeawayValidation().valid).toBe(true);

    // 2. Empty input
    component.setTakeawayInput('');
    expect(component.takeawayValidation().valid).toBe(false);
    expect(component.takeawayValidation().lengthOk).toBe(false);

    // 3. Under 30 characters
    component.setTakeawayInput('Bài học hay ngắn');
    expect(component.takeawayValidation().valid).toBe(false);
    expect(component.takeawayValidation().lengthOk).toBe(false);
    expect(component.takeawayValidation().message).toContain('Cần tối thiểu 30 ký tự');

    // 4. >= 30 chars but < 6 distinct words (repetitive words)
    component.setTakeawayInput('học học học học học học học học học học học');
    expect(component.takeawayValidation().lengthOk).toBe(true);
    expect(component.takeawayValidation().distinctWordsOk).toBe(false);
    expect(component.takeawayValidation().message).toContain('Cần tối thiểu 6 từ khác nhau');

    // 5. Repetition threshold: 5 consecutive identical chars allowed, 6+ rejected
    component.setTakeawayInput('Học tập rất quan trọng aaaaa để nâng cao năng lực tự học');
    expect(component.takeawayValidation().noRepetitionOk).toBe(true);
    expect(component.takeawayValidation().valid).toBe(true);

    component.setTakeawayInput('Học tập rất quan trọng aaaaaa để nâng cao năng lực tự học');
    expect(component.takeawayValidation().noRepetitionOk).toBe(false);
    expect(component.takeawayValidation().valid).toBe(false);

    // 6. Valid takeaway
    component.setTakeawayInput('Đã nắm vững cách chia nhỏ lộ trình học và duy trì nhịp Pomodoro 45 phút mỗi tối.');
    expect(component.takeawayValidation().valid).toBe(true);
    expect(component.takeawayValidation().lengthOk).toBe(true);
    expect(component.takeawayValidation().distinctWordsOk).toBe(true);
    expect(component.takeawayValidation().noRepetitionOk).toBe(true);
    expect(component.takeawayValidation().message).toContain('Rất tốt! Ghi chú đạt chuẩn');
  });

  it('should interact with AmbientAudioService and clean up sounds on destroy', () => {
    const toggleSpy = vi.spyOn(ambientAudioService, 'toggleChannel');
    const stopAllSpy = vi.spyOn(ambientAudioService, 'stopAllSounds');

    component.toggleAudioChannel('rain');
    expect(toggleSpy).toHaveBeenCalledWith('rain');

    component.selectScene('rain');
    expect(component.selectedSceneId()).toBe('rain');

    component.toggleMasterAudio();

    // Destroy fixture to test cleanup in destroyRef
    fixture.destroy();
    expect(stopAllSpy).toHaveBeenCalled();
  });

  it('should navigate to sign-up when unauthenticated and roadmaps when authenticated', () => {
    const navigateSpy = vi.spyOn(router, 'navigate').mockResolvedValue(true);

    // Unauthenticated
    mockIsAuthenticated.set(false);
    component.setQuickGoal('Mastering Rust System Programming');
    component.startJourney();
    expect(navigateSpy).toHaveBeenCalledWith(['/sign-up'], {
      queryParams: { goal: 'Mastering Rust System Programming' },
    });

    // Authenticated
    mockIsAuthenticated.set(true);
    component.startJourney('IELTS 7.5 Preparation');
    expect(navigateSpy).toHaveBeenCalledWith(['/roadmaps'], {
      queryParams: { goal: 'IELTS 7.5 Preparation' },
    });
  });

  it('should support switching 3 adaptive strategies and schedule modes in stage previews', () => {
    component.setScheduleMode('B');
    expect(component.previewScheduleMode()).toBe('B');

    component.setAdaptiveStrategy('recovery');
    expect(component.previewAdaptiveStrategy()).toBe('recovery');

    component.setAdaptiveStrategy('stalled');
    expect(component.previewAdaptiveStrategy()).toBe('stalled');
  });
});
