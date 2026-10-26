# FocusFlow Embedding Server (EmbeddingGemma-300m, tự host)

API embedding chạy trên máy host, thay cho Google AI Studio (không giới hạn quota, dữ liệu học liệu không rời máy).
Model `google/embeddinggemma-300m`: 308M tham số, 768 chiều (khớp cột `knowledge_chunks.embedding vector(768)`), đa ngôn ngữ.

## Cài đặt (một lần)

1. Model trên HuggingFace là **gated**: đăng nhập https://huggingface.co, mở trang
   https://huggingface.co/google/embeddinggemma-300m và bấm chấp nhận Gemma Terms of Use.
2. Đăng nhập HuggingFace trên máy (tạo token loại *Read* ở https://huggingface.co/settings/tokens):

   ```bash
   cd tools/embedding-server && uv run --python 3.12 hf auth login
   ```

3. Cài dependency: `uv sync --python 3.12`

## Chạy

```bash
tools/embedding-server/run.sh          # 127.0.0.1:8090, lần đầu tự tải weights (~1.2 GB)
curl -s localhost:8090/health
```

### Tự chạy khi đăng nhập macOS (launchd)

```bash
tools/embedding-server/install-launchd.sh            # cài + chạy ngay, tự khởi động lại nếu crash
tools/embedding-server/install-launchd.sh uninstall  # gỡ
tail -f ~/Library/Logs/focusflow-embedding-server.log
```

launchd không được đọc thư mục được macOS bảo vệ (`~/Documents`, `~/Desktop`, `~/Downloads`), nên script
chép server sang `~/.local/share/focusflow/embedding-server` và chạy từ đó. **Sửa `server.py` hoặc dependency
thì chạy lại script** để cập nhật bản chép.

Container backend (Docker Desktop) gọi tới `http://host.docker.internal:8090`. Cấu hình trong `.env`:

```
EMBEDDING_PROVIDER=local
EMBEDDING_MODEL=google/embeddinggemma-300m
EMBEDDING_BASE_URL=http://host.docker.internal:8090
EMBEDDING_DIMENSIONS=768
```

Sau khi đổi model, embed lại dữ liệu cũ (vector của hai model khác nhau không so sánh được):

```bash
cd backend && PYTHONPATH=. uv run python scripts/reembed_knowledge_chunks.py           # xem số chunk cần làm
cd backend && PYTHONPATH=. uv run python scripts/reembed_knowledge_chunks.py --apply   # thực hiện
```

## API

- `POST /v1/embeddings` — `{"input": str | [str], "task_type": "RETRIEVAL_QUERY" | "RETRIEVAL_DOCUMENT" | null}`,
  trả về dạng OpenAI (`data[i].embedding`, đã chuẩn hóa L2). `task_type` chọn prompt query/document của EmbeddingGemma.
- `GET /health` — model, số chiều, thiết bị (`mps` trên Apple Silicon).

Giới hạn mặc định: 256 input/request, 8000 ký tự/input (`EMBEDDING_SERVER_MAX_INPUTS`, `EMBEDDING_SERVER_MAX_CHARS`).

## Ghi chú

- Ollama 0.40.x không nạp được `embeddinggemma` (lỗi `wrong number of tensors; expected 316, got 314`), vì vậy dùng `sentence-transformers`.
- Test hợp đồng API (không cần tải weights): `uv run --python 3.12 pytest -q test_server.py`.
