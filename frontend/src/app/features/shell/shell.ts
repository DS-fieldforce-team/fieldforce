import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { AppVersionService } from '../../core/app-version.service';
import { AuthService } from '../../core/auth.service';
import { NavItem, navItemsFor } from './nav-items';

/**
 * Signed-in app shell: top bar (brand + current user + sign out), sidebar
 * (planner/admin only — hidden on mobile behind a hamburger drawer), content.
 * The sidebar lists only routes the current role may see. See
 * docs/ui-design-system.md §4.
 */
@Component({
  selector: 'app-shell',
  imports: [RouterOutlet, RouterLink, RouterLinkActive],
  templateUrl: './shell.html',
  styleUrl: './shell.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Shell {
  private readonly auth = inject(AuthService);
  protected readonly version = inject(AppVersionService).version;

  protected readonly user = this.auth.user;
  protected readonly navItems = computed<NavItem[]>(() => {
    const u = this.user();
    return u ? navItemsFor(u.role) : [];
  });
  protected readonly isOffice = computed(() => {
    const role = this.user()?.role;
    return role === 'Admin' || role === 'Planner';
  });

  protected readonly drawerOpen = signal(false);

  protected toggleDrawer(): void {
    this.drawerOpen.update((open) => !open);
  }

  protected closeDrawer(): void {
    this.drawerOpen.set(false);
  }

  protected async signOut(): Promise<void> {
    await this.auth.logout();
  }

  protected initials(fullName: string): string {
    const parts = fullName.trim().split(/\s+/).slice(0, 2);
    return parts.map((p) => p[0]?.toUpperCase() ?? '').join('');
  }
}
