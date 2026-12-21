import { ChangeDetectionStrategy, Component } from '@angular/core';
import { RouterLink } from '@angular/router';

@Component({
  selector: 'ff-terms-of-service',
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
              data-testid="terms-draft-badge"
            >
              [Bản nháp — chờ rà soát pháp lý]
            </span>
          </div>

          <div class="space-y-2">
            <p class="text-[13px] font-medium tabular-nums text-[var(--primary)]">
              Phiên bản: 2026-12-v1 • Cập nhật lần cuối: 19/12/2026
            </p>
            <h1 class="text-[28px] sm:text-4xl font-semibold leading-[1.22] tracking-[-0.02em]">
              Điều khoản dịch vụ
            </h1>
            <p class="text-sm sm:text-base text-[var(--on-surface-variant)] leading-relaxed">
              Vui lòng đọc kỹ các điều khoản này trước khi đăng ký và sử dụng nền tảng quản lý học
              tập FocusFlow do <strong>TODO(legal): Tên đơn vị vận hành</strong> cung cấp.
            </p>
          </div>
        </header>

        <main class="space-y-6 text-sm sm:text-base leading-relaxed">
          <section class="rounded-2xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-6 space-y-3">
            <h2 class="text-xl font-semibold">1. Điều kiện sử dụng &amp; Độ tuổi tối thiểu</h2>
            <p class="text-[var(--on-surface-variant)]">
              Bạn phải từ <strong>đủ 16 tuổi trở lên</strong> để tạo tài khoản và sử dụng FocusFlow.
              Khi xác nhận đăng ký hoặc hoàn tất đồng ý sau khi đăng nhập Google SSO, bạn cam kết
              rằng thông tin độ tuổi cung cấp là trung thực.
            </p>
          </section>

          <section class="rounded-2xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-6 space-y-3">
            <h2 class="text-xl font-semibold">2. Bản chất đề xuất của AI (Không tự động áp dụng)</h2>
            <ul class="list-disc pl-5 space-y-1.5 text-[var(--on-surface-variant)]">
              <li>Mọi lộ trình, nhiệm vụ và lịch học do AI tạo ra chỉ là <strong>bản nháp (DRAFT)</strong> mang tính tham khảo.</li>
              <li>FocusFlow <strong>không tự động áp dụng</strong> thay đổi vào lịch học chính thức và <strong>không tự dời</strong> nhiệm vụ quá hạn khi chưa có xác nhận rõ ràng từ bạn.</li>
              <li>Bạn chịu trách nhiệm xem xét, điều chỉnh và bấm xác nhận Áp dụng đối với kế hoạch học tập của mình.</li>
            </ul>
          </section>

          <section class="rounded-2xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-6 space-y-3">
            <h2 class="text-xl font-semibold">3. Quy tắc sử dụng hợp lệ</h2>
            <ul class="list-disc pl-5 space-y-1.5 text-[var(--on-surface-variant)]">
              <li>Không sử dụng nền tảng cho mục đích trái pháp luật, phát tán mã độc, hoặc lạm dụng hạn ngạch API/AI.</li>
              <li>Không cố ý vượt qua cơ chế kiểm soát truy cập, xác thực, hoặc bảo vệ dữ liệu của hệ thống.</li>
              <li>Giữ bí mật thông tin đăng nhập và liên kết đồng bộ lịch WebCal của cá nhân bạn.</li>
            </ul>
          </section>

          <section class="rounded-2xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-6 space-y-3">
            <h2 class="text-xl font-semibold">4. Bảo vệ dữ liệu cá nhân</h2>
            <p class="text-[var(--on-surface-variant)]">
              Việc thu thập, xử lý và bảo vệ dữ liệu cá nhân tuân thủ
              <a routerLink="/privacy" class="underline text-[var(--primary)]">
                Chính sách bảo vệ dữ liệu cá nhân
              </a>
              của FocusFlow theo Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15 và Nghị định
              356/2025/NĐ-CP.
            </p>
          </section>

          <section class="rounded-2xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-6 space-y-3">
            <h2 class="text-xl font-semibold">5. Xóa tài khoản &amp; Chấm dứt sử dụng</h2>
            <p class="text-[var(--on-surface-variant)]">
              Bạn có quyền ngừng sử dụng và xóa vĩnh viễn tài khoản bất kỳ lúc nào tại mục
              <a routerLink="/settings" [queryParams]="{ tab: 'security' }" class="underline text-[var(--primary)]">
                Cài đặt → Bảo mật &amp; Quyền riêng tư
              </a>
              bằng cách xác thực mật khẩu hiện tại hoặc mã OTP 6 chữ số gửi qua email. Trước khi
              xóa, bạn có thể xuất toàn bộ dữ liệu cá nhân dạng JSON.
            </p>
          </section>

          <section class="rounded-2xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-6 space-y-3">
            <h2 class="text-xl font-semibold">6. Liên hệ hỗ trợ &amp; pháp lý</h2>
            <p class="text-[var(--on-surface-variant)]">
              Mọi thắc mắc liên quan đến Điều khoản dịch vụ vui lòng gửi về
              <a href="mailto:privacy@focusflow.example" class="underline text-[var(--primary)]">
                privacy&#64;focusflow.example
              </a>.
              <br />
              <span class="text-xs">
                [Bản nháp — chờ rà soát pháp lý] Các điều khoản về giải quyết tranh chấp và thời hạn
                phản hồi chính thức sẽ được cập nhật sau khi hoàn tất rà soát pháp lý.
              </span>
            </p>
          </section>
        </main>

        <footer class="pt-4 border-t border-[var(--outline-variant)] flex items-center justify-between flex-wrap gap-3 text-xs text-[var(--on-surface-variant)]">
          <span>TODO(legal): Tên đơn vị vận hành • privacy&#64;focusflow.example</span>
          <a routerLink="/privacy" class="underline hover:text-[var(--on-surface)]">Xem Chính sách bảo vệ dữ liệu cá nhân</a>
        </footer>
      </div>
    </div>
  `,
})
export class TermsOfServiceComponent {}
