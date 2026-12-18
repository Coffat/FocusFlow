# FocusFlow SearXNG (tự host cục bộ)

Metasearch engine chạy trên máy host phục vụ `SearXNGGroundedResourceDiscoveryAdapter` (hỗ trợ `format=json`, đa ngôn ngữ VI/EN/JA).
Service chỉ lắng nghe trên `127.0.0.1:8888` (không bao giờ bind `0.0.0.0`), giới hạn RAM `256m`, và tắt `server.limiter` để tránh lỗi 429 khi backend FocusFlow gửi truy vấn theo đợt.

## Chạy cục bộ

```bash
cd tools/searxng
SEARXNG_SECRET=$(openssl rand -hex 32) docker compose up -d
```

Để tái sử dụng cùng một khóa giữa các lần `docker compose up -d`, có thể xuất biến môi trường trong shell hoặc lưu vào `tools/searxng/.env` cục bộ (đã nằm trong `.gitignore`).

> **Bảo mật:** Tuyệt đối **không** commit `SEARXNG_SECRET`, file `.env`, hay ghi cứng `secret_key` thật vào `settings.yml`.

Kiểm tra container và smoke-test JSON API:

```bash
docker compose ps
curl -s "http://127.0.0.1:8888/search?q=thong+tu+200+ke+toan&format=json" | head -c 500
```

Container backend (Docker Desktop) gọi tới `http://host.docker.internal:8888`.

Dừng service:

```bash
cd tools/searxng && docker compose down
```

## Public cho staging qua Cloudflare Tunnel

Áp dụng cùng mô hình bảo mật như `embed-staging.coftech.dev`:

1. **Cloudflare Tunnel (Public Hostname):** ánh xạ
   ```
   search-staging.coftech.dev -> http://127.0.0.1:8888
   ```
2. **Cloudflare WAF Custom Rule (IP Allowlist):** dùng **chung** rule allowlist IP của Azure VM staging (`65.52.181.197`) như `embed-staging.coftech.dev` — chặn mọi request không xuất phát từ `65.52.181.197` tới `search-staging.coftech.dev` (vì `server.limiter` đang tắt và không có auth lớp ứng dụng).

## Ghi chú cấu hình

- `settings.yml` dùng `use_default_settings: true`, chỉ bật `formats: [html, json]`, tắt `limiter` & `image_proxy`, giữ các engine ít CAPTCHA (`duckduckgo`, `bing`, `brave`, `wikipedia`, `startpage`) và tắt `google`.
- File `settings.yml` được mount read-only (`:ro`); mọi khóa bí mật truyền qua biến môi trường `SEARXNG_SECRET`.
