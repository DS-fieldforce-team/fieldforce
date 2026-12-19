import { HttpClient } from '@angular/common/http';
import { Injectable, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { environment } from '../../environments/environment';

export type Role = 'Admin' | 'Planner' | 'FieldStaff';

export interface CurrentUser {
  id: number;
  fullName: string;
  email: string;
  role: Role;
  /** True until the user replaces a password an administrator chose for them. */
  mustChangePassword: boolean;
}

/** The page each role starts on after signing in. */
export function landingFor(role: Role): string {
  return role === 'FieldStaff' ? '/field/today' : '/dashboard';
}

/**
 * Who is signed in. The token lives only in an HttpOnly cookie that JavaScript cannot read,
 * so this service keeps the user and nothing else: no localStorage, no sessionStorage.
 */
@Injectable({ providedIn: 'root' })
export class AuthService {
  private readonly http = inject(HttpClient);
  private readonly router = inject(Router);

  readonly user = signal<CurrentUser | null>(null);
  /** True after a 401 on a signed-in session; the login page shows a message for it. */
  readonly sessionExpired = signal(false);

  /** Ask the API who is signed in (GET /auth/me). Any failure means nobody is. */
  async load(): Promise<void> {
    try {
      this.user.set(
        await firstValueFrom(this.http.get<CurrentUser>(`${environment.apiBaseUrl}/auth/me`)),
      );
    } catch {
      this.user.set(null);
    }
  }

  /** Sign in. The API sets the cookie; a wrong password rejects with the HTTP error. */
  async login(email: string, password: string): Promise<CurrentUser> {
    await firstValueFrom(
      this.http.post(`${environment.apiBaseUrl}/auth/login`, { email: email.trim(), password }),
    );
    await this.load();
    const user = this.user();
    if (user === null) throw new Error('Signed in, but the server did not return the user');
    this.sessionExpired.set(false);
    return user;
  }

  /** Replace your own password. The server ends every older session and sets a fresh cookie. */
  async changePassword(currentPassword: string, newPassword: string): Promise<void> {
    await firstValueFrom(
      this.http.post(`${environment.apiBaseUrl}/auth/change-password`, {
        currentPassword,
        newPassword,
      }),
    );
    await this.load();
  }

  /** Sign out on every device, then go to the login page. */
  async logout(): Promise<void> {
    try {
      await firstValueFrom(this.http.post(`${environment.apiBaseUrl}/auth/logout`, {}));
    } finally {
      this.user.set(null);
      await this.router.navigateByUrl('/login');
    }
  }

  /** Called when the API answers 401 to a signed-in user: the session ended. */
  expire(): void {
    this.user.set(null);
    this.sessionExpired.set(true);
    void this.router.navigateByUrl('/login');
  }
}
