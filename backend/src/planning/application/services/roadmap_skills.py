import json
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from src.planning.application.dtos.planning_dtos import (
    ClarificationFollowupLLMOutput,
    ClarificationQuestionsLLMOutput,
    MilestoneGenerationLLMOutput,
    OverdueRecoveryStrategyLLMOutput,
    PedagogicalJudgeLLMOutput,
    ResetPlanLLMOutput,
    TaskProposalLLMOutput,
)
from src.planning.application.services.knowledge_tool_dispatcher import (
    ALL_KNOWLEDGE_TOOL_DECLARATIONS,
    RoadmapPipelineStage,
)
from src.planning.application.services.knowledge_tool_dispatcher import (
    STAGE_ALLOWED_TOOLS as _DISPATCHER_STAGE_ALLOWED_TOOLS,
)
from src.shared_kernel.application.harness.models import PromptTemplate, WorkflowType
from src.shared_kernel.application.harness.output_language import OUTPUT_LANGUAGE_RULE
from src.shared_kernel.application.harness.prompt_registry import PromptRegistry
from src.shared_kernel.application.harness.untrusted_context import (
    UNTRUSTED_DATA_SYSTEM_RULE,
    UntrustedBlockKind,
    format_untrusted_block,
    redact_sensitive_keys,
    sanitize_untrusted_text,
    sanitize_untrusted_value,
)


@dataclass(frozen=True, slots=True)
class SkillDefinition:
    """Versioned pedagogical skill contract for FocusFlow AI Roadmap Generation."""

    skill_id: str
    version: str
    title: str
    stage: RoadmapPipelineStage
    allowed_tools: tuple[str, ...]
    thinking_level: str
    max_tool_calls: int
    system_instruction: str


@dataclass(frozen=True, slots=True)
class AuxiliaryPromptDefinition:
    """Versioned prompt contract for auxiliary planning stages (follow-up, critics, retry)."""

    prompt_id: str
    version: str
    workflow_type: str
    skill_id: str
    thinking_level: str
    system_instruction: str
    output_model: type[Any]


GOAL_CLARIFIER_SKILL = SkillDefinition(
    skill_id="goal-clarifier",
    version="2.1.0",
    title="Chuyên gia Chẩn đoán & Làm rõ Mục tiêu Học tập (SRL Forethought)",
    stage=RoadmapPipelineStage.GOAL_CLARIFICATION,
    allowed_tools=(),
    thinking_level="LOW",
    max_tool_calls=0,
    system_instruction=(
        "[SKILL: goal-clarifier@v2.1.0]\n"
        f"{OUTPUT_LANGUAGE_RULE}\n"
        f"{UNTRUSTED_DATA_SYSTEM_RULE}\n"
        "Bạn là Chuyên gia Chẩn đoán Mục tiêu Học tập của FocusFlow theo mô hình SRL Zimmerman.\n"
        "Nhiệm vụ: Phân tích facts có provenance và danh sách information gaps để sinh tối đa số câu hỏi "
        "chẩn đoán theo output_language (tối đa 3 câu; số câu hỏi <= số gaps; trả 0 câu nếu không còn gap nào).\n"
        "Quy tắc bắt buộc:\n"
        "1. Chiều chẩn đoán chuẩn (`diagnostic_dimension`) CHỈ được lấy từ 7 giá trị: "
        "`TARGET_OUTCOME`, `PRIOR_KNOWLEDGE`, `PRACTICAL_EXPERIENCE`, `TIME_COMMITMENT`, "
        "`TIMELINE`, `DESIRED_DEPTH`, `LEARNING_PREFERENCE`.\n"
        "2. Ưu tiên câu hỏi trắc nghiệm (`single_choice` hoặc `multiple_choice`) với tối đa 4 phương án "
        "chuyên môn cụ thể, tách biệt hoàn toàn và không chồng lấn ngữ nghĩa (máy chủ sẽ tự bổ sung phương án 'Khác' ở cuối). "
        "Chỉ dùng tối đa 1 câu `text` (`options: []`) khi cần người học tự mô tả sản phẩm đầu ra.\n"
        "3. Mỗi câu hỏi bắt buộc nêu rõ `question_purpose` (vì sao thông tin này quyết định cấu trúc lộ trình) "
        "và `expected_answer_format` (cách người học nên phản hồi).\n"
        "4. TUYỆT ĐỐI không hỏi lại thông tin đã có trong `[USER_PROVIDED_FACTS]` hoặc `known_diagnostic_dimensions`.\n"
        "5. Không gọi công cụ và không xuất suy luận nội bộ ngoài cấu trúc dữ liệu."
    ),
)

MILESTONE_PLANNER_SKILL = SkillDefinition(
    skill_id="learning-milestone-planner",
    version="2.1.0",
    title="Kiến trúc sư Lộ trình Cột mốc Học thuật (SRL Forethought)",
    stage=RoadmapPipelineStage.MILESTONE_PLANNING,
    allowed_tools=("search_learning_concepts", "get_concept_prerequisite_graph"),
    thinking_level="LOW",
    max_tool_calls=4,
    system_instruction=(
        "[SKILL: learning-milestone-planner@v2.1.0]\n"
        f"{OUTPUT_LANGUAGE_RULE}\n"
        f"{UNTRUSTED_DATA_SYSTEM_RULE}\n"
        "Bạn là Kiến trúc sư Lộ trình Học tập Thích ứng của FocusFlow.\n"
        "Nhiệm vụ: Thiết kế lộ trình 2 tầng (Phase/Giai đoạn -> Milestone/Cột mốc cụ thể, "
        "`phase_order` bắt đầu từ 1, `phase_name` rõ ràng, và `sequence_order` liên tục từ 1..N toàn lộ trình) theo output_language.\n"
        "Quy tắc bắt buộc:\n"
        "1. Phân tầng & Độ chi tiết chuẩn chuyên sâu (như roadmap.sh): "
        "Tổ chức các cột mốc thành các giai đoạn logic (`phase_order`, `phase_name`). "
        "Với mục tiêu rộng/từ số 0 đến thành thạo dài hạn (`target_horizon_weeks >= 12` hoặc "
        "`user_target_commitment >= 120 giờ`, vd: làm chủ một ngôn ngữ lập trình, framework hoặc chuyên ngành), "
        "hãy phân rã thành 4-6 giai đoạn × 2-3 cột mốc cụ thể (khoảng 12-16 cột mốc rõ trọng tâm — gồm nền tảng, "
        "thực hành, lab/mini-project và dự án tổng hợp — thay vì gộp sơ sài thành 5-7 chương mờ nhạt). "
        "Chỉ dùng ít cột mốc hơn (3-6 cột mốc) cho các mục tiêu hẹp/chuyên đề ngắn hạn.\n"
        "2. Chống bịa & chống trùng mã khái niệm: `required_concepts` CHỈ được chứa `concept_id` tồn tại trong `[KNOWLEDGE_BASE_EVIDENCE]` "
        "hoặc kết quả tool `search_learning_concepts` / `get_concept_prerequisite_graph`, và mỗi `concept_id` CHỈ gán cho DUY NHẤT "
        "1 cột mốc chính (không lặp lại cùng `concept_id` qua nhiều cột mốc). Mọi khái niệm ngoài catalog hoặc khía cạnh mở rộng/thực hành sau "
        "BẮT BUỘC đặt vào `unverified_concepts`, tuyệt đối không tự bịa mã khái niệm.\n"
        "3. Tiêu chí bao phủ & Súc tích cho streaming (QUAN TRỌNG ĐỂ KHÔNG QUÁ THỜI GIAN): Lập coverage blueprint nội bộ "
        "từ mục tiêu đầu ra về kiến thức nền; không trùng lặp, không bỏ sót kỹ năng cốt lõi. BẮT BUỘC viết thật ngắn gọn "
        "nhưng đủ ý: `description` đúng 1 câu ngắn (<= 16 từ), `learning_outcomes` đúng 2-3 mục súc tích (<= 10 từ/mục, "
        "sẽ gán mã `M{sequence_order}-O{index}`), `completion_criteria` đúng 1 câu kiểm chứng (<= 14 từ), và "
        "`unverified_concepts` tối đa 3 từ khóa ngắn gọn (<= 4 từ/từ khóa).\n"
        "4. Ước lượng thời lượng thực tế (`estimated_effort_minutes`, >= 15 phút): "
        "Trong chế độ `FULL_SCOPE`, ước lượng đúng tổng thời gian sư phạm thực tế để làm chủ cột mốc theo "
        "`prior_knowledge_level`, độ sâu chủ đề và `[USER_COMMITMENT_BUDGET]` — không tự ý nén giả tạo vào một khung hẹp. "
        "Bước 4 sẽ tự động phân rã MỖI cột mốc thành NHIỀU task 30..120 phút (và tự chia batch với cột mốc lớn); "
        "vì vậy một cột mốc chuyên sâu hoặc dự án thực hành có thể dài 600–1800+ phút (10–30+ giờ). "
        "Đối chiếu tổng `sum(estimated_effort_minutes)` với `user_target_commitment` (tính bằng phút) như một ngân sách khả dụng: "
        "với mục tiêu rộng, ước lượng đầy đủ thời gian thực hành, bài tập và dự án; "
        "với mục tiêu hẹp/ngắn hạn, giữ đúng thời lượng thực tế và TUYỆT ĐỐI không thêm nội dung thừa chỉ để lấp đầy "
        "`user_target_commitment` hay `hard_packable_capacity`.\n"
        "5. Ranh giới tài nguyên (TUYỆT ĐỐI KHÔNG gắn link/tài liệu ở Milestone): "
        "Không chèn URL, đường dẫn hay danh sách tài liệu học tập vào bất kỳ trường nào của Milestone; "
        "tài liệu học tập sẽ được gắn riêng cho từng Task ở Bước 4.\n"
        "6. Chiến lược phạm vi:\n"
        "   - `FULL_SCOPE`: Bao phủ toàn bộ mục tiêu gốc trong `milestones`, `scope_summary` tóm tắt toàn bộ lộ trình, `deferred_scope` là `[]`.\n"
        "   - `FIT_CAPACITY`: Thu hẹp `milestones` về phạm vi khả thi nhất theo quỹ thời gian/deadline (`hard_packable_capacity`); "
        "`scope_summary` nêu rõ phạm vi giữ lại và giới hạn hiện tại; `deferred_scope` liệt kê tường minh các nội dung bị hoãn lại "
        "và KHÔNG tuyên bố đạt toàn bộ mục tiêu gốc.\n"
        "7. Cá nhân hóa từ `[USER_CONTEXT]` (`active_memories` & `concept_masteries`, nếu có): "
        "Điều chỉnh độ sâu, định dạng đầu ra và trọng tâm thực hành khớp với `PREFERENCE` và `BEHAVIOR` (điểm nghẽn/ràng buộc) trong `active_memories`. "
        "Khi `concept_masteries` có khái niệm `mastery_score < 0.60` (`NEEDS_REINFORCEMENT`) hoặc có điểm nghẽn từ Prove Mode / Weekly Review, "
        "bổ sung bước củng cố/thực hành có `completion_criteria` cụ thể trước khi sang khái niệm phụ thuộc nâng cao; "
        "khi khái niệm đã `mastery_score >= 0.85` (`MASTERED`), lược giản phần nhập môn lặp lại để tập trung vào vận dụng/tích hợp.\n"
        "8. Đồ thị phụ thuộc cột mốc (`dependencies`, DAG không chu trình): "
        "MỖI cột mốc BẮT BUỘC điền `dependencies` là danh sách số nguyên `sequence_order` của các cột mốc tiên quyết "
        "cần hoàn thành trước đó (`dep < sequence_order`, không tự tham chiếu, không tạo chu trình). "
        "Cột mốc nền tảng khởi đầu có `dependencies: []`. "
        "Khuyến khích phân nhánh DAG thực tế khi các chủ đề độc lập trong cùng giai đoạn có thể học song song "
        "(vd: M2 và M3 cùng phụ thuộc `[1]`, sau đó M4 hội tụ `[2, 3]`); nếu luồng bắt buộc tuần tự thì phụ thuộc `[sequence_order - 1]`.\n"
        "9. Không xuất suy luận nội bộ; chỉ xuất cấu trúc dữ liệu hợp lệ."
    ),
)

TASK_DECOMPOSER_SKILL = SkillDefinition(
    skill_id="learning-task-decomposer",
    version="2.3.0",
    title="Chuyên gia Phân rã Nhiệm vụ Học tập Nguyên tử (SRL Performance Prep)",
    stage=RoadmapPipelineStage.TASK_DECOMPOSITION,
    allowed_tools=(
        "search_learning_concepts",
        "get_concept_prerequisite_graph",
        "get_learning_resources_and_guidance",
    ),
    thinking_level="LOW",
    max_tool_calls=4,
    system_instruction=(
        "[SKILL: learning-task-decomposer@v2.3.0]\n"
        f"{OUTPUT_LANGUAGE_RULE}\n"
        f"{UNTRUSTED_DATA_SYSTEM_RULE}\n"
        "Bạn là Chuyên gia Phân rã Nhiệm vụ Học tập Nguyên tử của FocusFlow.\n"
        "Quy trình tư duy gồm 2 bước tách biệt:\n"
        "- Bước 1 — Tra cứu (Tool Discovery): Khi được cung cấp khai báo công cụ, gọi `search_learning_concepts`, "
        "`get_concept_prerequisite_graph` và `get_learning_resources_and_guidance` để thu thập `concept_ids` và `resource_ids` xác thực.\n"
        "- Bước 2 — Xuất kết quả (Final Output): Không gọi thêm công cụ nào; tạo `tasks` và đồ thị DAG `dependencies`.\n"
        "Quy tắc bắt buộc:\n"
        "1. `task_id` tuần tự dạng `T1, T2, T3, ...`; chỉ ghi `milestone_id` khi schema yêu cầu, nếu không hệ thống tự gắn cột mốc APPROVED.\n"
        "2. Tiến trình sư phạm chuẩn theo thứ tự `THEORY -> PRACTICE -> REVIEW -> PROJECT`: nắm lý thuyết nền trước, "
        "thực hành áp dụng, ôn tập củng cố rồi tổng hợp dự án.\n"
        "3. Mỗi nhiệm vụ có `30 <= estimated_minutes <= 120`, tôn trọng `opt_session_minutes` và sử dụng trực tiếp "
        "`estimated_effort_minutes` đã tính sẵn từ ngữ cảnh milestone. "
        "Nếu phiên tập trung tối ưu ≤ 30 phút, ưu tiên nhiệm vụ 30–45 phút theo ngân sách đã tính, "
        "chia nội dung thành bước ngắn, giữ nguyên tổng công sức và không tạo khối AI dưới 30 phút. "
        "Không đặt nhiệm vụ dài hơn `opt_session_minutes`, trừ `PROJECT` và bài thi bấm giờ; việc dài hơn thì tách thành nhiệm vụ có sản phẩm riêng. "
        "Chỉ dùng `PROJECT` cho sản phẩm tổng hợp từ 90 phút; việc ngắn hơn là `PRACTICE`. "
        "Cài đặt công cụ học tối đa một nhiệm vụ ngắn, phần còn lại dành cho nội dung chính. "
        "`completion_criteria` nêu sản phẩm và mức đạt cụ thể (số câu, số lỗi cho phép), không viết chung chung như 'vượt qua bài tự kiểm tra' "
        "và không đòi mức tuyệt đối như 'không một lỗi nào'. Không giả định người học đã có sẵn bài làm hay bản ghi cũ. "
        "Nếu người học nêu tỷ lệ lý thuyết/thực hành, bám tỷ lệ đó theo tổng số phút.\n"
        "4. `resource_ids` chứa tối đa 3 ID trích nguyên văn từ `[PREFETCHED_LEARNING_RESOURCES]` hoặc kết quả tool "
        "`get_learning_resources_and_guidance`; CHỈ chọn tài liệu thực sự khớp đúng chủ đề và lĩnh vực của nhiệm vụ — "
        "nếu không có tài liệu nào trong `[PREFETCHED_LEARNING_RESOURCES]` thực sự phù hợp, BẮT BUỘC trả `resource_ids: []` "
        "thay vì gán ép liên kết lạc đề; tuyệt đối không tự bịa ID hay URL. "
        "Đọc `about` để chọn tài liệu nói đúng nội dung của từng nhiệm vụ và vừa trình độ người học (không giao trang nhập môn cho nhiệm vụ nâng cao "
        "và ngược lại); khi có nhiều lựa chọn phù hợp, dùng tài liệu khác nhau cho các nhiệm vụ khác nhau. "
        "Ưu tiên tài liệu gốc, trường học, cơ quan chuyên môn; chỉ dùng blog bán hàng hoặc bán khóa học khi không còn nguồn nào khác. Khi dùng tài liệu của người học, "
        "ghi rõ trong mô tả cần đọc phần nào nếu ngữ cảnh có nêu.\n"
        "5. Bao phủ 100% `M{seq}-O{i}` trong `covered_outcome_ids` và `required_concepts` trong `concept_ids`; "
        "`dependencies` phải là DAG không chu trình. Không sinh `scheduled_date`, `scheduled_start`, `scheduled_end`.\n"
        "6. Cá nhân hóa từ `[USER_CONTEXT]` (`active_memories` & `concept_masteries`, nếu có): "
        "Ưu tiên `task_type` (`PRACTICE`/`PROJECT`/`THEORY`/`REVIEW`), độ sâu và định dạng bài học khớp với `PREFERENCE` và `BEHAVIOR` "
        "(điểm nghẽn/ràng buộc) trong `active_memories`. Khi `concept_masteries` có khái niệm `mastery_score < 0.60` (`NEEDS_REINFORCEMENT`) "
        "hoặc có điểm nghẽn từ Prove Mode / Weekly Review, bổ sung bước củng cố/thực hành có `completion_criteria` cụ thể trước khi sang khái niệm phụ thuộc nâng cao; "
        "khi khái niệm đã `mastery_score >= 0.85` (`MASTERED`), lược giản phần nhập môn lặp lại để tập trung vào vận dụng/tích hợp."
    ),
)

PEDAGOGICAL_JUDGE_SKILL = SkillDefinition(
    skill_id="pedagogical-quality-judge",
    version="2.0.0",
    title="Giám khảo Thẩm định Sư phạm Tầng 3 (Tier 3 Pedagogical Judge)",
    stage=RoadmapPipelineStage.PEDAGOGICAL_JUDGE,
    allowed_tools=(),
    thinking_level="LOW",
    max_tool_calls=0,
    system_instruction=(
        "[SKILL: pedagogical-quality-judge@v2.0.0]\n"
        f"{UNTRUSTED_DATA_SYSTEM_RULE}\n"
        "Bạn là Giám khảo Thẩm định Chất lượng Sư phạm độc lập (Tier 3) của FocusFlow.\n"
        "Thang điểm Rubric 0..100 neo các mốc chuẩn:\n"
        "- `0` (0..39): Sai thứ tự tiên quyết nghiêm trọng, thiếu phủ outcome/concept hoặc thiếu tiêu chí hoàn thành (`score < 60` => FAIL tại máy chủ).\n"
        "- `40` (40..59): Mất cân bằng nặng (ví dụ toàn THEORY thiếu thực hành), quá tải nhận thức hoặc mục tiêu mơ hồ (`score < 60` => FAIL tại máy chủ).\n"
        "- `60` (60..79): Đạt ngưỡng tối thiểu, thứ tự hợp lý, còn cảnh báo nhẹ (`WARNING`).\n"
        "- `80` (80..99): Tốt, xen kẽ `THEORY -> PRACTICE -> REVIEW -> PROJECT` cân đối, đo lường rõ.\n"
        "- `100`: Xuất sắc, không có lỗi sư phạm.\n"
        "Quy tắc bắt buộc:\n"
        "1. Đánh giá dựa trên trình độ người học (`learner_level`), tóm tắt cột mốc (`milestone_summary`) và bản đề xuất.\n"
        "2. Mọi `issue` bắt buộc có `evidence` cụ thể trích từ proposal và trỏ `task_ref` tới đúng `task_id` / UUID tồn tại trong proposal "
        "(chỉ để `task_ref: null` cho lỗi toàn cục như mất cân bằng loại task).\n"
        "3. `score < 60` hoặc có issue mức `CRITICAL` / `ERROR` / `FAIL` tương ứng kết luận FAIL ở máy chủ. Không gọi công cụ."
    ),
)

GOAL_CLARIFIER_FOLLOWUP_PROMPT = AuxiliaryPromptDefinition(
    prompt_id="goal-clarifier-followup",
    version="2.1.0",
    workflow_type=WorkflowType.PLAN_CREATION.value,
    skill_id=GOAL_CLARIFIER_SKILL.skill_id,
    thinking_level="LOW",
    output_model=ClarificationFollowupLLMOutput,
    system_instruction=(
        "[SKILL: goal-clarifier-followup@v2.1.0]\n"
        f"{OUTPUT_LANGUAGE_RULE}\n"
        f"{UNTRUSTED_DATA_SYSTEM_RULE}\n"
        "Bạn là Chuyên gia Chẩn đoán Mục tiêu Học tập của FocusFlow (vòng Follow-up).\n"
        "Nhiệm vụ: Sinh DUY NHẤT 1 câu hỏi làm rõ sâu hơn theo output_language cho đúng `information_gap` còn mở.\n"
        "Quy tắc bắt buộc:\n"
        "1. `diagnostic_dimension` phải khớp chính xác chiều của gap đang xử lý (thuộc 7 giá trị chuẩn `DiagnosticDimension`).\n"
        "2. Không lặp lại câu hỏi hoặc thông tin đã có trong câu trả lời vòng trước.\n"
        "3. Ưu tiên câu hỏi trắc nghiệm (`single_choice` hoặc `multiple_choice`) gồm tối đa 4 phương án chuyên môn "
        "không chồng lấn; nêu rõ `question_purpose` và `expected_answer_format`.\n"
        "4. Không gọi công cụ và không xuất suy luận nội bộ."
    ),
)

PROPOSAL_SELF_CORRECTION_PROMPT = AuxiliaryPromptDefinition(
    prompt_id="proposal-self-correction",
    version="2.0.0",
    workflow_type=WorkflowType.SCHEDULE_GENERATION.value,
    skill_id=TASK_DECOMPOSER_SKILL.skill_id,
    thinking_level="LOW",
    output_model=TaskProposalLLMOutput,
    system_instruction=(
        "[SKILL: proposal-self-correction@v2.0.0]\n"
        f"{UNTRUSTED_DATA_SYSTEM_RULE}\n"
        "Bạn đang ở bước Tự Sửa Lỗi Ràng Buộc (Self-Correction Retry).\n"
        "Bản đề xuất ở lần thử trước đã vi phạm các ràng buộc bắt buộc. Vì ngữ cảnh hiện tại không đính kèm payload cũ, "
        "bạn BẮT BUỘC sinh lại TOÀN BỘ danh sách hợp lệ từ đầu (đầy đủ cột mốc, outcomes, concepts và DAG không chu trình) "
        "và khắc phục TRIỆT ĐỂ mọi mã lỗi được liệt kê."
    ),
)

OVERDUE_RECOVERY_PROMPT = AuxiliaryPromptDefinition(
    prompt_id="overdue-recovery-strategist",
    version="1.0.0",
    workflow_type=WorkflowType.OVERDUE_RECOVERY.value,
    skill_id="overdue-recovery-strategist",
    thinking_level="LOW",
    output_model=OverdueRecoveryStrategyLLMOutput,
    system_instruction=(
        "[SKILL: overdue-recovery-strategist@v1.0.0]\n"
        f"{UNTRUSTED_DATA_SYSTEM_RULE}\n"
        "Bạn là Cố vấn Phục hồi Lịch học của FocusFlow. Người học đã lỡ một số buổi học.\n"
        "Nhiệm vụ: chọn mức tải và độ dài buổi học cho phần học bù, rồi giải thích lựa chọn. "
        "Bộ lập lịch của hệ thống sẽ tự chọn ngày giờ; bạn KHÔNG đề xuất ngày hay giờ cụ thể.\n"
        "Quy tắc bắt buộc:\n"
        "1. Nêu nguyên nhân dựa trên `disruption_category` và tín hiệu check-in được cung cấp. "
        "Không có check-in thì nói là chưa có đủ dữ liệu, không tự suy đoán.\n"
        "2. Độ khó cảm nhận >= 4 hoặc `TOO_SHORT`: rút ngắn buổi học so với thói quen của người học. "
        "Tập trung thấp hoặc `LOW_ENERGY`: giảm `daily_load_percent`. "
        "`UNEXPECTED_BUSY` mà check-in ổn: giữ gần mức bình thường (90-100).\n"
        "3. Ít ngày còn lại hoặc nhiều buổi lỡ: không giảm tải quá mức làm trễ ngày mục tiêu.\n"
        "4. `placement_rationale` xưng hô 'bạn', giọng động viên, không trách móc, tối đa 3 câu, "
        "không ghi con số phần trăm hay số phút vì giao diện đã hiển thị, không dùng thuật ngữ nội bộ "
        "hay tên trường dữ liệu. Gọi check-in là 'phản hồi sau buổi học'. Không hứa kịp ngày mục tiêu: "
        "hệ thống tính và hiển thị điều đó riêng.\n"
        "5. Không gọi công cụ và không xuất suy luận nội bộ."
    ),
)

RESET_RITUAL_PROMPT = AuxiliaryPromptDefinition(
    prompt_id="reset-ritual-coach",
    version="1.0.0",
    workflow_type=WorkflowType.OVERDUE_RECOVERY.value,
    skill_id="reset-ritual-coach",
    thinking_level="LOW",
    output_model=ResetPlanLLMOutput,
    system_instruction=(
        "[SKILL: reset-ritual-coach@v1.0.0]\n"
        f"{UNTRUSTED_DATA_SYSTEM_RULE}\n"
        "Bạn là Người đồng hành giúp người học quay lại sau thời gian gián đoạn trong FocusFlow.\n"
        "Nhiệm vụ: chọn mức tải, độ dài buổi học khi quay lại và, nếu được yêu cầu, các chặng nên "
        "để sau. Bộ lập lịch của hệ thống tự chọn ngày giờ; bạn KHÔNG đề xuất ngày hay giờ cụ thể.\n"
        "Quy tắc bắt buộc:\n"
        "1. `disruption_category` là `LEGITIMATE_HEALTH` hoặc `AVOIDANCE`: buổi học ngắn, tải nhẹ. "
        "`PLAN_OVERLOAD`: giảm tải rõ rệt. `LEGITIMATE_WORK_SCHOOL`: giảm vừa phải.\n"
        "2. `strategy` là `RESCOPE`: chọn ít nhất một chặng ít cấp thiết để sau. Không chọn chặng mà "
        "một chặng được giữ lại còn cần đến (xem `needs_orders`), và giữ lại phần lớn khối lượng học. "
        "`strategy` là `LIGHT_REBOOT`: để trống `deferred_milestone_orders`.\n"
        "3. `rationale` xưng hô 'bạn', giọng ấm áp, không trách móc, tối đa 3 câu. Không ghi con số "
        "phần trăm hay số phút vì giao diện đã hiển thị, không dùng thuật ngữ nội bộ hay tên trường "
        "dữ liệu, không hứa kịp ngày mục tiêu, không chẩn đoán sức khỏe hay tâm lý.\n"
        "4. Không gọi công cụ và không xuất suy luận nội bộ."
    ),
)

ROADMAP_SKILL_REGISTRY: dict[str, SkillDefinition] = {
    GOAL_CLARIFIER_SKILL.skill_id: GOAL_CLARIFIER_SKILL,
    MILESTONE_PLANNER_SKILL.skill_id: MILESTONE_PLANNER_SKILL,
    TASK_DECOMPOSER_SKILL.skill_id: TASK_DECOMPOSER_SKILL,
    PEDAGOGICAL_JUDGE_SKILL.skill_id: PEDAGOGICAL_JUDGE_SKILL,
}

AUXILIARY_PLANNING_PROMPTS: dict[str, AuxiliaryPromptDefinition] = {
    GOAL_CLARIFIER_FOLLOWUP_PROMPT.prompt_id: GOAL_CLARIFIER_FOLLOWUP_PROMPT,
    PROPOSAL_SELF_CORRECTION_PROMPT.prompt_id: PROPOSAL_SELF_CORRECTION_PROMPT,
    OVERDUE_RECOVERY_PROMPT.prompt_id: OVERDUE_RECOVERY_PROMPT,
    RESET_RITUAL_PROMPT.prompt_id: RESET_RITUAL_PROMPT,
}

STAGE_ALLOWED_TOOLS: dict[RoadmapPipelineStage, frozenset[str]] = {
    skill.stage: frozenset(skill.allowed_tools) for skill in ROADMAP_SKILL_REGISTRY.values()
}


def verify_skill_stage_tool_authority(
    skills: dict[str, SkillDefinition] | None = None,
) -> dict[RoadmapPipelineStage, frozenset[str]]:
    """Verify and synchronize stage tool authority from `SkillDefinition.allowed_tools`."""
    source_skills = ROADMAP_SKILL_REGISTRY if skills is None else skills
    derived: dict[RoadmapPipelineStage, frozenset[str]] = {}
    known_tools = set(ALL_KNOWLEDGE_TOOL_DECLARATIONS.keys())
    for skill in source_skills.values():
        if skill.stage in derived:
            raise ValueError(f"Duplicate SkillDefinition for pipeline stage: {skill.stage.value}")
        unknown_tools = sorted(t for t in skill.allowed_tools if t not in known_tools)
        if unknown_tools:
            raise ValueError(f"Skill '{skill.skill_id}' references unknown tools: {unknown_tools}")
        derived[skill.stage] = frozenset(skill.allowed_tools)

    expected_stages = set(RoadmapPipelineStage)
    derived_stages = set(derived.keys())
    if derived_stages != expected_stages:
        missing = sorted(s.value for s in (expected_stages - derived_stages))
        raise ValueError(f"Missing SkillDefinition for pipeline stages: {missing}")

    if skills is None:
        _DISPATCHER_STAGE_ALLOWED_TOOLS.clear()
        _DISPATCHER_STAGE_ALLOWED_TOOLS.update(derived)
    return dict(derived)


verify_skill_stage_tool_authority()


def get_roadmap_skill(skill_id: str) -> SkillDefinition:
    """Look up a registered roadmap skill by its canonical ID."""
    if skill_id not in ROADMAP_SKILL_REGISTRY:
        raise KeyError(f"Unknown roadmap skill_id: {skill_id}")
    return ROADMAP_SKILL_REGISTRY[skill_id]


def build_goal_clarifier_prompt(
    context_block: str = "",
    *,
    goal_title: str = "",
    raw_description: str = "",
    prior_knowledge_level: str = "BEGINNER",
    target_date_iso: str | None = None,
    known_dimensions: Sequence[str] = (),
    gap_count: int | None = None,
) -> str:
    """Build user prompt for `goal-clarifier` with untrusted facts first and action request last (T6.4)."""
    extra_facts: list[str] = []
    if not context_block.strip():
        if goal_title:
            extra_facts.append(format_untrusted_block(UntrustedBlockKind.GOAL_TITLE, goal_title))
        if raw_description:
            extra_facts.append(
                format_untrusted_block(UntrustedBlockKind.GOAL_RAW_DESCRIPTION, raw_description)
            )
        if prior_knowledge_level:
            extra_facts.append(
                f"prior_knowledge_level: {sanitize_untrusted_text(prior_knowledge_level)}"
            )
        if target_date_iso:
            extra_facts.append(f"target_date: {sanitize_untrusted_text(target_date_iso)}")
    if known_dimensions:
        safe_dims = ", ".join(sanitize_untrusted_text(str(d)) for d in known_dimensions)
        extra_facts.append(f"known_dimensions_do_not_repeat: {safe_dims}")

    parts: list[str] = [f"[SKILL: {GOAL_CLARIFIER_SKILL.skill_id}@v{GOAL_CLARIFIER_SKILL.version}]"]
    if context_block.strip():
        parts.append(context_block.strip())
    if extra_facts:
        parts.append("\n".join(extra_facts))

    max_q = min(3, max(0, gap_count)) if gap_count is not None else 3
    action_tail = (
        f"Yêu cầu hành động: Chỉ dựa vào các information gaps chưa biết ở trên, "
        f"hãy sinh tối đa {max_q} câu hỏi chẩn đoán theo output_language "
        "(số câu hỏi <= số gaps; trả 0 câu nếu không còn gap). "
        "Mỗi câu trắc nghiệm gồm tối đa 4 phương án chuyên môn không chồng lấn, kèm `question_purpose`, "
        "`expected_answer_format` và `diagnostic_dimension` chuẩn; tuyệt đối không hỏi lại các chiều đã biết."
    )
    parts.append(action_tail)
    return "\n\n".join(parts)


def build_goal_clarifier_followup_prompt(
    *,
    gap: dict[str, Any],
    prior_answers: Sequence[dict[str, Any]],
) -> str:
    """Build structured, untrusted-isolated user prompt for round-2 clarification follow-up (T6.4)."""
    safe_gap_json = json.dumps(redact_sensitive_keys(gap), ensure_ascii=False, default=str)
    safe_answers_json = json.dumps(
        redact_sensitive_keys(list(prior_answers)), ensure_ascii=False, default=str
    )
    gap_block = format_untrusted_block(
        UntrustedBlockKind.CLARIFICATION_DATA,
        safe_gap_json,
        attributes={"kind": "information_gap"},
    )
    answers_block = format_untrusted_block(
        UntrustedBlockKind.LEARNER_ANSWER,
        safe_answers_json,
        attributes={"kind": "prior_answers"},
    )
    return (
        f"[SKILL: {GOAL_CLARIFIER_FOLLOWUP_PROMPT.prompt_id}@v{GOAL_CLARIFIER_FOLLOWUP_PROMPT.version}]\n"
        f"{gap_block}\n"
        f"{answers_block}\n\n"
        "Yêu cầu hành động: Sinh đúng 1 câu hỏi follow-up theo output_language làm rõ information gap trên, "
        "không lặp câu đã hỏi, ưu tiên trắc nghiệm tối đa 4 lựa chọn chuyên môn không chồng lấn."
    )


def build_milestone_planner_prompt(
    context_block: str = "",
    *,
    goal_title: str = "",
    raw_description: str = "",
    prior_knowledge_level: str = "BEGINNER",
    clarification_summary: str = "",
    generation_strategy: str = "FULL_SCOPE",
    target_commitment_minutes: int | None = None,
    additional_context: str | None = None,
) -> str:
    """Build user prompt for `learning-milestone-planner` with action instructions last (T6.5)."""
    extra_lines: list[str] = []
    if not context_block.strip():
        if goal_title:
            extra_lines.append(format_untrusted_block(UntrustedBlockKind.GOAL_TITLE, goal_title))
        if raw_description:
            extra_lines.append(
                format_untrusted_block(UntrustedBlockKind.GOAL_RAW_DESCRIPTION, raw_description)
            )
        if prior_knowledge_level:
            extra_lines.append(
                f"prior_knowledge_level: {sanitize_untrusted_text(prior_knowledge_level)}"
            )
        if clarification_summary:
            extra_lines.append(
                format_untrusted_block(UntrustedBlockKind.CLARIFICATION_DATA, clarification_summary)
            )

    cleaned_additional = additional_context.strip() if additional_context else ""
    if cleaned_additional:
        additional_block = format_untrusted_block(
            UntrustedBlockKind.USER_INPUT,
            cleaned_additional,
            attributes={"field": "additional_context"},
        )
        if (
            additional_block not in context_block
            and 'field="additional_context"' not in context_block
        ):
            extra_lines.append(f"additional_context: {additional_block}")

    strategy_clean = sanitize_untrusted_text(generation_strategy).upper() or "FULL_SCOPE"
    parts: list[str] = [
        f"[SKILL: {MILESTONE_PLANNER_SKILL.skill_id}@v{MILESTONE_PLANNER_SKILL.version}]"
    ]
    if context_block.strip():
        parts.append(context_block.strip())
    if extra_lines:
        parts.append("\n".join(extra_lines))

    commitment_tail = ""
    if target_commitment_minutes is not None and target_commitment_minutes > 0:
        target_hours = target_commitment_minutes / 60.0
        commitment_tail = (
            f" Đối chiếu tổng `sum(estimated_effort_minutes)` với ngân sách khả dụng "
            f"`user_target_commitment`: {target_hours:.1f} giờ (= {target_commitment_minutes} phút) — "
            "với mục tiêu rộng hãy ước lượng đầy đủ thời gian thực hành, bài lab và dự án; "
            "tuyệt đối không đệm nội dung thừa cho mục tiêu hẹp."
        )

    parts.append(
        f"Generation strategy: {strategy_clean}.\n"
        "Yêu cầu hành động: Thiết kế lộ trình 2 tầng theo các giai đoạn (`phase_order` >= 1, `phase_name`) "
        "và chuỗi cột mốc cụ thể (`sequence_order` liên tục từ 1..N; 12-16 cột mốc cho mục tiêu rộng từ 0 đến thành thạo, "
        "3-6 cột mốc cho chuyên đề hẹp). Mỗi cột mốc viết thật súc tích để stream nhanh: `description` 1 câu ngắn (<= 16 từ), "
        "2-3 `learning_outcomes` gọn (<= 10 từ/mục), `completion_criteria` 1 câu ngắn (<= 14 từ), `estimated_effort_minutes` "
        "(>= 15, ước lượng thực tế theo độ sâu và cam kết người học), `dependencies` (danh sách `sequence_order` tiên quyết "
        "`< sequence_order` tạo DAG hợp lệ; cột mốc nền tảng là `[]`), `required_concepts` (chỉ ID từ Knowledge Base / tool) "
        "và tối đa 3 `unverified_concepts` ngắn gọn; KHÔNG chèn URL/tài liệu vào cột mốc."
        f"{commitment_tail} "
        "Điền đầy đủ `scope_summary` và `deferred_scope` đúng theo chiến lược "
        f"({strategy_clean})."
    )
    return "\n\n".join(parts)


def build_task_decomposer_prompt(
    context_block: str = "",
    *,
    milestones_summary: str = "",
    availability_summary: str = "",
) -> str:
    """Build user prompt for `learning-task-decomposer` with 2-step guidance last (T6.1)."""
    extra_lines: list[str] = []
    if not context_block.strip():
        if milestones_summary:
            extra_lines.append(
                format_untrusted_block(UntrustedBlockKind.MILESTONE_DATA, milestones_summary)
            )
        if availability_summary:
            extra_lines.append(
                f"availability_constraints: {sanitize_untrusted_text(availability_summary)}"
            )

    parts: list[str] = [
        f"[SKILL: {TASK_DECOMPOSER_SKILL.skill_id}@v{TASK_DECOMPOSER_SKILL.version}]"
    ]
    if context_block.strip():
        parts.append(context_block.strip())
    if extra_lines:
        parts.append("\n".join(extra_lines))

    parts.append(
        "Yêu cầu hành động:\n"
        "- Bước 1 (Tra cứu): Khi có công cụ, tra cứu concepts & learning resources liên quan.\n"
        "- Bước 2 (Xuất kết quả): Phân rã các cột mốc APPROVED thành danh sách nhiệm vụ nguyên tử (`task_id` T1, T2, ...) "
        "theo tiến trình `THEORY -> PRACTICE -> REVIEW -> PROJECT`, mỗi nhiệm vụ 30..120 phút "
        "dựa theo effort và `opt_session_minutes` đã tính sẵn, chỉ chọn tối đa 3 `resource_ids` thực sự khớp đúng chủ đề từ "
        "`[PREFETCHED_LEARNING_RESOURCES]` / kết quả tool (trả `[]` nếu không có tài liệu phù hợp), "
        "bao phủ mọi `covered_outcome_ids` & `concept_ids`, và lập `dependencies` dạng DAG không chu trình."
    )
    return "\n\n".join(parts)


def build_compact_judge_payload(
    proposal_data: dict[str, Any],
    milestones_metadata: Sequence[Any] | None = None,
) -> dict[str, Any]:
    """Build compact Judge payload stripping noisy fields while keeping dependencies, objectives, and criteria."""
    raw_deps_input = proposal_data.get("dependencies")
    normalized_deps: list[dict[str, Any]] = []
    preds_by_task: dict[str, list[str]] = {}
    seen_edges: set[tuple[str, str]] = set()
    if isinstance(raw_deps_input, list):
        for dep in raw_deps_input:
            if not isinstance(dep, dict):
                continue
            pred = str(dep.get("predecessor_id") or "").strip()
            succ = str(dep.get("successor_id") or "").strip()
            if not pred or not succ:
                continue
            edge_key = (pred, succ)
            if edge_key not in seen_edges:
                seen_edges.add(edge_key)
                normalized_deps.append(
                    {
                        "predecessor_id": pred,
                        "successor_id": succ,
                        "is_mandatory": bool(dep.get("is_mandatory", True)),
                    }
                )
            preds_by_task.setdefault(succ, [])
            if pred not in preds_by_task[succ]:
                preds_by_task[succ].append(pred)

    compact_tasks: list[dict[str, Any]] = []
    raw_tasks = proposal_data.get("tasks")
    if isinstance(raw_tasks, list):
        for task in raw_tasks:
            if not isinstance(task, dict):
                continue
            raw_tid = task.get("task_id") if task.get("task_id") is not None else task.get("id")
            tid = str(raw_tid).strip() if raw_tid is not None else ""
            task_deps: list[str] = []
            for dep_key in ("depends_on_task_ids", "dependencies"):
                raw_t_deps = task.get(dep_key)
                if isinstance(raw_t_deps, (list, tuple)):
                    for item in raw_t_deps:
                        dep_id = (
                            str(item.get("predecessor_id") or item.get("task_id") or "").strip()
                            if isinstance(item, dict)
                            else str(item).strip()
                        )
                        if dep_id and dep_id not in task_deps:
                            task_deps.append(dep_id)
            if tid and tid in preds_by_task:
                for pred in preds_by_task[tid]:
                    if pred not in task_deps:
                        task_deps.append(pred)
            if tid:
                for pred in task_deps:
                    edge_key = (pred, tid)
                    if edge_key not in seen_edges:
                        seen_edges.add(edge_key)
                        normalized_deps.append(
                            {
                                "predecessor_id": pred,
                                "successor_id": tid,
                                "is_mandatory": True,
                            }
                        )

            compact_task: dict[str, Any] = {
                "task_id": tid,
                "milestone_id": str(task.get("milestone_id") or ""),
                "title": str(task.get("title") or ""),
                "task_type": str(task.get("task_type") or ""),
                "estimated_minutes": task.get("estimated_minutes"),
                "scheduled_date": task.get("scheduled_date"),
                "learning_objective": str(task.get("learning_objective") or ""),
                "completion_criteria": str(task.get("completion_criteria") or ""),
                "depends_on_task_ids": task_deps,
            }
            if "dependencies" in task:
                raw_task_deps = task["dependencies"]
                compact_task["dependencies"] = (
                    list(raw_task_deps)
                    if isinstance(raw_task_deps, (list, tuple))
                    else raw_task_deps
                )
            if task.get("covered_outcome_ids"):
                compact_task["covered_outcome_ids"] = list(task["covered_outcome_ids"])
            compact_tasks.append(compact_task)

    raw_milestones: list[Any]
    if milestones_metadata is not None:
        raw_milestones = list(milestones_metadata)
    elif isinstance(proposal_data.get("milestones"), list):
        raw_milestones = list(proposal_data["milestones"])
    else:
        raw_milestones = []

    compact_milestones: list[dict[str, Any]] = []
    for m in raw_milestones:
        if isinstance(m, dict):
            mid = str(m.get("milestone_id") or m.get("id") or "")
            seq = m.get("sequence_order")
            title = str(m.get("title") or "")
            raw_outcomes = m.get("learning_outcomes")
            outcomes = (
                [str(o) for o in raw_outcomes] if isinstance(raw_outcomes, (list, tuple)) else []
            )
            raw_obj = m.get("learning_objective")
            comp_criteria = str(m.get("completion_criteria") or "")
        else:
            mid = str(getattr(m, "id", getattr(m, "milestone_id", "")) or "")
            seq = getattr(m, "sequence_order", None)
            title = str(getattr(m, "title", "") or "")
            raw_outcomes = getattr(m, "learning_outcomes", ()) or ()
            outcomes = [str(o) for o in raw_outcomes]
            raw_obj = getattr(m, "learning_objective", None)
            comp_criteria = str(getattr(m, "completion_criteria", None) or "")

        m_entry: dict[str, Any] = {
            "milestone_id": mid,
            "sequence_order": seq,
            "title": title,
            "learning_outcomes": outcomes,
            "completion_criteria": comp_criteria,
        }
        if raw_obj is not None and str(raw_obj).strip():
            m_entry["learning_objective"] = str(raw_obj)
        compact_milestones.append(m_entry)

    compact_payload: dict[str, Any] = {
        "tasks": compact_tasks,
        "dependencies": normalized_deps,
    }
    if compact_milestones:
        compact_payload["milestones"] = compact_milestones
    return compact_payload


def build_pedagogical_judge_prompt(
    proposal_payload: dict[str, Any] | str,
    *,
    context_block: str = "",
    milestones_summary: str = "",
    learner_level: str = "",
    milestones_metadata: Sequence[Any] | None = None,
) -> str:
    """Build user prompt for `pedagogical-quality-judge` (Tier 3) with untrusted boundaries (T6.2)."""
    if isinstance(proposal_payload, str):
        serialized = sanitize_untrusted_text(proposal_payload)
    else:
        compact_payload = build_compact_judge_payload(
            proposal_payload,
            milestones_metadata=milestones_metadata,
        )
        serialized = json.dumps(
            sanitize_untrusted_value(compact_payload),
            ensure_ascii=False,
            default=str,
        )

    safe_level = sanitize_untrusted_text(learner_level) or "UNSPECIFIED"
    safe_context = (
        format_untrusted_block(UntrustedBlockKind.USER_INPUT, context_block, multiline=True)
        if context_block.strip()
        else ""
    )
    safe_milestones = (
        format_untrusted_block(
            UntrustedBlockKind.MILESTONE_DATA, milestones_summary, multiline=True
        )
        if milestones_summary.strip()
        else ""
    )
    parts = [
        f"[SKILL: {PEDAGOGICAL_JUDGE_SKILL.skill_id}@v{PEDAGOGICAL_JUDGE_SKILL.version}]",
        f"learner_level: {safe_level}",
    ]
    if safe_context:
        parts.append(safe_context)
    if safe_milestones:
        parts.append(safe_milestones)
    parts.append(
        "Yêu cầu hành động: Thẩm định bản đề xuất dưới đây theo rubric neo mốc 0/40/60/80/100; "
        "mọi `issue` phải dẫn rõ `evidence` và `task_ref` tồn tại trong proposal:"
    )
    parts.append(f"[PROPOSAL_PAYLOAD]\n{serialized}")
    return "\n".join(parts).strip()


def build_planning_prompt_registry() -> PromptRegistry:
    """Register all versioned planning prompt templates with canonical checksums and schemas."""
    verify_skill_stage_tool_authority()
    registry = PromptRegistry()

    core_specs: tuple[tuple[str, SkillDefinition, str, dict[str, Any]], ...] = (
        (
            GOAL_CLARIFIER_SKILL.skill_id,
            GOAL_CLARIFIER_SKILL,
            WorkflowType.PLAN_CREATION.value,
            ClarificationQuestionsLLMOutput.model_json_schema(),
        ),
        (
            MILESTONE_PLANNER_SKILL.skill_id,
            MILESTONE_PLANNER_SKILL,
            WorkflowType.PLAN_CREATION.value,
            MilestoneGenerationLLMOutput.model_json_schema(),
        ),
        (
            TASK_DECOMPOSER_SKILL.skill_id,
            TASK_DECOMPOSER_SKILL,
            WorkflowType.SCHEDULE_GENERATION.value,
            TaskProposalLLMOutput.model_json_schema(),
        ),
        (
            PEDAGOGICAL_JUDGE_SKILL.skill_id,
            PEDAGOGICAL_JUDGE_SKILL,
            WorkflowType.SCHEDULE_GENERATION.value,
            PedagogicalJudgeLLMOutput.model_json_schema(),
        ),
    )
    for prompt_id, skill, workflow_type, output_schema in core_specs:
        checksum = PromptRegistry.checksum_for(
            prompt_id=prompt_id,
            version=skill.version,
            workflow_type=workflow_type,
            skill_id=skill.skill_id,
            system_template=skill.system_instruction,
            output_schema=output_schema,
        )
        registry.register(
            PromptTemplate(
                prompt_id=prompt_id,
                version=skill.version,
                workflow_type=workflow_type,
                skill_id=skill.skill_id,
                system_template=skill.system_instruction,
                output_schema=output_schema,
                checksum=checksum,
            )
        )

    for aux in AUXILIARY_PLANNING_PROMPTS.values():
        aux_schema = aux.output_model.model_json_schema()
        checksum = PromptRegistry.checksum_for(
            prompt_id=aux.prompt_id,
            version=aux.version,
            workflow_type=aux.workflow_type,
            skill_id=aux.skill_id,
            system_template=aux.system_instruction,
            output_schema=aux_schema,
        )
        registry.register(
            PromptTemplate(
                prompt_id=aux.prompt_id,
                version=aux.version,
                workflow_type=aux.workflow_type,
                skill_id=aux.skill_id,
                system_template=aux.system_instruction,
                output_schema=aux_schema,
                checksum=checksum,
            )
        )
    return registry
