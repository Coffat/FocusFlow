import {
  ChangeDetectionStrategy,
  Component,
  input,
  output,
} from '@angular/core';
import {
  ArrowRight,
  BookOpen,
  Calendar,
  CheckCircle2,
  Clock,
  Layers,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  Plus,
  SlidersHorizontal,
  Sparkles,
  Target,
} from 'lucide-angular';

export interface StarterTemplate {
  id: string;
  title: string;
  subtitle: string;
  categoryTag: string;
  weeksCount: number;
  tasksCount: number;
  knowledgeLevel?: 'BEGINNER' | 'INTERMEDIATE' | 'ADVANCED';
  hoursPerWeek?: number;
  tags: string[];
}

export interface HeroValuePillar {
  readonly id: string;
  readonly icon: string;
  readonly label: string;
}

export interface PreviewMilestone {
  readonly id: string;
  readonly stage: string;
  readonly title: string;
  readonly status: 'done' | 'active' | 'upcoming';
  readonly meta: string;
  readonly progress?: number;
}

export interface PreviewScheduleBlock {
  readonly id: string;
  readonly day: string;
  readonly time: string;
  readonly duration: string;
  readonly topic: string;
}

export const DEFAULT_STARTER_TEMPLATES: StarterTemplate[] = [
  {
    id: 'fastapi-microservices',
    title: 'FastAPI & Microservices',
    subtitle:
      'Chinh phục Ports & Adapters, Asyncpg, Taskiq và triển khai Docker theo chuẩn kiến trúc sạch.',
    categoryTag: 'Backend',
    weeksCount: 12,
    tasksCount: 84,
    knowledgeLevel: 'INTERMEDIATE',
    hoursPerWeek: 12,
    tags: ['Backend', 'Python', 'Hexagonal Architecture'],
  },
  {
    id: 'aws-solutions-architect',
    title: 'AWS Solutions Architect',
    subtitle:
      'Làm chủ VPC, IAM, ECS Fargate, S3, RDS và thiết kế hệ thống đám mây High Availability.',
    categoryTag: 'Cloud Arch',
    weeksCount: 8,
    tasksCount: 56,
    knowledgeLevel: 'BEGINNER',
    hoursPerWeek: 8,
    tags: ['Cloud Arch', 'DevOps', 'AWS'],
  },
  {
    id: 'ielts-academic-75',
    title: 'IELTS Academic Band 7.5',
    subtitle:
      'Rèn phản xạ Writing Task 2 và Speaking Part 3 theo chuẩn học thuật chuyên sâu và phương pháp Monastic.',
    categoryTag: 'Academic',
    weeksCount: 10,
    tasksCount: 70,
    knowledgeLevel: 'INTERMEDIATE',
    hoursPerWeek: 10,
    tags: ['Academic', 'IELTS', 'Writing & Speaking'],
  },
];

const HERO_VALUE_PILLARS: readonly HeroValuePillar[] = [
  { id: 'milestones', icon: 'layers', label: 'Chia cột mốc rõ ràng' },
  { id: 'schedule', icon: 'calendar', label: 'Xếp lịch khớp giờ rảnh' },
  { id: 'adaptive', icon: 'sliders-horizontal', label: 'Tự điều chỉnh khi trễ' },
];

const PREVIEW_MILESTONES: readonly PreviewMilestone[] = [
  {
    id: 'milestone-1',
    stage: 'Chặng 1',
    title: 'Nền tảng & Khung kiến thức cốt lõi',
    status: 'done',
    meta: '4/4 bài',
    progress: 100,
  },
  {
    id: 'milestone-2',
    stage: 'Chặng 2',
    title: 'Thực hành chuyên sâu theo cột mốc',
    status: 'active',
    meta: '60%',
    progress: 60,
  },
  {
    id: 'milestone-3',
    stage: 'Chặng 3',
    title: 'Tổng hợp & Đánh giá độ thành thạo',
    status: 'upcoming',
    meta: 'Tuần 7–10',
  },
];

const PREVIEW_SCHEDULE_BLOCKS: readonly PreviewScheduleBlock[] = [
  {
    id: 'slot-mon',
    day: 'T2',
    time: '19:30',
    duration: '60p',
    topic: 'Phiên học trọng tâm',
  },
  {
    id: 'slot-wed',
    day: 'T4',
    time: '19:30',
    duration: '45p',
    topic: 'Luyện tập chủ động',
  },
  {
    id: 'slot-fri',
    day: 'T6',
    time: '20:00',
    duration: '60p',
    topic: 'Ôn tập & ghi chú chính',
  },
];

@Component({
  selector: 'app-blueprint-empty-state',
  standalone: true,
  imports: [LucideAngularModule],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        Sparkles,
        Plus,
        CheckCircle2,
        Clock,
        SlidersHorizontal,
        Calendar,
        BookOpen,
        ArrowRight,
        Layers,
        Target,
      }),
    },
  ],
  templateUrl: './blueprint-empty-state.component.html',
  styleUrl: './blueprint-empty-state.component.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class BlueprintEmptyStateComponent {
  readonly title = input<string>('Chưa có lộ trình học tập nào');
  readonly description = input<string>(
    'Hãy bắt đầu hành trình tự học hiệu quả bằng cách mô tả mục tiêu của bạn. FocusFlow sẽ chia nhỏ thành các cột mốc rõ ràng và sắp xếp thời khóa biểu tự động.'
  );
  readonly templates = input<StarterTemplate[]>(DEFAULT_STARTER_TEMPLATES);
  readonly showTemplates = input<boolean>(true);
  readonly ctaLabel = input<string>('Tạo lộ trình học tập');
  readonly ctaRoute = input<string>('/roadmaps/new');
  readonly shortcutKey = input<string | null>(null);

  readonly selectTemplate = output<StarterTemplate>();
  readonly createCustomRoadmap = output<void>();

  readonly valuePillars = HERO_VALUE_PILLARS;
  readonly previewMilestones = PREVIEW_MILESTONES;
  readonly previewScheduleBlocks = PREVIEW_SCHEDULE_BLOCKS;

  onSelectTemplate(tpl: StarterTemplate): void {
    this.selectTemplate.emit(tpl);
  }

  onCreateCustom(): void {
    this.createCustomRoadmap.emit();
  }
}
