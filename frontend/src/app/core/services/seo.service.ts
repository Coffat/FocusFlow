import { DOCUMENT, Injectable, inject } from '@angular/core';
import { Meta, Title } from '@angular/platform-browser';
import { NavigationEnd, ResolveEnd, Router } from '@angular/router';
import seo from '../constants/seo-pages.json';

/**
 * Đồng bộ title/meta/canonical khi điều hướng trong SPA.
 * HTML ban đầu của các trang công khai do `scripts/generate-seo-pages.mjs` sinh từ cùng file JSON.
 * Mọi route không khai báo trong `seo-pages.json` đều là `noindex`.
 */
@Injectable({ providedIn: 'root' })
export class SeoService {
  private readonly router = inject(Router);
  private readonly title = inject(Title);
  private readonly meta = inject(Meta);
  private readonly document = inject(DOCUMENT);

  private currentPath: string | null = null;
  private pathChanged = false;

  /** Gọi một lần khi khởi động ứng dụng; service sống suốt vòng đời app nên không cần hủy đăng ký. */
  init(): void {
    this.router.events.subscribe((event) => {
      if (event instanceof ResolveEnd) {
        // Trước khi component mới được tạo: Workspace chụp lại title gốc trong constructor.
        const path = this.normalizePath(event.urlAfterRedirects);
        this.pathChanged = path !== this.currentPath;
        this.currentPath = path;
        this.applyIfPathChanged();
      } else if (event instanceof NavigationEnd) {
        // Sau khi component cũ bị hủy: Workspace khôi phục title cũ trong ngOnDestroy.
        this.applyIfPathChanged();
        this.pathChanged = false;
      }
    });
  }

  private applyIfPathChanged(): void {
    if (this.pathChanged && this.currentPath !== null) {
      this.apply(this.currentPath);
    }
  }

  private apply(path: string): void {
    const page = seo.pages.find((candidate) => candidate.path === path);
    if (!page) {
      this.title.setTitle(seo.defaultTitle);
      this.meta.updateTag({ name: 'robots', content: 'noindex' });
      this.document.head.querySelector('link[rel="canonical"]')?.remove();
      return;
    }

    const url = seo.siteUrl + page.path;
    this.title.setTitle(page.title);
    this.meta.updateTag({ name: 'robots', content: 'index, follow, max-image-preview:large' });
    this.meta.updateTag({ name: 'description', content: page.description });
    this.meta.updateTag({ property: 'og:title', content: page.title });
    this.meta.updateTag({ property: 'og:description', content: page.description });
    this.meta.updateTag({ property: 'og:url', content: url });
    this.setCanonical(url);
  }

  private setCanonical(url: string): void {
    let link = this.document.head.querySelector<HTMLLinkElement>('link[rel="canonical"]');
    if (!link) {
      link = this.document.createElement('link');
      link.rel = 'canonical';
      this.document.head.appendChild(link);
    }
    link.href = url;
  }

  private normalizePath(url: string): string {
    return url.split(/[?#]/)[0].replace(/\/+$/, '') || '/';
  }
}
