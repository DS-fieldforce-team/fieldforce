import { Role } from '../../core/auth.service';

export interface NavItem {
  path: string;
  label: string;
  /** Inline SVG path (24x24 viewBox) so no icon font is required. */
  iconPath: string;
  roles: readonly Role[];
}

const OFFICE: readonly Role[] = ['Admin', 'Planner'];

/**
 * The one list of app navigation links — see docs/ui-design-system.md §4.
 * Each role's sidebar is produced by filtering this array on `roles`.
 * Add a route here (not in markup) when a new feature ships.
 */
export const NAV_ITEMS: readonly NavItem[] = [
  {
    path: '/dashboard',
    label: 'Dashboard',
    iconPath: 'M3 3h8v8H3Zm10 0h8v5h-8Zm0 7h8v11h-8ZM3 13h8v8H3Z',
    roles: OFFICE,
  },
  {
    path: '/schedule',
    label: 'Schedule',
    iconPath:
      'M7 2v3H5a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2h-2V2h-2v3H9V2Zm0 8h10v2H7Zm0 4h7v2H7Z',
    roles: OFFICE,
  },
  {
    path: '/jobs',
    label: 'Jobs',
    iconPath:
      'M10 2h4v2h5a1 1 0 0 1 1 1v15a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V5a1 1 0 0 1 1-1h5Zm0 2v2h4V4Zm-2 8 1.4-1.4 2.1 2.1 4.1-4.1L17 10l-5.5 5.5Z',
    roles: OFFICE,
  },
  {
    path: '/customers',
    label: 'Customers',
    iconPath: 'M12 12a4 4 0 1 0-4-4 4 4 0 0 0 4 4Zm0 2c-4 0-8 2-8 5v3h16v-3c0-3-4-5-8-5Z',
    roles: OFFICE,
  },
  {
    path: '/map',
    label: 'Live map',
    iconPath: 'M9 3 3 5v16l6-2 6 2 6-2V3l-6 2Zm0 2.3L15 7v12.7L9 18Z',
    roles: OFFICE,
  },
  {
    path: '/users',
    label: 'Users',
    iconPath:
      'M16 11a4 4 0 1 0-4-4 4 4 0 0 0 4 4Zm-8 0a4 4 0 1 0-4-4 4 4 0 0 0 4 4Zm0 2c-2.7 0-8 1.3-8 4v3h10v-3c0-1 .4-2 1-2.7A12 12 0 0 0 8 13Zm8 0a12 12 0 0 0-2 .2A5 5 0 0 1 16 17v3h8v-3c0-2.7-5.3-4-8-4Z',
    roles: ['Admin'],
  },
  {
    path: '/field/today',
    label: 'My day',
    iconPath: 'M12 2a10 10 0 1 0 10 10A10 10 0 0 0 12 2Zm1 11H7v-2h4V7h2Z',
    roles: ['FieldStaff'],
  },
];

/** The nav links a given role is allowed to see (AC 1 of #72). */
export function navItemsFor(role: Role): NavItem[] {
  return NAV_ITEMS.filter((item) => item.roles.includes(role));
}
