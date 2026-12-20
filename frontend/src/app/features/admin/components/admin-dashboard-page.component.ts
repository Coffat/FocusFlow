import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  OnInit,
  computed,
  inject,
  signal,
} from '@angular/core';
import { filter } from 'rxjs';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { HttpErrorResponse } from '@angular/common/http';
import { IsActiveMatchOptions, NavigationEnd, Router, RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import {
  LucideAngularModule,
  Activity,
  ArrowUpRight,
  ChartColumn,
  ChevronDown,
  LogOut,
  Menu,
  ShieldCheck,
  SlidersHorizontal,
  Users,
  Wallet,
  Package,
  X,
} from 'lucide-angular';
import { AuthService } from '../../../core/services/auth.service';
import { AdminStatusService } from '../services/admin-status.service';

@Component({
  selector: 'app-admin-dashboard-page',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, RouterLinkActive, RouterOutlet, LucideAngularModule],
  templateUrl: './admin-dashboard-page.component.html',
  styleUrl: './admin-dashboard-page.component.scss',
})
export class AdminDashboardPageComponent implements OnInit {
  private readonly adminStatusService = inject(AdminStatusService);
  private readonly destroyRef = inject(DestroyRef);
  private readonly router = inject(Router);

  readonly auth = inject(AuthService);
  readonly loading = signal<boolean>(true);
  readonly forbidden = signal<boolean>(false);
  readonly errorMessage = signal<string | null>(null);
  readonly menuOpen = signal(false);
  readonly operationsOpen = signal(true);
  readonly aiSystemOpen = signal(true);

  readonly icons = {
    ArrowUpRight,
    ChevronDown,
    LogOut,
    Menu,
    ShieldCheck,
    X,
  };

  readonly activeLinkOptions: IsActiveMatchOptions = {
    paths: 'exact', queryParams: 'ignored', fragment: 'ignored', matrixParams: 'ignored',
  };

  readonly overviewLink = {
    path: '/admin',
    label: 'Tổng quan',
    icon: ChartColumn,
  };

  readonly operationLinks = [
    { path: '/admin/users', label: 'Người dùng', icon: Users },
    { path: '/admin/plans', label: 'Gói đăng ký', icon: Package },
    { path: '/admin/billing', label: 'Thanh toán', icon: Wallet },
  ];

  readonly aiSystemLinks = [
    { path: '/admin/telemetry', label: 'Giám sát', icon: Activity },
    { path: '/admin/ai-config', label: 'Cấu hình AI', icon: SlidersHorizontal },
  ];

  readonly accountName = computed(() => this.auth.currentUser()?.fullName || 'Quản trị viên');

  readonly accountInitials = computed(() => {
    const name = this.accountName().trim();
    if (!name) {
      return 'QT';
    }
    const parts = name.split(/\s+/).filter(Boolean);
    if (parts.length === 1) {
      return parts[0].slice(0, 2).toUpperCase();
    }
    return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
  });

  toggleMenu(): void {
    this.menuOpen.update((open) => !open);
  }

  closeMenu(): void {
    this.menuOpen.set(false);
  }

  toggleOperations(): void {
    this.operationsOpen.update((open) => !open);
  }

  toggleAiSystem(): void {
    this.aiSystemOpen.update((open) => !open);
  }

  logout(): void {
    this.auth.logout();
    void this.router.navigate(['/sign-in']);
  }

  ngOnInit(): void {
    this.router.events.pipe(
      filter((event): event is NavigationEnd => event instanceof NavigationEnd),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe((event) => {
      const path = event.urlAfterRedirects.split('?')[0];
      if (this.operationLinks.some(link => link.path === path)) this.operationsOpen.set(true);
      if (this.aiSystemLinks.some(link => link.path === path)) this.aiSystemOpen.set(true);
      this.closeMenu();
    });
    this.loadStatus();
  }

  loadStatus(): void {
    this.loading.set(true);
    this.forbidden.set(false);
    this.errorMessage.set(null);

    this.adminStatusService
      .getStatus()
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: () => {
          this.loading.set(false);
        },
        error: (err: unknown) => {
          this.loading.set(false);
          if (err instanceof HttpErrorResponse && err.status === 403) {
            this.forbidden.set(true);
            return;
          }
          this.errorMessage.set('Không thể tải trạng thái Cổng Quản Trị. Vui lòng thử lại sau.');
        },
      });
  }
}
