import type { components } from '../../../core/api/schema';

type DominoShiftRoadmapResponse = components['schemas']['DominoShiftRoadmapResponse'];

/** Deadline overrun produced by a Domino Shift that the learner must act on (UC-22). */
export interface DominoDeadlineOverrun {
  roadmapId: string;
  roadmapTitle: string;
  projectedEndDate: string | null;
  targetDate: string | null;
  overrunDays: number;
  minutesAfterTarget: number;
}

/** View model derived purely from a Domino Shift response (no side effects). */
export interface DominoShiftOutcome {
  /** Short informational notes (e.g. protected blocks moved) suitable for a toast. */
  notes: string[];
  /** Present only when the shifted schedule ends after target_date. */
  overrun: DominoDeadlineOverrun | null;
}

export function formatIsoDateVi(isoDate: string | null | undefined): string {
  if (!isoDate) return '';
  const parts = isoDate.split('-');
  if (parts.length !== 3) return isoDate;
  return `${parts[2]}/${parts[1]}/${parts[0]}`;
}

export function buildDominoShiftOutcome(res: DominoShiftRoadmapResponse): DominoShiftOutcome {
  const summary = res.domino_shift_summary;
  if (!summary) return { notes: [], overrun: null };

  const notes: string[] = [];
  const protectedCount = summary.protected_blocks_shifted_count ?? 0;
  if (protectedCount > 0) {
    notes.push(
      `Có ${protectedCount} buổi học bảo vệ (protected) đã phải tịnh tiến do vùng tạm dừng hoặc ràng buộc tiên quyết.`,
    );
  }

  const overrun: DominoDeadlineOverrun | null = summary.deadline_exceeded
    ? {
        roadmapId: res.id,
        roadmapTitle: res.title ?? '',
        projectedEndDate: summary.projected_end_date ?? null,
        targetDate: res.target_date ?? null,
        overrunDays: summary.deadline_overrun_days ?? 0,
        minutesAfterTarget: summary.remaining_minutes_after_target ?? 0,
      }
    : null;

  return { notes, overrun };
}

export function describeDeadlineOverrun(overrun: DominoDeadlineOverrun): string {
  const projected = formatIsoDateVi(overrun.projectedEndDate) || 'sau hạn chót';
  const target = formatIsoDateVi(overrun.targetDate) || 'mục tiêu ban đầu';
  const hours = Math.round((overrun.minutesAfterTarget / 60) * 10) / 10;
  const workload =
    overrun.minutesAfterTarget > 0 ? ` Khoảng ${hours} giờ học đang nằm sau hạn chót.` : '';
  return (
    `Lịch mới dự kiến kết thúc ngày ${projected}, trễ ${overrun.overrunDays} ngày so với hạn chót ${target}.` +
    `${workload} Hạn chót vẫn được giữ nguyên — hãy chọn cách bù lại.`
  );
}
