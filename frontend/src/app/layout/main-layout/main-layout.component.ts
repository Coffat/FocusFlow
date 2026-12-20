import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  ActivatedRoute,
  ActivatedRouteSnapshot,
  NavigationEnd,
  Router,
  RouterOutlet,
} from '@angular/router';
import { filter, map } from 'rxjs';
import { AppNavbarComponent } from './app-navbar/app-navbar.component';
import { AppFooterComponent } from './app-footer/app-footer.component';

function readFullCanvasFlag(snapshot: ActivatedRouteSnapshot): boolean {
  let cursor: ActivatedRouteSnapshot | null = snapshot;
  while (cursor) {
    if (cursor.data['fullCanvas'] === true) {
      return true;
    }
    cursor = cursor.firstChild;
  }
  return false;
}

@Component({
  selector: 'app-main-layout',
  standalone: true,
  imports: [RouterOutlet, AppNavbarComponent, AppFooterComponent],
  templateUrl: './main-layout.component.html',
  styleUrl: './main-layout.component.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class MainLayoutComponent {
  private readonly router = inject(Router);
  private readonly activatedRoute = inject(ActivatedRoute);

  private readonly currentUrl = toSignal(
    this.router.events.pipe(
      filter((event): event is NavigationEnd => event instanceof NavigationEnd),
      map((event) => event.urlAfterRedirects || event.url),
    ),
    { initialValue: this.router.url },
  );

  readonly isFullCanvas = toSignal(
    this.router.events.pipe(
      filter((event): event is NavigationEnd => event instanceof NavigationEnd),
      map(() => readFullCanvasFlag(this.activatedRoute.snapshot)),
    ),
    { initialValue: readFullCanvasFlag(this.activatedRoute.snapshot) },
  );

  readonly isFocusWorkspace = computed<boolean>(() =>
    this.currentUrl().split('?')[0].startsWith('/workspace'),
  );

  readonly containerClasses = computed<string>(() => {
    const base =
      'main-layout-container flex flex-col bg-[var(--surface)] text-[var(--on-surface)] selection:bg-emerald-100 selection:text-emerald-900';
    if (this.isFullCanvas()) {
      return `${base} pt-3 sm:pt-4 h-dvh overflow-hidden relative`;
    }
    if (this.isFocusWorkspace()) {
      return `${base} min-h-dvh`;
    }
    return `${base} pt-3 sm:pt-4 min-h-dvh`;
  });

  readonly mainClasses = computed<string>(() => {
    if (this.isFullCanvas()) {
      return 'absolute inset-0 flex flex-col min-h-0';
    }
    return this.isFocusWorkspace() ? 'flex-1' : 'flex-1 pb-8';
  });
}
