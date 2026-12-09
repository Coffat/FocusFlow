# Nhật ký sử dụng AI

## 03/12/2026 • Đợt cải tiến Rubric CNPM v2

Codex hỗ trợ đối chiếu kế hoạch refactor với mã nguồn, bổ sung test hồi quy, sửa lỗi và chạy cổng chất lượng cục bộ. Yêu cầu đầu vào gồm sáu lỗi BUG-W4, giữ schema hiện tại, dùng mock AI trong CI và giữ các quyết định cần duyệt trước các thay đổi bên ngoài repo.

| Đề xuất hoặc giả định đã kiểm | Kết quả thực tế | Bằng chứng |
|---|---|---|
| Baseline có 13 file được đánh dấu xóa | Working tree lúc bắt đầu có 12 file tài liệu ở trạng thái `D` | `git status --short` tại `ebe5467` |
| Chép cấu hình `@defer` từ Landing | Dùng `Manual` và render đầy đủ các block giúp test điều khiển việc tải | 19 test FAQ, Features và How It Works |
| Tăng coverage bằng test factory | Bổ sung test factory, thứ tự khởi tạo và nhánh solver để đo được 95,74% tổng hợp | Báo cáo coverage backend |
| Dashboard response tên `DashboardSummaryResponse` | OpenAPI sinh `DashboardSummaryResponseDTO` | `scripts/check-api-contract.sh` |
| Danh sách nợ kỹ thuật có 29 file | Kiểm kê mã viết tay ở working tree cho 28 file trên 1.000 dòng | [Tech Debt Register](engineering/tech-debt-register.md) |
| Workflow v2 đã ghi JSON khi chạy module | Module trước đây định nghĩa dữ liệu nhưng chưa in báo cáo; bổ sung đầu ra gồm 120 kịch bản | `backend/tests/ai_evals/golden_ai_workflows_v2.py` |

Các điểm trên ghi nhận sai lệch cụ thể giữa kế hoạch, đề xuất triển khai và repo. Chỉ ghi tên người review và hash khi có review và commit thực tế trên GitHub.

## Kiểm soát đầu ra

| Giai đoạn | Kiểm soát |
|---|---|
| Phạm vi | Đối chiếu SRS và mô tả lỗi trước khi sửa nghiệp vụ |
| Thiết kế | Kiểm ranh giới bounded context và hợp đồng dữ liệu |
| Hồi quy | Tái hiện trước khi vá, chạy lại đúng ca sau thay đổi |
| Chất lượng | Ruff, mypy, import-linter, Angular compiler, lint và Vitest |
| AI | Golden eval offline, kiểm quota và dữ liệu đầu vào theo từng tính năng |
| Phát hành | Bổ sung review chéo, smoke trên VPS và UAT theo bằng chứng phát sinh |

Mock AI phục vụ demo và CI. Các chỉ số đo năng lực Gemini từ thực nghiệm trước cần ghi rõ model, gateway, cấu hình, nguồn chi phí và điều kiện tái lập trong báo cáo thực nghiệm.

## 04/12/2026 • Thực thi plan Rubric 3 ngày — đợt offline

Prompt chính: “tiến hành thực hiện plan docs/engineering/codex-plan-rubric-3-ngay.md”. Công cụ: Codex. Baseline đọc được: `f8021e7ca760040db846b564f48d00e09806e43c`; working tree đã có nhiều thay đổi trước đợt này. Đây là hash baseline, **không phải commit sửa lỗi**. Phiên chỉ đọc `.git`, chưa tạo nhánh/commit/PR.

| WP | Phần Codex tạo/sửa | Phần người sửa/review | Kiểm chứng / lỗi phát hiện | Commit sửa |
|---|---|---|---|---|
| WP1 (một phần) | Dockerfile frozen lock + config prod trong image; perf median và tách coverage gate | Chưa có review | Ruff/mypy/import-linter xanh; perf xanh; suite 1.205 passed/11 failed do không truy cập DB/Redis, coverage 95,45%; E2E chưa chạy | Chưa commit |
| WP4 (chuẩn bị) | Script az, cloud-init, Caddyfile, README, 6 tests với stub | H3 chưa chạy provision | 6/6 tests xanh; YAML và bootstrap bash syntax hợp lệ. Không phải kiểm thử Azure thật | Chưa commit |
| WP8 (chuẩn bị) | Protocol/tasks/SUS/consent, CSV rỗng, report template, compute_metrics + 11 tests; nhãn dữ liệu mô phỏng | H7/H8 chưa cung cấp Form gốc hoặc quan sát người thật | 11/11 tests FIXTURE xanh; không tạo dữ liệu thực nghiệm. Không đọc được Form qua web nên chưa chép Q01–Q11 | Chưa commit |
| WP10 (một phần) | Index 12 hồ sơ, chỗ đặt ảnh, collect.sh + 4 tests | Chưa có ảnh/run ID thật để đối soát | 4/4 tests FIXTURE xanh; lần thu metadata thực tế ghi UNAVAILABLE, không thay bằng 0 | Chưa commit |

Đối soát phát hiện: prod compose vẫn fallback Gemini 3.8 trong khi plan/config yêu cầu Hydrogen. Chưa deploy hoặc đổi model; cần giải quyết trước WP3/WP5. Chưa bổ sung bảng ≥5 lỗi đã sửa có hash cho WP9: không có commit mới và không dùng hash baseline giả làm hash sửa lỗi.

## 04/12/2026 • Tiếp tục phần còn lại

Prompt: “Tiến hành nốt phần còn lại”. Công cụ: Codex. Phần người review/sửa: **chưa được xác nhận**, không ghi thay tên thành viên. Chưa tạo commit/PR vì .git vẫn chỉ đọc và working tree chứa thay đổi có sẵn của người dùng.

| WP | Phần AI tạo/sửa | Kiểm soát thực tế | Commit sửa |
|---|---|---|---|
| WP1 | Sửa 18 test FE còn kỳ vọng nhãn kỹ thuật/toast cũ theo UI hiện hữu; giữ số test và hành vi sản phẩm | 950 test cũ xanh, 5 test admin mới xanh; không quay lại đưa UC/mã lỗi vào UI để thỏa test | Chưa commit |
| WP2 | Gitleaks, dependency audit, Trivy, jscpd trong quality.yml; allowlist đúng chuỗi đã che | actionlint xanh; scan local 15 findings/184 commits, không tuyên bố sạch hoặc che finding thật | Chưa commit |
| WP3 | Image scan → artifact → publish đúng image đã scan, tags SHA và staging; compose image/build, bỏ bind config prod đã bake | Compose config hợp lệ local/registry; chưa build/push GHCR | Chưa commit |
| WP5 | Deploy/rollback, renderer JSON stdin/file 600, cron backup, sửa restore DATABASE_URL và tên DB | 9 test deployment + 4 test restore FIXTURE; restore đã tái hiện hai lỗi trước sửa | Chưa commit |
| WP6 | Domain/use case/repository/migration/API, runtime resolver/snapshot, UI admin, OpenAPI types | Unit/API/mock/encryption/cache/409 tests; test PostgreSQL thật bị connection refused; giá model chờ H5b | Chưa commit |
| WP7 | Runbook, proposal ADR-006, pipeline mapping, deployment PUML/DOT và SVG Graphviz | Mô tả đúng 4 service + migrate; chưa có diễn tập người thứ hai | Chưa commit |
| WP9 | Proposal sửa trích dẫn và log kiểm soát AI | Nguồn gốc lỗi học thuật theo audit; trạng thái bên dưới; không tự sửa ADR/SRS | Chưa commit |
| WP10 | Thu metadata thật, kiểm review không tự review/bot, đếm success status deployment, pin hostname github.com | Có snapshot cũ hoàn chỉnh; lượt mới từng bị approval review chặn unexpected host, đã pin host và kiểm bằng stub; không dùng snapshot chưa đầy đủ làm kết luận | Chưa commit |

### Sai sót đầu ra AI đã phát hiện và cách kiểm soát

| Lỗi | Phát hiện / nguyên nhân | Sửa hoặc trạng thái | Commit sửa |
|---|---|---|---|
| Probe admin ban đầu gọi generate_structured ngoài harness | AST boundary test chặn; triển khai mới chưa dùng entry point chuẩn | Đã chuyển qua AIExecutionManager, no learner quota theo scope admin | Chưa commit |
| Probe ban đầu có inline system prompt | Test prompts.lock chặn; thiếu provenance prompt | Đã tạo registry shared system prompt, cập nhật lock/inventory từ 10 lên 11; không nới detector | Chưa commit |
| Đổi factory LLM thành async nhưng fallback Taskiq resolver chưa await | mypy phát hiện Coroutine thay LLMProviderPort | Resolver await cả default/override; tests và strict typing kiểm lại | Chưa commit |
| Test dùng Settings phụ thuộc env rồi khẳng định default model | Test thất bại với giá trị khác từ môi trường; lẫn cấu hình hiệu lực với field default | Test snapshot truyền model rõ ràng; không sửa .env thật để làm test xanh | Chưa commit |
| API validation có thể echo input secret | Review default FastAPI validation response; api_key vượt giới hạn có thể nằm trong input lỗi | Route class làm sạch 422; regression test không để chuỗi key xuất hiện ở response | Chưa commit |
| Lưu cấu hình lần đầu với key trống có thể làm mất key env | Review nhánh không có bản ghi trước; thiếu fallback ở lần lưu đầu | Giữ key env khi không có row; test riêng xác nhận key được giữ và không nằm trong response | Chưa commit |
| RFC 5545 gán sai tác giả | Audit RISK-W1-01, đối chiếu header RFC Editor | Proposal dùng Desruisseaux; tài liệu gốc chưa sửa | Chưa sửa |
| DOI Science sai aau/aav | Audit RISK-W1-02; DOI không mở được trong phiên | Chờ đọc primary full text trước sửa số liệu | Chưa sửa |
| SO 2023 bị gán sai 73,7% | Audit RISK-W1-03; trang SO chính thức ghi 80% học qua online resources | Proposal đối soát; tài liệu gốc chưa sửa | Chưa sửa |
| 23m15s bị gán CHI'05 | Audit RISK-W1-03; chưa đọc full paper trong phiên | Đánh dấu chưa xác minh, không thay nguồn tùy tiện | Chưa sửa |
| Fernet được gọi AES-256-GCM | Audit và docs cryptography: AES-128-CBC + HMAC-SHA256 | Proposal sửa ADR-008; chưa thay nội dung ADR gốc | Chưa sửa |

Các lỗi học thuật được audit ghi là ảo giác AI nhưng không đủ provenance để gán công cụ sinh ban đầu. Chưa đạt tiêu chí ≥5 lỗi **đã sửa có commit hash**; kiểm git cat-file -e SHA^{commit} sau khi có commit thật, không điền hash baseline thay thế.

### Review đầu ra trước phát hành

- Đối chiếu yêu cầu và API generated type; check-api-contract.sh không có drift.
- Strict typing và import boundaries; AST tests bắt call LLM ngoài harness; prompt registry/lock giữ provenance.
- Secret scan full history, dependency scan và image scan là gate; không thêm baseline che secret thật. Kiểm giấy phép công cụ/action trước sử dụng; chưa có báo cáo license toàn bộ dependency.
- Prompt probe không mang dữ liệu người học; không gửi key/PII vào prompt. Structured logger redact api_key/ciphertext. Không dùng raw lỗi SDK trong response.
- Thực nghiệm offline là FIXTURE, không đổi thành dữ liệu khảo sát; mọi metric thật phải có nguồn.
- Người khác review PR, rồi CI/staging smoke/rollback/monitor thật. Các bước này chưa được thay bằng kết quả mock.

### WP6.7 — quyết định UNPRICED (04/12/2026)

Người dùng chọn cho lưu model chưa có giá. Đã tách registry domain, sửa Hydrogen Standard theo nguồn Google, thêm optional admin quote và migration 0022, giữ quote theo workflow, không chuyển giá sang model upstream khác. Ba test mới tái hiện bug trước sửa đều đỏ; sau sửa xanh. Phát hiện thêm hai test cũ đang bảo vệ chính giá Hydrogen sai và fallback model trống; đã sửa kỳ vọng theo yêu cầu mới, không bỏ test. Review tiếp phát hiện checkpoint dùng model chưa có giá phải vẫn là zero-cost cache đã biết; thêm regression, summary không gán checkpoint thành missing cost. Bootstrap renderer/compose nhận key rỗng, không đụng .env thật. Chưa có commit vì .git read-only; chưa có LLM call/hóa đơn hoặc DB migration thật.

Review WP6.7 phát hiện dashboard admin còn SUM trực tiếp estimated_cost_usd, có thể che UNPRICED bằng placeholder 0 dù helper summary đã sửa. Đã sửa SQL aggregate/port/DTO/UI, thêm cảnh báo tổng chưa đầy đủ, giữ token/call. Thêm test use case/UI và kịch bản PostgreSQL tách schema; chưa coi test DB này là đã chạy khi Docker chưa có socket.
