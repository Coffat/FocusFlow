import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  computed,
  effect,
  inject,
  input,
  output,
  signal,
} from '@angular/core';
import { CommonModule, DecimalPipe } from '@angular/common';
import { Subscription } from 'rxjs';
import {
  LucideAngularModule,
  LUCIDE_ICONS,
  LucideIconProvider,
  X,
  Sparkles,
  CheckCircle2,
  AlertTriangle,
  RefreshCw,
  Send,
  BookOpen,
  ShieldCheck,
  CalendarPlus,
} from 'lucide-angular';
import { AppConfirmService } from '@core/services/app-confirm.service';
import { AppToastService } from '@core/services/app-toast.service';
import { AlertBannerComponent } from '@shared/ui/alert-banner/alert-banner.component';
import {
  ProveModeService,
  LatestMilestoneProofResponseDTO,
  MilestoneProofResponseDTO,
} from '../../../data/prove-mode.service';
import {
  PROVE_MIN_ANSWER_CHARS,
  ProveBannerState,
  ProveQuestionFeedback,
  RevisionSlotView,
  describeProveBlock,
  formatLocalDateTime,
  isRetakeLocked,
  mistakeLabel,
  roleLabel,
  toRevisionSlotView,
} from '../../../utils/prove-mode.presenter';

interface ParsedProofQuestion {
  readonly id: string;
  readonly prompt: string;
  readonly topic?: string;
}

interface ParsedAnswerEvidence {
  readonly question_id: string;
  readonly evidence: string;
  readonly is_addressed: boolean;
}

interface ProofResultView {
  readonly id: string;
  readonly milestone_id: string;
  readonly status: string;
  readonly score: number;
  readonly confidence: number;
  readonly corrective_action: string | null;
  readonly is_verified: boolean;
  readonly calibration_error: number | null;
  readonly answer_evidence: readonly ParsedAnswerEvidence[];
  readonly question_feedback: readonly ProveQuestionFeedback[];
  readonly mistake_summary: readonly string[];
  readonly next_attempt_allowed_at: string | null;
  readonly remediation_available: boolean;
  readonly attempt_no: number;
}

type RevisionState = 'none' | 'proposing' | 'proposed' | 'applying' | 'applied';

type ProvePhase = 'loading' | 'idle' | 'generating' | 'answering' | 'submitting' | 'result';
type RetryAction = 'loadLatest' | 'generate' | 'submit' | null;

@Component({
  selector: 'app-prove-mode-dialog',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [CommonModule, DecimalPipe, LucideAngularModule, AlertBannerComponent],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        X,
        Sparkles,
        CheckCircle2,
        AlertTriangle,
        RefreshCw,
        Send,
        BookOpen,
        ShieldCheck,
        CalendarPlus,
      }),
    },
  ],
  templateUrl: './prove-mode-dialog.component.html',
})
export class ProveModeDialogComponent {
  private readonly proveModeService = inject(ProveModeService);
  private readonly destroyRef = inject(DestroyRef);
  private readonly appConfirm = inject(AppConfirmService);
  private readonly appToast = inject(AppToastService);

  readonly open = input<boolean>(false);
  readonly milestoneId = input<string | null>(null);
  readonly milestoneTitle = input<string>('');
  /** Needed to propose a remedial REVISION block into this roadmap's schedule. */
  readonly roadmapId = input<string | null>(null);

  readonly minAnswerChars = PROVE_MIN_ANSWER_CHARS;

  readonly closeModal = output<void>();
  readonly proofSubmitted = output<MilestoneProofResponseDTO>();

  readonly phase = signal<ProvePhase>('idle');
  readonly proofId = signal<string | null>(null);
  readonly questions = signal<readonly ParsedProofQuestion[]>([]);
  readonly answersByQuestionId = signal<Record<string, string>>({});
  readonly confidencePercent = signal<number>(70);
  readonly result = signal<ProofResultView | null>(null);
  readonly noticeBanner = signal<ProveBannerState | null>(null);
  readonly lastFailedAction = signal<RetryAction>(null);
  readonly revisionState = signal<RevisionState>('none');
  readonly revisionSlot = signal<RevisionSlotView | null>(null);
  /** Wall-clock "now" refreshed every 30 s; lock state is derived from absolute timestamps. */
  private readonly nowMs = signal<number>(Date.now());
  readonly retakeLocked = computed<boolean>(() =>
    isRetakeLocked(this.result()?.next_attempt_allowed_at, this.nowMs())
  );

  readonly hasAnyAnswer = computed<boolean>(() => {
    const map = this.answersByQuestionId();
    return Object.values(map).some((v) => v.trim().length > 0);
  });

  private activeSub?: Subscription;

  constructor() {
    const clock = setInterval(() => this.nowMs.set(Date.now()), 30_000);
    this.destroyRef.onDestroy(() => {
      clearInterval(clock);
      this.cancelActiveRequest();
    });

    effect(() => {
      const isOpen = this.open();
      const mId = this.milestoneId();
      if (isOpen && mId) {
        this.loadLatestProof(mId);
      } else if (!isOpen) {
        this.cancelActiveRequest();
      }
    });
  }

  async onClose(): Promise<void> {
    if (this.phase() === 'answering' && this.hasAnyAnswer()) {
      const confirmed = await this.appConfirm.confirmDiscardUnsaved(
        'Bài kiểm tra đang làm dở sẽ không được lưu nếu bạn đóng ngay bây giờ.'
      );
      if (!confirmed) {
        return;
      }
    }
    this.cancelActiveRequest();
    this.closeModal.emit();
  }

  onAnswerChange(questionId: string, event: Event): void {
    const value = (event.target as HTMLTextAreaElement).value;
    this.answersByQuestionId.update((prev) => ({
      ...prev,
      [questionId]: value,
    }));
  }

  onConfidenceChange(event: Event): void {
    const raw = Number((event.target as HTMLInputElement).value);
    const clamped = Number.isFinite(raw) ? Math.max(0, Math.min(100, raw)) : 70;
    this.confidencePercent.set(clamped);
  }

  onRetry(): void {
    const action = this.lastFailedAction();
    const mId = this.milestoneId();
    if (!mId) {
      return;
    }
    if (action === 'loadLatest') {
      this.loadLatestProof(mId);
    } else if (action === 'generate') {
      this.onGenerateQuestions();
    } else if (action === 'submit') {
      this.onSubmitAnswers();
    }
  }

  onGenerateQuestions(): void {
    const mId = this.milestoneId();
    if (!mId) {
      return;
    }

    this.cancelActiveRequest();
    this.noticeBanner.set(null);
    this.lastFailedAction.set(null);
    this.phase.set('generating');

    this.activeSub = this.proveModeService.generateProof(mId).subscribe({
      next: (res) => {
        const parsed = this.parseQuestions(res.questions);
        if (parsed.length === 0) {
          this.phase.set('idle');
          this.noticeBanner.set({
            severity: 'error',
            title: 'Không thể tải bài kiểm tra',
            message: 'Máy chủ không trả về câu hỏi hợp lệ. Vui lòng thử lại.',
          });
          this.lastFailedAction.set('generate');
          return;
        }
        this.proofId.set(res.proof_id);
        this.questions.set(parsed);
        this.answersByQuestionId.set({});
        this.confidencePercent.set(70);
        this.result.set(null);
        this.phase.set('answering');
      },
      error: (err: unknown) => {
        this.phase.set(this.result() ? 'result' : 'idle');
        const { code, details } = this.extractErrorPayload(err);
        const blocked = describeProveBlock(code, details);
        if (blocked) {
          // Business guardrail (incomplete tasks / cooldown / already proven): not a system error.
          this.noticeBanner.set(blocked);
          this.lastFailedAction.set(null);
          return;
        }
        this.noticeBanner.set({
          severity: 'error',
          title: 'Không thể tải bài kiểm tra',
          message: 'Không thể tạo bộ câu hỏi kiểm tra kiến thức lúc này. Vui lòng thử lại sau.',
        });
        this.lastFailedAction.set('generate');
      },
    });
  }

  onSubmitAnswers(): void {
    const mId = this.milestoneId();
    const pId = this.proofId();
    if (!mId || !pId || !this.hasAnyAnswer()) {
      return;
    }

    this.cancelActiveRequest();
    this.noticeBanner.set(null);
    this.lastFailedAction.set(null);
    this.phase.set('submitting');

    const answersMap = this.answersByQuestionId();
    const answers = this.questions().map((q) => ({
      question_id: q.id,
      answer: (answersMap[q.id] ?? '').trim(),
    }));
    const confidence = Math.round(this.confidencePercent()) / 100;

    this.activeSub = this.proveModeService
      .submitProof(mId, pId, { answers, confidence })
      .subscribe({
        next: (res) => {
          this.result.set({
            id: res.id,
            milestone_id: res.milestone_id,
            status: res.status,
            score: res.score,
            confidence: res.confidence,
            corrective_action: res.corrective_action,
            is_verified: res.is_verified,
            calibration_error: res.calibration_error ?? null,
            answer_evidence: this.parseAnswerEvidence(res.answer_evidence),
            question_feedback: res.question_feedback ?? [],
            mistake_summary: res.mistake_summary ?? [],
            next_attempt_allowed_at: res.next_attempt_allowed_at ?? null,
            remediation_available: res.remediation_available ?? false,
            attempt_no: res.attempt_no ?? 1,
          });
          this.revisionState.set('none');
          this.revisionSlot.set(null);
          this.phase.set('result');
          if (res.status === 'PASSED') {
            this.appToast.success(
              'Kiểm tra kiến thức đạt chuẩn',
              `Bạn đạt ${res.score}/100 điểm và đã mở khóa xác thực cho chặng này.`
            );
          } else {
            this.appToast.info(
              'Đã hoàn thành chấm điểm kiểm tra kiến thức',
              `Điểm của bạn là ${res.score}/100. Hãy xem gợi ý ôn tập chi tiết bên dưới.`
            );
          }
          this.proofSubmitted.emit(res);
        },
        error: (err: unknown) => {
          const { status, code, detail } = this.extractErrorPayload(err);
          if (status === 409 || code === 'PROOF_ALREADY_GRADED') {
            this.loadLatestProof(mId);
            return;
          }
          this.phase.set('answering');
          if (status === 503 || code === 'AI_GRADING_UNAVAILABLE') {
            this.noticeBanner.set({
              severity: 'error',
              title: 'Không thể tải bài kiểm tra',
              message:
                detail ??
                'Hệ thống chấm điểm AI tạm thời gián đoạn. Câu trả lời của bạn vẫn được giữ nguyên, vui lòng bấm thử chấm lại.',
            });
          } else if (status === 429 || code === 'QUOTA_EXHAUSTED') {
            this.noticeBanner.set({
              severity: 'warn',
              title: 'Đã hết lượt AI trong tháng',
              message:
                detail ??
                'Bạn đã hết hạn mức lượt gọi AI trong tháng. Câu trả lời của bạn vẫn được giữ nguyên.',
            });
          } else {
            this.noticeBanner.set({
              severity: 'error',
              title: 'Không thể tải bài kiểm tra',
              message:
                detail ??
                'Không thể nộp bài kiểm tra kiến thức. Câu trả lời của bạn vẫn được giữ nguyên, vui lòng bấm thử chấm lại.',
            });
          }
          this.lastFailedAction.set('submit');
        },
      });
  }

  isAnswerTooShort(questionId: string): boolean {
    const value = (this.answersByQuestionId()[questionId] ?? '').trim();
    return value.length > 0 && value.length < PROVE_MIN_ANSWER_CHARS;
  }

  mistakeText(code: string | null | undefined): string {
    return mistakeLabel(code);
  }

  roleText(role: string | null | undefined): string {
    return roleLabel(role);
  }

  formatTime(iso: string | null | undefined): string {
    return formatLocalDateTime(iso);
  }

  onProposeRevision(): void {
    const roadmapId = this.roadmapId();
    const proof = this.result();
    if (!roadmapId || !proof) {
      return;
    }
    this.cancelActiveRequest();
    this.noticeBanner.set(null);
    this.revisionState.set('proposing');
    this.activeSub = this.proveModeService.proposeRevision(roadmapId, proof.id).subscribe({
      next: (proposal) => {
        const slot = toRevisionSlotView(proposal);
        this.revisionSlot.set(slot);
        this.revisionState.set(slot ? 'proposed' : 'none');
      },
      error: (err: unknown) => {
        const { detail } = this.extractErrorPayload(err);
        this.revisionState.set('none');
        this.noticeBanner.set({
          severity: 'error',
          title: 'Không thể tải bài kiểm tra',
          message: detail ?? 'Không thể đề xuất buổi ôn tập lúc này. Vui lòng thử lại.',
        });
      },
    });
  }

  onApplyRevision(): void {
    const roadmapId = this.roadmapId();
    const slot = this.revisionSlot();
    if (!roadmapId || !slot) {
      return;
    }
    this.cancelActiveRequest();
    this.noticeBanner.set(null);
    this.revisionState.set('applying');
    this.activeSub = this.proveModeService.applyRevision(roadmapId, slot.proposalId).subscribe({
      next: () => {
        this.revisionState.set('applied');
        this.appToast.success(
          'Đã thêm buổi ôn tập',
          `${slot.title} lúc ${formatLocalDateTime(slot.startIso)}.`
        );
      },
      error: (err: unknown) => {
        const { detail } = this.extractErrorPayload(err);
        this.revisionState.set('none');
        this.revisionSlot.set(null);
        this.noticeBanner.set({
          severity: 'error',
          title: 'Không thể tải bài kiểm tra',
          message:
            detail ?? 'Không thể thêm buổi ôn vào lịch. Hãy đề xuất lại khung giờ khác.',
        });
      },
    });
  }

  private loadLatestProof(milestoneId: string): void {
    this.cancelActiveRequest();
    this.noticeBanner.set(null);
    this.lastFailedAction.set(null);
    this.phase.set('loading');

    this.activeSub = this.proveModeService.getLatestProof(milestoneId).subscribe({
      next: (latest) => {
        this.applyLatestProofState(latest);
      },
      error: () => {
        this.phase.set('idle');
        this.noticeBanner.set({
          severity: 'error',
          title: 'Không thể tải bài kiểm tra',
          message:
            'Không thể tải lịch sử kiểm tra kiến thức của chặng học này. Vui lòng thử lại.',
        });
        this.lastFailedAction.set('loadLatest');
      },
    });
  }

  private applyLatestProofState(latest: LatestMilestoneProofResponseDTO | null): void {
    if (!latest) {
      this.proofId.set(null);
      this.questions.set([]);
      this.answersByQuestionId.set({});
      this.result.set(null);
      this.phase.set('idle');
      return;
    }

    if (latest.status === 'READY' && latest.score == null) {
      const parsed = this.parseQuestions(latest.questions);
      this.proofId.set(latest.id);
      this.questions.set(parsed);
      this.answersByQuestionId.set({});
      this.confidencePercent.set(
        latest.confidence != null ? Math.round(latest.confidence * 100) : 70
      );
      this.result.set(null);
      this.phase.set(parsed.length > 0 ? 'answering' : 'idle');
      return;
    }

    this.proofId.set(latest.id);
    this.questions.set(this.parseQuestions(latest.questions));
    this.result.set({
      id: latest.id,
      milestone_id: latest.milestone_id,
      status: latest.status,
      score: latest.score ?? 0,
      confidence: latest.confidence ?? 0,
      corrective_action: latest.corrective_action ?? null,
      is_verified: latest.is_verified,
      calibration_error: latest.calibration_error ?? null,
      answer_evidence: this.parseAnswerEvidence(latest.answer_evidence),
      question_feedback: latest.question_feedback ?? [],
      mistake_summary: latest.mistake_summary ?? [],
      next_attempt_allowed_at: latest.next_attempt_allowed_at ?? null,
      remediation_available: latest.remediation_available ?? false,
      attempt_no: latest.attempt_no ?? 1,
    });
    this.phase.set('result');
  }

  private parseQuestions(
    raw: readonly Record<string, unknown>[] | undefined
  ): readonly ParsedProofQuestion[] {
    if (!Array.isArray(raw)) {
      return [];
    }
    return raw
      .map((item, idx) => {
        const id = typeof item['id'] === 'string' && item['id'].trim() ? item['id'] : `q${idx + 1}`;
        const promptRaw = item['prompt'] ?? item['question'] ?? item['text'];
        const prompt = typeof promptRaw === 'string' ? promptRaw.trim() : '';
        const topic = typeof item['topic'] === 'string' ? item['topic'] : undefined;
        return { id, prompt, topic };
      })
      .filter((q) => q.prompt.length > 0);
  }

  private parseAnswerEvidence(
    raw: readonly Record<string, unknown>[] | undefined
  ): readonly ParsedAnswerEvidence[] {
    if (!Array.isArray(raw)) {
      return [];
    }
    return raw.map((item, idx) => ({
      question_id:
        typeof item['question_id'] === 'string' && item['question_id'].trim()
          ? item['question_id']
          : `q${idx + 1}`,
      evidence:
        typeof item['evidence'] === 'string'
          ? item['evidence']
          : typeof item['feedback'] === 'string'
            ? item['feedback']
            : 'Đã ghi nhận câu trả lời.',
      is_addressed: Boolean(item['is_addressed']),
    }));
  }

  private extractErrorPayload(err: unknown): {
    status?: number;
    code?: string;
    detail?: string;
    details?: { retry_at?: string | null; incomplete_task_titles?: readonly string[] };
  } {
    if (typeof err !== 'object' || err === null) {
      return {};
    }
    const status =
      'status' in err && typeof (err as { status?: unknown }).status === 'number'
        ? (err as { status: number }).status
        : undefined;
    const body = 'error' in err ? (err as { error?: unknown }).error : undefined;
    if (typeof body !== 'object' || body === null) {
      return { status };
    }
    const code =
      'code' in body && typeof (body as { code?: unknown }).code === 'string'
        ? (body as { code: string }).code
        : undefined;
    const detail =
      'detail' in body && typeof (body as { detail?: unknown }).detail === 'string'
        ? (body as { detail: string }).detail
        : undefined;
    const rawDetails = 'details' in body ? (body as { details?: unknown }).details : undefined;
    const details =
      typeof rawDetails === 'object' && rawDetails !== null
        ? (rawDetails as { retry_at?: string | null; incomplete_task_titles?: readonly string[] })
        : undefined;
    return { status, code, detail, details };
  }

  private cancelActiveRequest(): void {
    this.activeSub?.unsubscribe();
    this.activeSub = undefined;
  }
}
