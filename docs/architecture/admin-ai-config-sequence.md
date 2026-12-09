# Admin thay cấu hình — workflow mới nhận snapshot

```mermaid
sequenceDiagram
    participant Admin
    participant API
    participant DB as PostgreSQL
    participant Redis
    participant Worker
    Admin->>API: Test form (chưa lưu)
    API->>API: RBAC, rate limit, URL guard, Harness probe
    API-->>Admin: Kết quả đã làm sạch
    Admin->>API: PUT config + version
    API->>DB: Lock, kiểm version, encrypt, append, commit
    API->>Redis: INCR config version
    API-->>Admin: Last4 + version mới
    Worker->>Redis: Đọc version khi bắt đầu workflow
    Worker->>DB: Nạp active nếu version/TTL thay đổi
    Worker->>Worker: Giữ snapshot suốt workflow
```

Redis không tham gia transaction DB: nếu invalidation thất bại, TTL tối đa 15 giây bảo đảm tải lại; không rollback cấu hình đã commit vì lỗi Redis. Bảng rỗng dùng env. Mock/env override bỏ qua DB/Redis ở runtime. Chưa kiểm chứng SLA trên VM thật.

Giá admin (nếu có) là immutable ModelPricingOverride trong snapshot Settings/provider. Harness truyền quote qua quota port, recorder chỉ áp dụng khi canonical model khớp upstream và ghi version/rates. Không đọc active config lần nữa khi tính phí. Nếu không có quote/registry phù hợp: lưu token và metadata UNPRICED, ghi warning, không làm lỗi workflow. Bootstrap có thể key rỗng để admin cấu hình sau.
