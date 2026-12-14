import { httpResource } from '@angular/common/http';
import { Injectable } from '@angular/core';
import { environment } from '../../environments/environment';

export type Role = 'Admin' | 'Planner' | 'FieldStaff';

export interface CurrentUser {
  id: number;
  fullName: string;
  email: string;
  role: Role;
}

/** Who is logged in, as the API sees it. */
@Injectable({ providedIn: 'root' })
export class AuthService {
  readonly me = httpResource<CurrentUser>(() => `${environment.apiBaseUrl}/auth/me`);
}
