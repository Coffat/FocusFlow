# Pipeline staging và truy vết job

Trạng thái: cấu hình đã viết; chưa có run nghiệm thu cho phiên bản này. Không suy diễn số chặng đã cấu hình thành số lần deploy hoặc uptime.

```mermaid
flowchart TD
    Change["PR hoặc push main"] --> Quality["Lint, type, test"]
    Change --> Security["Secret, dependency, image scan"]
    Change --> Build["Build image"]
    Build --> Security
    Quality --> Publish["GHCR: image đã scan"]
    Security --> Publish
    Publish --> Deploy["SSH: migrate và deploy"]
    Deploy --> Smoke["VM và runner health"]
    Smoke --> Monitor["UptimeRobot và email"]
    Smoke --> Rollback["Nếu lỗi: image cũ, job đỏ"]
```

| Chặng | Workflow / job hoặc step cụ thể | Bằng chứng sinh ra |
|---|---|---|
| Build | quality.yml / build-images (backend/frontend), frontend / frontend-static | Image tar của push main; production build |
| Lint/static | quality.yml / backend / backend-static; frontend / frontend-static | Ruff/mypy/import-linter/Angular lint; logs |
| Test | quality.yml / backend / backend-tests; frontend / frontend-static; e2e | Backend XML/coverage, Vitest logs, Playwright artifacts |
| Security | quality.yml / secrets, dependencies, build-images / Scan image before publication | Gitleaks SARIF, pip-audit/pnpm/Trivy JSON |
| Duplication | quality.yml / duplication | jscpd JSON/HTML, advisory |
| Package | quality.yml / publish-images | GHCR sha-<12 hex> và staging, OCI source/revision |
| Deploy | deploy-staging.yml / deploy | GitHub Environment staging, migrate, .current_tag |
| Smoke/rollback | deploy-staging.yml / Deploy or roll back; deploy/scripts/*.sh | VM + runner health, job summary timestamps, job failure khi rollback tự động |
| Monitor | H6 / UptimeRobot ngoài GitHub | Monitor URL và email thử thật, chưa có |

publish-images cần tất cả jobs trước xanh, chỉ push main; push lại đúng image đã build/scan, không build một image khác sau kiểm định. deploy-staging giới hạn workflow_run đúng repo, push main thành công; SSH dùng known_hosts. Concurrency GitHub và flock trên VM tránh deploy chồng. Không PR nào được tự merge bởi agent.

Scanner toàn lịch sử có thể phát hiện secret cũ: rotate không xóa finding khỏi lịch sử. Cần nhóm quyết định remediation; không thêm ngoại lệ rộng để đạt màu xanh.
