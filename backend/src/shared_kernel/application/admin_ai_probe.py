from src.shared_kernel.application.harness.models import PromptTemplate
from src.shared_kernel.application.harness.prompt_registry import PromptRegistry


def build_system_prompt_registry() -> PromptRegistry:
    prompt_id = "admin-ai-connection-probe"
    version = "1.0.0"
    workflow_type = "ADMIN_SYSTEM_ACTIVITY"
    instruction = 'Return {"status":"OK"} only.'
    schema: dict[str, object] = {
        "type": "object",
        "properties": {"status": {"type": "string", "enum": ["OK"]}},
        "required": ["status"],
        "additionalProperties": False,
    }
    checksum = PromptRegistry.checksum_for(
        prompt_id=prompt_id,
        version=version,
        workflow_type=workflow_type,
        skill_id=prompt_id,
        system_template=instruction,
        output_schema=schema,
    )
    return PromptRegistry(
        [
            PromptTemplate(
                prompt_id=prompt_id,
                version=version,
                workflow_type=workflow_type,
                skill_id=prompt_id,
                system_template=instruction,
                output_schema=schema,
                checksum=checksum,
                thinking_level="LOW",
            )
        ]
    )
