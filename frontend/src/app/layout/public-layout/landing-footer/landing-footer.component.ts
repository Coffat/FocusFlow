import { ChangeDetectionStrategy, Component, input } from '@angular/core';
import { RouterLink } from '@angular/router';

export interface FooterLink {
  label: string;
  href: string;
}

@Component({
  selector: 'app-landing-footer',
  standalone: true,
  imports: [RouterLink],
  templateUrl: './landing-footer.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class LandingFooterComponent {
  readonly brandName = input<string>('FocusFlow');
  readonly copyrightText = input<string>(
    '© 2026 FocusFlow — Nền tảng lập lộ trình và điều phối tự học thông minh.'
  );
  readonly links = input<FooterLink[]>([
    { label: 'Trang chủ', href: '/' },
    { label: 'Cách hoạt động', href: '/how-it-works' },
    { label: 'Tính năng', href: '/features' },
    { label: 'Bảng giá', href: '/pricing' },
    { label: 'Hỏi đáp (FAQ)', href: '/faq' },
  ]);
}
