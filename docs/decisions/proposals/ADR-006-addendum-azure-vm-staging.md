# Đề xuất addendum ADR-006 — Azure VM staging

Trạng thái: **Đã hợp nhất vào ADR-006 v3.0/v3.1 (18/12/2026)**; giữ lại làm lịch sử. Staging đã được nghiệm thu đợt 1 ngày 13/12/2026 (xem runbook).

Nội dung gốc của đề xuất: chưa ghi đè ADR-006 gốc, chưa có VM được nghiệm thu trong đợt này. Phạm vi chỉ staging đồ án; không chốt hạ tầng production lâu dài.

ADR-006 gốc mô tả Cloud PaaS UAT và 6 container. Code hiện dùng 4 container thường trực: postgres/pgvector, redis, backend (gộp API, worker, scheduler bằng Supervisord), frontend; migrate là job một lần. Chọn mô tả theo compose hiện hữu để triển khai; đề xuất cập nhật ADR ở lần review, không âm thầm coi worker/scheduler là service riêng.

Đề xuất Azure for Students Linux VM, Docker Compose và Caddy TLS trên host. Lý do: cần pgvector và ba tiến trình API/worker/scheduler, credit sinh viên, thời hạn 3 ngày, nhóm đã có compose. Các phương án cân nhắc: App Service multi-container cần xác minh support/lifecycle và worker; Container Apps cần nhiều cấu hình workload/network/storage; Azure Database for PostgreSQL tách vận hành DB nhưng thêm chi phí và cấu hình extension/network. Chưa có benchmark hoặc báo giá xác minh để kết luận VM rẻ nhất.

Trade-off: một VM là single point of failure; không cam kết zero downtime; swap không thay RAM thật. Key-only SSH + fail2ban, password/root login tắt. SSH_SOURCE mặc định * phục vụ IP động GitHub-hosted runner; khi có runner/IP cố định cần thu hẹp. Không mở DB/Redis ra Internet; frontend bind loopback. Docker group có quyền tương đương root. Backup ngoài VM và diễn tập restore vẫn là điều kiện nghiệm thu.

Rollback image không tự downgrade schema; migration cần backward compatibility. Giữ Hydrogen qua CobHub theo yêu cầu nhóm, payment/calendar mock rõ ràng. Chưa có bằng chứng uptime, rollback thành công hoặc 10 deployments; chỉ ghi khi thực tế xảy ra.

Tham chiếu: [compose](../../../docker-compose.prod.yml), [Azure provisioning](../../../deploy/azure/README.md), [runbook](../../operations/staging-runbook.md).
