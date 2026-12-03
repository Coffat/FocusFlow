# Tech Debt Register

Kiểm kê các file mã nguồn viết tay trên 1.000 dòng ở ngày 03/12/2026. Các file được giữ nguyên cấu trúc trong đợt sửa lỗi và chuẩn bị rubric. Mỗi lần tách sau này cần một PR riêng và có test hành vi trước khi di chuyển.

Tổng số file trong lần kiểm kê là **28**. Số dòng gồm cả dòng trống và comment.

## Solver và điều phối lịch

Đổi thứ tự thuật toán có thể phá DAG, giữ chỗ hoặc làm lệch lịch đã áp dụng.

Trước khi tách, lưu replay Mode A/B, ca xuyên đêm, lịch khóa và xác nhận snapshot trước/sau.

| File | Số dòng |
|---|---:|
| [spatio_temporal_engine.py](../../backend/src/planning/domain/services/spatio_temporal_engine.py) | 4339 |
| [proposal_management_use_cases.py](../../backend/src/planning/application/use_cases/proposal_management_use_cases.py) | 2715 |
| [proposal_generation_use_cases.py](../../backend/src/planning/application/use_cases/proposal_generation_use_cases.py) | 1548 |
| [domino_shift_engine.py](../../backend/src/evaluation/domain/services/domino_shift_engine.py) | 1461 |
| [task_use_cases.py](../../backend/src/execution/application/use_cases/task_use_cases.py) | 1276 |

## AI Harness và truy xuất tri thức

Thay đổi hợp đồng prompt, deadline budget hoặc cơ chế retry có thể làm lệch quota và số liệu đánh giá.

Khóa hợp đồng prompt, chạy golden eval offline và đối chiếu trace quota trước khi tách từng luồng.

| File | Số dòng |
|---|---:|
| [milestone_scoped_decomposer.py](../../backend/src/planning/application/services/milestone_scoped_decomposer.py) | 3820 |
| [litellm_adapter.py](../../backend/src/shared_kernel/infrastructure/external_ai/litellm_adapter.py) | 2394 |
| [learning_resource_discovery.py](../../backend/src/planning/application/services/learning_resource_discovery.py) | 1941 |
| [clarification_use_cases.py](../../backend/src/planning/application/use_cases/clarification_use_cases.py) | 1903 |
| [milestone_use_cases.py](../../backend/src/planning/application/use_cases/milestone_use_cases.py) | 1690 |
| [sqlalchemy_knowledge_base_repository.py](../../backend/src/planning/infrastructure/repositories/sqlalchemy_knowledge_base_repository.py) | 1648 |
| [execution_manager.py](../../backend/src/shared_kernel/application/harness/execution_manager.py) | 1634 |
| [intelligence.py](../../backend/src/evaluation/application/use_cases/intelligence.py) | 1257 |
| [mock_llm_adapter.py](../../backend/src/shared_kernel/infrastructure/external_ai/mock_llm_adapter.py) | 1161 |
| [orchestrator.py](../../backend/src/planning/application/services/validation_gate/orchestrator.py) | 1098 |
| [grounded_resource_discovery.py](../../backend/src/planning/infrastructure/adapters/grounded_resource_discovery.py) | 1046 |

## API và trạng thái tác vụ nền

Di chuyển route hoặc cấu hình dependency có thể làm lệch OpenAPI, RBAC, reconnect SSE hoặc idempotency.

Đóng băng OpenAPI, dùng test người sở hữu và test resume/retry trước khi tách theo nhóm endpoint.

| File | Số dòng |
|---|---:|
| [routers.py](../../backend/src/planning/presentation/routers.py) | 1573 |
| [deps.py](../../backend/src/planning/presentation/deps.py) | 1271 |
| [job_store.py](../../backend/src/shared_kernel/infrastructure/sse/job_store.py) | 1122 |

## Giao diện Angular

Tách component hoặc store có thể mất trạng thái form, làm đổi thứ tự focus hoặc phá cơ chế khôi phục phiên.

Khoanh vùng một hành trình, chạy component test, E2E và kiểm bàn phím ở 375 px và 1024 px.

| File | Số dòng |
|---|---:|
| [roadmap.service.ts](../../frontend/src/app/features/roadmaps/services/roadmap.service.ts) | 2520 |
| [roadmap-page.component.html](../../frontend/src/app/features/roadmaps/components/roadmap-page/roadmap-page.component.html) | 2268 |
| [settings-page.component.ts](../../frontend/src/app/features/settings/components/settings-page.component.ts) | 1990 |
| [workspace-studio.store.ts](../../frontend/src/app/features/workspace/data/workspace-studio.store.ts) | 1441 |
| [roadmap-page.component.scss](../../frontend/src/app/features/roadmaps/components/roadmap-page/roadmap-page.component.scss) | 1254 |
| [workspace-clock.component.ts](../../frontend/src/app/features/workspace/ui/workspace-clock.component.ts) | 1203 |
| [workspace.component.ts](../../frontend/src/app/features/workspace/workspace.component.ts) | 1131 |
| [workspace-tool-panel.component.ts](../../frontend/src/app/features/workspace/ui/workspace-tool-panel.component.ts) | 1044 |
| [workspace-left-panel.component.ts](../../frontend/src/app/features/workspace/ui/workspace-left-panel.component.ts) | 1030 |
