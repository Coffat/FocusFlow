import {
  ChangeDetectionStrategy,
  Component,
  input,
  output,
} from '@angular/core';
import { RouterLink } from '@angular/router';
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
      'Xây dựng dịch vụ Python với FastAPI, Asyncpg, Taskiq và triển khai Docker theo kiến trúc sạch.',
    categoryTag: 'Backend',
    weeksCount: 12,
    tasksCount: 84,
    knowledgeLevel: 'INTERMEDIATE',
    hoursPerWeek: 12,
    tags: ['Backend', 'Python', 'Docker'],
  },
  {
    id: 'aws-solutions-architect',
    title: 'AWS Solutions Architect',
    subtitle:
      'Thiết kế hệ thống trên AWS với VPC, IAM, ECS Fargate, S3 và RDS có tính sẵn sàng cao.',
    categoryTag: 'Cloud',
    weeksCount: 8,
    tasksCount: 56,
    knowledgeLevel: 'BEGINNER',
    hoursPerWeek: 8,
    tags: ['Cloud', 'DevOps', 'AWS'],
  },
  {
    id: 'ielts-academic-75',
    title: 'IELTS Academic Band 7.5',
    subtitle:
      'Luyện Writing Task 2 và Speaking Part 3 theo từng chặng ngắn với bài kiểm tra định kỳ.',
    categoryTag: 'Học thuật',
    weeksCount: 10,
    tasksCount: 70,
    knowledgeLevel: 'INTERMEDIATE',
    hoursPerWeek: 10,
    tags: ['IELTS', 'Writing', 'Speaking'],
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
  imports: [RouterLink, LucideAngularModule],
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
  readonly showPreview = input<boolean>(true);
  readonly templatesLinkRoute = input<string | null>(null);
  readonly templatesLinkLabel = input<string>('Xem kho lộ trình mẫu');
  readonly ctaLabel = input<string>('Tạo lộ trình mới');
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
