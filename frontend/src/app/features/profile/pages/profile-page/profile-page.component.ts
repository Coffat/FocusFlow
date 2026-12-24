import {
  Component,
  ChangeDetectionStrategy,
  ElementRef,
  inject,
  linkedSignal,
  signal,
  computed,
  OnInit,
  viewChildren,
} from '@angular/core';
import { CommonModule, DatePipe, DecimalPipe } from '@angular/common';
import { FormBuilder, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import {
  LucideAngularModule,
  LUCIDE_ICONS,
  LucideIconProvider,
  User,
  Check,
  ChevronDown,
  Lock,
  Shield,
  RotateCcw,
  Sparkles,
  Clock,
  Brain,
  Compass,
  Filter,
  CheckCircle2,
  AlertTriangle,
  Layers,
  ArrowRight,
} from 'lucide-angular';
import { ConfirmationService } from 'primeng/api';
import { AppToastService } from '@core/services/app-toast.service';
import { HasPendingChanges } from '@core/guards/pending-changes.guard';
import { ProfileService } from '../../data/profile.service';
import type { LearnerMemoryResponseDTO } from '../../models/profile.model';
import { PageHeaderComponent } from '@shared/ui/page-header/page-header.component';

interface TimezoneOption {
  value: string;
  label: string;
  offset: string;
}

type ProfileTab = 'personal' | 'learning' | 'memory' | 'reset';

const MEMORY_TITLES: Readonly<Record<string, string>> = {
  'preference:learning_style': 'Cách học bạn ưu tiên',
  'preference:desired_depth': 'Mức độ chuyên sâu mong muốn',
  'constraint:learning_pace': 'Nhịp học và thời gian có thể dành',
  'background:prior_knowledge': 'Kiến thức đã có',
  'background:practical_experience': 'Kinh nghiệm thực hành',
  prove_mode: 'Kết quả kiểm chứng cột mốc',
  weekly_review: 'Ghi nhận từ tổng kết tuần',
  monthly_review: 'Ghi nhận từ đánh giá tháng',
  session_capacity: 'Thời lượng phiên học phù hợp',
};

const MEMORY_ORIGINS: Readonly<Record<string, string>> = {
  EXPLICIT: 'Bạn cung cấp',
  OBSERVED: 'Từ hoạt động học',
  INFERRED: 'Nhận định của AI',
};

const MEMORY_CATEGORY_ALIASES: Readonly<Record<string, string>> = {
  PREFERENCE: 'PROFILE',
  BEHAVIOR: 'BEHAVIORAL',
};

@Component({
  selector: 'app-profile-page',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    CommonModule,
    ReactiveFormsModule,
    DatePipe,
    DecimalPipe,
    LucideAngularModule,
    PageHeaderComponent,
  ],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        User,
        Check,
        ChevronDown,
        Lock,
        Shield,
        RotateCcw,
        Sparkles,
        Clock,
        Brain,
        Compass,
        Filter,
        CheckCircle2,
        AlertTriangle,
        Layers,
        ArrowRight,
      }),
    },
  ],
  templateUrl: './profile-page.component.html',
})
export class ProfilePageComponent implements OnInit, HasPendingChanges {
  readonly profileService = inject(ProfileService);
  private readonly fb = inject(FormBuilder);
  private readonly appToast = inject(AppToastService);
  private readonly confirmationService = inject(ConfirmationService, { optional: true });

  readonly profile = this.profileService.profile;
  readonly srlProfile = this.profileService.srlProfile;
  protected readonly profileTabs: readonly { id: ProfileTab; panelId: string; label: string }[] = [
    { id: 'personal', panelId: 'profile-panel-personal', label: 'Thông tin cá nhân & múi giờ' },
    { id: 'learning', panelId: 'profile-panel-learning', label: 'Thói quen học tập' },
    { id: 'memory', panelId: 'learner-memory', label: 'Ghi nhớ thói quen học' },
    { id: 'reset', panelId: 'danger-reset', label: 'Đặt lại dữ liệu thói quen' },
  ];
  protected readonly activeTab = signal<ProfileTab>('personal');
  private readonly tabButtons = viewChildren<ElementRef<HTMLButtonElement>>('profileTabButton');
  readonly isSrlColdStart = this.profileService.isSrlColdStart;
  readonly selectedCategory = signal<string>('ALL');

  readonly peakProductivityLabel = computed<string>(() => {
    const slots = this.srlProfile()?.peak_productivity_slots ?? [];
    if (slots.length === 0) {
      return 'Chưa xác định';
    }
    const slotLabels: Record<string, string> = {
      MORNING: 'Buổi sáng',
      AFTERNOON: 'Buổi chiều',
      EVENING: 'Buổi tối',
      NIGHT: 'Đêm khuya',
    };
    return slots.map((slot) => slotLabels[slot.toUpperCase()] ?? slot).join(', ');
  });

  readonly timezoneOptions: TimezoneOption[] = [
    { value: 'Asia/Ho_Chi_Minh', label: 'Asia/Ho_Chi_Minh (Việt Nam)', offset: 'GMT+07:00' },
    { value: 'Asia/Bangkok', label: 'Asia/Bangkok (Thái Lan)', offset: 'GMT+07:00' },
    { value: 'Asia/Singapore', label: 'Asia/Singapore', offset: 'GMT+08:00' },
    { value: 'Asia/Tokyo', label: 'Asia/Tokyo (Nhật Bản)', offset: 'GMT+09:00' },
    { value: 'Asia/Seoul', label: 'Asia/Seoul (Hàn Quốc)', offset: 'GMT+09:00' },
    { value: 'Asia/Shanghai', label: 'Asia/Shanghai (Trung Quốc)', offset: 'GMT+08:00' },
    { value: 'Asia/Hong_Kong', label: 'Asia/Hong_Kong', offset: 'GMT+08:00' },
    { value: 'Europe/London', label: 'Europe/London (Anh Quốc)', offset: 'GMT+00:00' },
    { value: 'Europe/Paris', label: 'Europe/Paris (Pháp)', offset: 'GMT+01:00' },
    { value: 'Europe/Berlin', label: 'Europe/Berlin (Đức)', offset: 'GMT+01:00' },
    { value: 'America/New_York', label: 'America/New_York (Miền Đông Mỹ)', offset: 'GMT-05:00' },
    { value: 'America/Chicago', label: 'America/Chicago (Miền Trung Mỹ)', offset: 'GMT-06:00' },
    { value: 'America/Los_Angeles', label: 'America/Los_Angeles (Thái Bình Dương)', offset: 'GMT-08:00' },
    { value: 'Australia/Sydney', label: 'Australia/Sydney (Úc)', offset: 'GMT+10:00' },
    { value: 'UTC', label: 'UTC (Giờ phối hợp quốc tế)', offset: 'GMT+00:00' },
  ];

  readonly memoryCategories = [
    { id: 'ALL', label: 'Tất cả' },
    { id: 'PROFILE', label: 'Hồ sơ' },
    { id: 'BEHAVIORAL', label: 'Hành vi' },
    { id: 'KNOWLEDGE', label: 'Kiến thức' },
    { id: 'INTERACTION', label: 'Tương tác' },
  ];

  readonly userInitials = computed<string>(() => {
    const name = this.profile()?.full_name?.trim() || '';
    if (!name) return 'FF';
    const parts = name.split(/\s+/);
    if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
    return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
  });

  readonly filteredMemories = computed<readonly LearnerMemoryResponseDTO[]>(() => {
    const list = this.profileService.learnerMemory();
    const cat = this.selectedCategory();
    if (cat === 'ALL') return list;
    return list.filter((item) => this.memoryCategory(item.category) === cat);
  });

  protected readonly memoryPageSize = 4;
  protected readonly memoryPage = linkedSignal({ source: this.selectedCategory, computation: () => 0 });
  protected readonly memoryLastPage = computed(() =>
    Math.floor(Math.max(0, this.filteredMemories().length - 1) / this.memoryPageSize),
  );
  protected readonly currentMemoryPage = computed(() => Math.min(this.memoryPage(), this.memoryLastPage()));
  protected readonly memoryOffset = computed(() => this.currentMemoryPage() * this.memoryPageSize);
  protected readonly visibleMemories = computed(() =>
    this.filteredMemories().slice(this.memoryOffset(), this.memoryOffset() + this.memoryPageSize),
  );

  profileForm: FormGroup = this.fb.group({
    full_name: ['', [Validators.required, Validators.minLength(2), Validators.maxLength(100)]],
    timezone: ['Asia/Ho_Chi_Minh', [Validators.required]],
  });

  async ngOnInit(): Promise<void> {
    await this.profileService.loadProfile();
    const current = this.profile();
    if (current) {
      this.profileForm.patchValue({
        full_name: current.full_name,
        timezone: current.timezone || 'Asia/Ho_Chi_Minh',
      });
      this.profileForm.markAsPristine();
    }
    void this.profileService.loadLearnerMemory();
  }

  protected onTabKeydown(event: KeyboardEvent, index: number): void {
    const count = this.profileTabs.length;
    let nextIndex: number;

    switch (event.key) {
      case 'ArrowDown':
        nextIndex = (index + 1) % count;
        break;
      case 'ArrowUp':
        nextIndex = (index + count - 1) % count;
        break;
      case 'Home':
        nextIndex = 0;
        break;
      case 'End':
        nextIndex = count - 1;
        break;
      default:
        return;
    }

    event.preventDefault();
    this.activeTab.set(this.profileTabs[nextIndex].id);
    this.tabButtons()[nextIndex]?.nativeElement.focus({ preventScroll: true });
  }

  hasPendingChanges(): boolean {
    return this.profileForm.dirty;
  }

  async onSaveProfile(): Promise<void> {
    if (this.profileForm.invalid) return;
    const { full_name, timezone } = this.profileForm.value;
    try {
      await this.profileService.updateProfile({
        full_name: full_name.trim(),
        timezone,
      });
      this.profileForm.markAsPristine();
      this.appToast.success(
        'Cập nhật thành công',
        'Thông tin hồ sơ và múi giờ đã được lưu trữ an toàn.',
        { life: 4000 },
      );
    } catch {
      this.appToast.error(
        'Lỗi cập nhật',
        'Không thể lưu hồ sơ. Vui lòng kiểm tra lại thông tin và kết nối.',
        { life: 5000 },
      );
    }
  }

  reloadMemory(): void {
    void this.profileService.loadLearnerMemory();
  }

  async onConfirmMemory(id: string): Promise<void> {
    try {
      await this.profileService.updateMemory(id, { action: 'confirm', value: null });
      this.appToast.success(
        'Đã xác nhận',
        'Nhận định học tập đã được xác nhận chính thức.',
        { life: 3000 },
      );
    } catch {
      this.appToast.error('Lỗi', 'Không thể xác nhận nhận định học tập.', { life: 4000 });
    }
  }

  async onRejectMemory(id: string): Promise<void> {
    try {
      await this.profileService.updateMemory(id, { action: 'reject', value: null });
      this.appToast.info(
        'Đã từ chối',
        'Nhận định này sẽ không được dùng để sắp xếp lịch học.',
        { life: 3000 },
      );
    } catch {
      this.appToast.error('Lỗi', 'Không thể từ chối nhận định học tập.', { life: 4000 });
    }
  }

  onRequestReset(): void {
    const runReset = (): void => {
      void this.executeReset();
    };

    if (this.confirmationService) {
      this.confirmationService.confirm({
        message: 'Bạn có chắc chắn muốn đặt lại hồ sơ về trạng thái ban đầu? Toàn bộ ghi nhớ thói quen và mức độ nắm vững kiến thức sẽ bị xóa bỏ.',
        header: 'Xác nhận đặt lại hồ sơ',
        acceptLabel: 'Xác nhận xóa',
        rejectLabel: 'Hủy',
        acceptButtonStyleClass: 'p-button-danger',
        accept: runReset,
      });
      return;
    }

    runReset();
  }

  private async executeReset(): Promise<void> {
    try {
      await this.profileService.resetLearnerMemory();
      this.appToast.success(
        'Đã hoàn tất',
        'Hồ sơ học tập đã được đưa về trạng thái ban đầu.',
        { life: 4000 },
      );
    } catch {
      this.appToast.error('Lỗi', 'Không thể đặt lại hồ sơ.', { life: 4000 });
    }
  }

  protected memoryTitle(key: string): string {
    const base = key.split(':goal:')[0];
    const prefix = base.split(':')[0];
    if (Object.hasOwn(MEMORY_TITLES, base)) return MEMORY_TITLES[base];
    if (Object.hasOwn(MEMORY_TITLES, prefix)) return MEMORY_TITLES[prefix];
    return 'Ghi nhận thói quen học';
  }

  private memoryCategory(category: string): string {
    const normalized = category.toUpperCase();
    return Object.hasOwn(MEMORY_CATEGORY_ALIASES, normalized)
      ? MEMORY_CATEGORY_ALIASES[normalized]
      : normalized;
  }

  protected memoryCategoryLabel(category: string): string {
    const id = this.memoryCategory(category);
    return this.memoryCategories.find((item) => item.id === id)?.label ?? 'Ghi nhận học tập';
  }

  protected memoryOrigin(level: string): string {
    return Object.hasOwn(MEMORY_ORIGINS, level) ? MEMORY_ORIGINS[level] : 'Nguồn chưa xác định';
  }

  protected memorySummary(value: unknown): string {
    if (typeof value === 'string') return value.trim();
    if (value === null || typeof value !== 'object') return '';
    if ('summary' in value && typeof value.summary === 'string') return value.summary.trim();
    if ('capacity_minutes' in value && typeof value.capacity_minutes === 'number') {
      return `${value.capacity_minutes} phút mỗi phiên`;
    }
    return '';
  }

  protected formatValue(value: unknown): string {
    if (value === null || value === undefined) return 'Chưa có dữ liệu chi tiết';
    if (typeof value === 'object') {
      try {
        return JSON.stringify(value, null, 2);
      } catch {
        return String(value);
      }
    }
    return String(value);
  }
}
