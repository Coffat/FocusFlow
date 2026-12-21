import { ChangeDetectionStrategy, Component } from '@angular/core';
import { RouterLink } from '@angular/router';

@Component({
  selector: 'ff-privacy-policy',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink],
  template: `
    <div class="min-h-screen bg-[var(--surface)] text-[var(--on-surface)] py-8 px-4 sm:px-6 lg:px-8">
      <div class="max-w-4xl mx-auto space-y-8">
        <header class="space-y-4">
          <div class="flex items-center justify-between gap-4 flex-wrap">
            <a
              routerLink="/"
              class="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] hover:bg-[var(--surface-container-low)] text-xs font-medium text-[var(--on-surface-variant)] hover:text-[var(--on-surface)] transition-colors"
            >
              <span aria-hidden="true">←</span>
              <span>Về trang chủ</span>
            </a>
            <span
              class="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium border border-amber-500/40 bg-amber-500/10 text-amber-800 dark:text-amber-300"
              data-testid="privacy-draft-badge"
            >
              [Bản nháp — chờ rà soát pháp lý]
            </span>
          </div>

          <div class="space-y-2">
            <p class="text-[13px] font-medium tabular-nums text-[var(--primary)]">
              Phiên bản: 2026-12-v1 • Cập nhật lần cuối: 19/12/2026
            </p>
            <h1 class="text-[28px] sm:text-4xl font-semibold leading-[1.22] tracking-[-0.02em]">
              Chính sách bảo vệ dữ liệu cá nhân
            </h1>
            <p class="text-sm sm:text-base text-[var(--on-surface-variant)] leading-relaxed">
              Chính sách này mô tả cách FocusFlow thu thập, sử dụng, lưu trữ, chuyển giao và bảo vệ
              dữ liệu cá nhân của bạn theo
              <strong>Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15</strong>,
              <strong>Nghị định 356/2025/NĐ-CP</strong> (thay thế Nghị định 13/2023/NĐ-CP), và các
              quy định liên quan tại <strong>Nghị định 330</strong>.
            </p>
          </div>
        </header>

        <main class="space-y-6 text-sm sm:text-base leading-relaxed">
          <section class="rounded-2xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-6 space-y-3">
            <h2 class="text-xl font-semibold">1. Bên kiểm soát dữ liệu &amp; Liên hệ</h2>
            <ul class="list-disc pl-5 space-y-1.5 text-[var(--on-surface-variant)]">
              <li>
                Đơn vị vận hành: <strong class="text-[var(--on-surface)]">TODO(legal): Tên đơn vị vận hành</strong>
              </li>
              <li>
                Email liên hệ về quyền riêng tư:
                <a href="mailto:privacy@focusflow.example" class="underline text-[var(--primary)]">
                  privacy&#64;focusflow.example
                </a>
              </li>
              <li>
                Độ tuổi tối thiểu: Dịch vụ chỉ dành cho người dùng từ <strong>đủ 16 tuổi trở lên</strong>.
              </li>
            </ul>
          </section>

          <section class="rounded-2xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-6 space-y-3">
            <h2 class="text-xl font-semibold">2. Dữ liệu cá nhân được thu thập</h2>
            <ul class="list-disc pl-5 space-y-1.5 text-[var(--on-surface-variant)]">
              <li><strong>Thông tin tài khoản:</strong> họ tên, địa chỉ email, múi giờ, gói dịch vụ, thời điểm xác nhận đồng ý và độ tuổi 16+.</li>
              <li><strong>Thông tin xác thực:</strong> mật khẩu (chỉ lưu dạng băm Argon2id), thông tin phiên đăng nhập qua cookie HttpOnly JWT, mã liên kết Google SSO (nếu sử dụng).</li>
              <li><strong>Dữ liệu học tập:</strong> mục tiêu, lộ trình, nhiệm vụ, lịch rảnh, lịch học, phiên học Pomodoro, ghi chú/Key Takeaways, và kết quả Prove Mode.</li>
              <li><strong>Hồ sơ người học &amp; bộ nhớ AI:</strong> sở thích học tập, các mục ghi nhớ học tập (bạn có thể xem, sửa, từ chối hoặc xóa bất kỳ lúc nào).</li>
              <li><strong>Dữ liệu kỹ thuật &amp; vận hành:</strong> nhật ký sử dụng AI (đã ẩn danh/khử PII), trạng thái thông báo và giao dịch thanh toán (nếu nâng cấp Premium).</li>
            </ul>
          </section>

          <section class="rounded-2xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-6 space-y-3">
            <h2 class="text-xl font-semibold">3. Mục đích xử lý dữ liệu</h2>
            <ul class="list-disc pl-5 space-y-1.5 text-[var(--on-surface-variant)]">
              <li>Cung cấp tính năng cốt lõi: tạo lộ trình học, lập lịch học tối ưu, theo dõi phiên học tập trung và đồng bộ lịch cá nhân.</li>
              <li>Cá nhân hóa trải nghiệm học tập bằng AI (chỉ khi bạn bật tùy chọn <span class="font-medium text-[var(--on-surface)]">Cá nhân hóa AI &amp; bộ nhớ học tập</span>).</li>
              <li>Đảm bảo an toàn hệ thống, ngăn chặn gian lận, kiểm toán truy cập quản trị (mọi thao tác xem PII của quản trị viên đều bắt buộc nhập lý do và ghi nhật ký).</li>
              <li>Phân tích cải thiện sản phẩm ẩn danh (chỉ thực hiện khi bạn chủ động đồng ý ở mục tùy chọn).</li>
            </ul>
          </section>

          <section class="rounded-2xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-6 space-y-3">
            <h2 class="text-xl font-semibold">4. Chuyển dữ liệu cá nhân ra nước ngoài</h2>
            <p class="text-[var(--on-surface-variant)]">
              Để vận hành hạ tầng đám mây và các tính năng suy luận AI, một phần dữ liệu (đã áp dụng
              lớp che giấu PII trước khi gửi đến LLM) có thể được xử lý trên các máy chủ đặt ngoài
              lãnh thổ Việt Nam:
            </p>
            <ul class="list-disc pl-5 space-y-1.5 text-[var(--on-surface-variant)]">
              <li><strong>Microsoft Azure</strong> (khu vực <code>eastasia</code> — Hồng Kông): hạ tầng lưu trữ và vận hành dịch vụ.</li>
              <li><strong>Nhà cung cấp mô hình AI (Google Gemini, OpenAI, Anthropic)</strong>: xử lý ngữ cảnh học tập đã khử thông tin định danh cá nhân (email, họ tên, mã người dùng) để sinh đề xuất lộ trình và phản hồi học tập.</li>
            </ul>
          </section>

          <section class="rounded-2xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-6 space-y-3">
            <h2 class="text-xl font-semibold">5. Thời hạn lưu trữ dữ liệu (Retention TTL)</h2>
            <div class="overflow-x-auto">
              <table class="w-full text-left text-sm border-collapse">
                <thead>
                  <tr class="border-b border-[var(--outline-variant)] text-[var(--on-surface)]">
                    <th class="py-2 pr-4 font-semibold">Loại dữ liệu</th>
                    <th class="py-2 pr-4 font-semibold">Thời hạn lưu trữ</th>
                  </tr>
                </thead>
                <tbody class="text-[var(--on-surface-variant)] divide-y divide-[var(--outline-variant)]/50">
                  <tr>
                    <td class="py-2 pr-4">Thông báo hệ thống (<code>notifications</code>)</td>
                    <td class="py-2 pr-4 tabular-nums">90 ngày</td>
                  </tr>
                  <tr>
                    <td class="py-2 pr-4">Lịch sử chạy luồng AI (<code>workflow_runs</code>)</td>
                    <td class="py-2 pr-4 tabular-nums">90 ngày</td>
                  </tr>
                  <tr>
                    <td class="py-2 pr-4">Nội dung câu trả lời làm rõ mục tiêu (clarification text)</td>
                    <td class="py-2 pr-4 tabular-nums">30 ngày</td>
                  </tr>
                  <tr>
                    <td class="py-2 pr-4">Nhật ký hạn ngạch &amp; sử dụng AI (<code>ai_usage_logs</code>)</td>
                    <td class="py-2 pr-4 tabular-nums">365 ngày</td>
                  </tr>
                </tbody>
              </table>
            </div>
            <p class="text-xs text-[var(--on-surface-variant)]">
              [Bản nháp — chờ rà soát pháp lý] Các thời hạn phản hồi yêu cầu theo luật định sẽ được
              cập nhật chính thức sau khi hoàn tất rà soát pháp lý.
            </p>
          </section>

          <section class="rounded-2xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-6 space-y-3">
            <h2 class="text-xl font-semibold">6. Quyền của chủ thể dữ liệu</h2>
            <p class="text-[var(--on-surface-variant)]">
              Bạn có thể thực thi trực tiếp các quyền sau trong mục
              <a routerLink="/settings" [queryParams]="{ tab: 'security' }" class="underline text-[var(--primary)]">
                Cài đặt → Bảo mật &amp; Quyền riêng tư
              </a>:
            </p>
            <ul class="list-disc pl-5 space-y-1.5 text-[var(--on-surface-variant)]">
              <li><strong>Quyền xem &amp; chỉnh sửa:</strong> cập nhật họ tên, múi giờ và thông tin học tập.</li>
              <li><strong>Quyền xuất dữ liệu:</strong> tải xuống toàn bộ dữ liệu cá nhân dạng JSON.</li>
              <li><strong>Quyền rút lại đồng ý:</strong> bật/tắt cá nhân hóa AI, phân tích sản phẩm, và xem lịch sử đồng ý.</li>
              <li><strong>Quyền hạn chế xử lý:</strong> kích hoạt chế độ hạn chế xử lý dữ liệu cá nhân bất kỳ lúc nào.</li>
              <li><strong>Quyền xóa dữ liệu &amp; xóa tài khoản:</strong> xóa toàn bộ bộ nhớ AI hoặc xóa vĩnh viễn tài khoản bằng mật khẩu hiện tại hoặc mã OTP 6 chữ số gửi qua email.</li>
            </ul>
          </section>

          <section id="bao-mat" class="rounded-2xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-6 space-y-3 scroll-mt-6">
            <h2 class="text-xl font-semibold">7. Biện pháp bảo mật kỹ thuật</h2>
            <ul class="list-disc pl-5 space-y-1.5 text-[var(--on-surface-variant)]">
              <li><strong>Mật khẩu:</strong> băm an toàn bằng thuật toán <strong>Argon2id</strong>.</li>
              <li><strong>Xác thực phiên:</strong> sử dụng <strong>JWT lưu trong cookie HttpOnly</strong>, không lưu token trong <code>localStorage</code>.</li>
              <li><strong>Mã hóa token tích hợp:</strong> OAuth token lịch Google được mã hóa đối xứng bằng <strong>Fernet</strong> trước khi lưu trữ.</li>
              <li><strong>Truyền tải an toàn:</strong> toàn bộ giao tiếp được bảo vệ bằng <strong>TLS</strong>.</li>
              <li><strong>Che giấu PII trước khi gọi LLM:</strong> hệ thống tự động lọc/ẩn email và thông tin định danh cá nhân trước khi gửi ngữ cảnh sang nhà cung cấp AI.</li>
              <li><strong>WebCal an toàn:</strong> liên kết đồng bộ lịch chỉ lưu mã băm SHA-256 trên máy chủ.</li>
            </ul>
          </section>
        </main>

        <footer class="pt-4 border-t border-[var(--outline-variant)] flex items-center justify-between flex-wrap gap-3 text-xs text-[var(--on-surface-variant)]">
          <span>TODO(legal): Tên đơn vị vận hành • privacy&#64;focusflow.example</span>
          <a routerLink="/terms" class="underline hover:text-[var(--on-surface)]">Xem Điều khoản dịch vụ</a>
        </footer>
      </div>
    </div>
  `,
})
export class PrivacyPolicyComponent {}
