# Tech Debt Register

Kiểm kê các file mã nguồn viết tay trên 1.000 dòng (loại trừ `schema.d.ts` sinh tự động và các file test/spec) ở ngày 23/12/2026. Các file được giữ nguyên cấu trúc trong đợt ổn định và chuẩn bị phát hành. Mỗi lần tách sau này cần một PR riêng và có test hành vi trước khi di chuyển.

Tổng số file trong lần kiểm kê là **37**. Số dòng gồm cả dòng trống và comment. So với mốc 03/12/2026, `mock_llm_adapter.py` đã bị xóa khỏi runtime (zero-mock) và `intelligence.py` đã được tách gọn còn 233 dòng.

## Solver và điều phối lịch

Đổi thứ tự thuật toán có thể phá DAG, giữ chỗ hoặc làm lệch lịch đã áp dụng.

Trước khi tách, lưu replay Mode A/B, ca xuyên đêm, lịch khóa và xác nhận snapshot trước/sau.

| File | Số dòng |
|---|---:|
| [spatio_temporal_engine.py](../../backend/src/planning/domain/services/spatio_temporal_engine.py) | 4548 |
| [proposal_management_use_cases.py](../../backend/src/planning/application/use_cases/proposal_management_use_cases.py) | 2821 |
| [domino_shift_engine.py](../../backend/src/evaluation/domain/services/domino_shift_engine.py) | 1608 |
| [proposal_generation_use_cases.py](../../backend/src/planning/application/use_cases/proposal_generation_use_cases.py) | 1581 |
| [task_use_cases.py](../../backend/src/execution/application/use_cases/task_use_cases.py) | 1348 |

## AI Harness và truy xuất tri thức

Thay đổi hợp đồng prompt, deadline budget hoặc cơ chế retry có thể làm lệch quota và số liệu đánh giá.

Khóa hợp đồng prompt, chạy golden eval offline và đối chiếu trace quota trước khi tách từng luồng.

| File | Số dòng |
|---|---:|
| [milestone_scoped_decomposer.py](../../backend/src/planning/application/services/milestone_scoped_decomposer.py) | 3943 |
| [learning_resource_discovery.py](../../backend/src/planning/application/services/learning_resource_discovery.py) | 3309 |
| [litellm_adapter.py](../../backend/src/shared_kernel/infrastructure/external_ai/litellm_adapter.py) | 2402 |
| [sqlalchemy_knowledge_base_repository.py](../../backend/src/planning/infrastructure/repositories/sqlalchemy_knowledge_base_repository.py) | 2234 |
| [clarification_use_cases.py](../../backend/src/planning/application/use_cases/clarification_use_cases.py) | 1907 |
| [grounded_resource_discovery.py](../../backend/src/planning/infrastructure/adapters/grounded_resource_discovery.py) | 1862 |
| [milestone_use_cases.py](../../backend/src/planning/application/use_cases/milestone_use_cases.py) | 1731 |
| [execution_manager.py](../../backend/src/shared_kernel/application/harness/execution_manager.py) | 1646 |
| [orchestrator.py](../../backend/src/planning/application/services/validation_gate/orchestrator.py) | 1102 |

## API và trạng thái tác vụ nền

Di chuyển route hoặc cấu hình dependency có thể làm lệch OpenAPI, RBAC, reconnect SSE hoặc idempotency.

Đóng băng OpenAPI, dùng test người sở hữu và test resume/retry trước khi tách theo nhóm endpoint.

| File | Số dòng |
|---|---:|
| [routers.py](../../backend/src/planning/presentation/routers.py) | 1624 |
| [deps.py](../../backend/src/planning/presentation/deps.py) | 1404 |
| [deps.py](../../backend/src/account/presentation/deps.py) | 1328 |
| [job_store.py](../../backend/src/shared_kernel/infrastructure/sse/job_store.py) | 1122 |
| [tasks.py](../../backend/src/account/presentation/tasks.py) | 1115 |

## Giao diện Angular

Tách component hoặc store có thể mất trạng thái form, làm đổi thứ tự focus hoặc phá cơ chế khôi phục phiên.

Khoanh vùng một hành trình, chạy component test, E2E và kiểm bàn phím ở 375 px và 1024 px.

| File | Số dòng |
|---|---:|
| [roadmap-page.component.html](../../frontend/src/app/features/roadmaps/components/roadmap-page/roadmap-page.component.html) | 2795 |
| [roadmap.service.ts](../../frontend/src/app/features/roadmaps/services/roadmap.service.ts) | 2668 |
| [settings-page.component.ts](../../frontend/src/app/features/settings/components/settings-page.component.ts) | 2291 |
| [workspace-studio.store.ts](../../frontend/src/app/features/workspace/data/workspace-studio.store.ts) | 1439 |
| [roadmap-page.component.scss](../../frontend/src/app/features/roadmaps/components/roadmap-page/roadmap-page.component.scss) | 1287 |
| [workspace.component.ts](../../frontend/src/app/features/workspace/workspace.component.ts) | 1287 |
| [workspace-clock.component.ts](../../frontend/src/app/features/workspace/ui/workspace-clock.component.ts) | 1193 |
| [analytics-overview-tab.component.ts](../../frontend/src/app/features/analytics/ui/analytics-overview-tab.component.ts) | 1116 |
| [admin-telemetry-panel.component.ts](../../frontend/src/app/features/admin/components/admin-telemetry-panel.component.ts) | 1081 |
| [analytics-monthly-review-tab.component.ts](../../frontend/src/app/features/analytics/ui/analytics-monthly-review-tab.component.ts) | 1080 |
| [schedule-page.component.ts](../../frontend/src/app/features/schedule/components/schedule-page.component.ts) | 1078 |
| [analytics-weekly-review-tab.component.ts](../../frontend/src/app/features/analytics/ui/analytics-weekly-review-tab.component.ts) | 1077 |
| [schedule-week-grid.component.ts](../../frontend/src/app/features/schedule/ui/schedule-week-grid.component.ts) | 1074 |
| [checkout-page.component.html](../../frontend/src/app/features/billing/pages/checkout-page.component.html) | 1073 |
| [workspace-tool-panel.component.ts](../../frontend/src/app/features/workspace/ui/workspace-tool-panel.component.ts) | 1044 |
| [prove-mode-dialog.component.ts](../../frontend/src/app/features/roadmaps/components/dialogs/prove-mode-dialog/prove-mode-dialog.component.ts) | 1041 |
| [roadmap-page.component.ts](../../frontend/src/app/features/roadmaps/components/roadmap-page/roadmap-page.component.ts) | 1035 |
| [workspace-left-panel.component.ts](../../frontend/src/app/features/workspace/ui/workspace-left-panel.component.ts) | 1023 |
