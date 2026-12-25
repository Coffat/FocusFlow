"""Versioned prompt contract of the Execution context (UC-EXEC-06)."""

import json
from typing import Any

from pydantic import BaseModel, Field

from src.execution.domain.models.task import (
    MICRO_STEP_MAX_COUNT,
    MICRO_STEP_MAX_MINUTES,
    MICRO_STEP_MIN_COUNT,
    MICRO_STEP_MIN_MINUTES,
    Task,
)
from src.planning.public_api import MilestoneExecutionContextDTO
from src.shared_kernel.application.harness.models import PromptTemplate, WorkflowType
from src.shared_kernel.application.harness.prompt_registry import PromptRegistry
from src.shared_kernel.application.harness.untrusted_context import (
    UNTRUSTED_DATA_SYSTEM_RULE,
    UntrustedBlockKind,
    format_untrusted_block,
)


class MicroStepLLMItem(BaseModel):
    title: str = Field(
        ..., min_length=3, max_length=120, description="Việc cần làm, bắt đầu bằng động từ."
    )
    description: str = Field(
        ..., min_length=5, max_length=400, description="1-2 câu: làm gì và khi nào là xong."
    )
    estimated_minutes: int = Field(..., ge=MICRO_STEP_MIN_MINUTES, le=MICRO_STEP_MAX_MINUTES)


class MicroStepsLLMOutput(BaseModel):
    steps: list[MicroStepLLMItem] = Field(
        ..., min_length=MICRO_STEP_MIN_COUNT, max_length=MICRO_STEP_MAX_COUNT
    )
    rationale: str = Field(
        ..., min_length=10, max_length=300, description="Một câu tiếng Việt nói vì sao chia vậy."
    )


MICRO_STEP_PROMPT_ID = "task-micro-stepper"
MICRO_STEP_THINKING_LEVEL = "LOW"
_VERSION = "1.0.0"
_SYSTEM_INSTRUCTION = (
    f"[SKILL: {MICRO_STEP_PROMPT_ID}@v{_VERSION}]\n"
    f"{UNTRUSTED_DATA_SYSTEM_RULE}\n"
    "Bạn giúp người học trong FocusFlow bắt đầu một nhiệm vụ quá dài hoặc đã bị dời nhiều lần.\n"
    "Nhiệm vụ: tách phần đầu của nhiệm vụ thành 2-3 bước nhỏ làm theo thứ tự.\n"
    "Quy tắc bắt buộc:\n"
    "1. Mỗi bước 15-30 phút và tổng không vượt quá `task_minutes`. Nếu các bước không phủ hết nhiệm "
    "vụ, chúng phải là phần làm trước; phần còn lại vẫn nằm ở nhiệm vụ gốc.\n"
    "2. Bước đầu tiên phải dễ bắt đầu nhất và cho ra kết quả nhìn thấy được.\n"
    "3. Bám sát nội dung nhiệm vụ và chặng học, không thêm chủ đề mới, không bịa tên tài liệu hay "
    "đường dẫn.\n"
    "4. Viết tiếng Việt, cụ thể. Không đề xuất ngày giờ, không trách móc người học.\n"
    "5. Không gọi công cụ và không xuất suy luận nội bộ."
)


def build_execution_prompt_registry() -> PromptRegistry:
    schema = MicroStepsLLMOutput.model_json_schema()
    workflow = WorkflowType.CONTINUOUS_LEARNING.value
    registry = PromptRegistry()
    registry.register(
        PromptTemplate(
            prompt_id=MICRO_STEP_PROMPT_ID,
            version=_VERSION,
            workflow_type=workflow,
            skill_id=MICRO_STEP_PROMPT_ID,
            system_template=_SYSTEM_INSTRUCTION,
            output_schema=schema,
            checksum=PromptRegistry.checksum_for(
                prompt_id=MICRO_STEP_PROMPT_ID,
                version=_VERSION,
                workflow_type=workflow,
                skill_id=MICRO_STEP_PROMPT_ID,
                system_template=_SYSTEM_INSTRUCTION,
                output_schema=schema,
            ),
        )
    )
    return registry


def build_micro_step_prompt(task: Task, milestone: MilestoneExecutionContextDTO | None) -> str:
    facts: dict[str, Any] = {
        "task_minutes": task.estimated_minutes,
        "postponed_times": task.reschedule_count,
    }
    task_text = f"{task.title}\n{task.description or ''}".strip()
    parts = [
        "SPLIT_TASK",
        f"[TASK_FACTS]\n{json.dumps(facts)}",
        format_untrusted_block(UntrustedBlockKind.USER_INPUT, task_text, multiline=True),
    ]
    if milestone is not None:
        context = {
            "title": milestone.title,
            "learning_outcomes": list(milestone.learning_outcomes),
            "completion_criteria": milestone.completion_criteria or "",
        }
        parts.append(
            format_untrusted_block(
                UntrustedBlockKind.MILESTONE_DATA,
                json.dumps(context, ensure_ascii=False),
                multiline=True,
            )
        )
    return "\n".join(parts)
