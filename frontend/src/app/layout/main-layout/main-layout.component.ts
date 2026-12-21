import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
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

  readonly isFullCanvas = toSignal(
    this.router.events.pipe(
      filter((event): event is NavigationEnd => event instanceof NavigationEnd),
      map(() => readFullCanvasFlag(this.activatedRoute.snapshot)),
    ),
    { initialValue: readFullCanvasFlag(this.activatedRoute.snapshot) },
  );
}
