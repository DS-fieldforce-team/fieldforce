import { Role } from '../../core/auth.service';
import { NAV_ITEMS, navItemsFor } from './nav-items';

describe('navItemsFor', () => {
  it.each<[Role, string[]]>([
    ['Admin', ['Dashboard', 'Schedule', 'Jobs', 'Customers', 'Live map', 'Users']],
    ['Planner', ['Dashboard', 'Schedule', 'Jobs', 'Customers', 'Live map']],
    ['FieldStaff', ['My day']],
  ])('%s sees exactly the allowed labels', (role, expected) => {
    expect(navItemsFor(role).map((i) => i.label)).toEqual(expected);
  });

  it('Users is the only Admin-only link', () => {
    const adminOnly = NAV_ITEMS.filter(
      (i) => !i.roles.includes('Planner') && i.roles.includes('Admin'),
    );
    expect(adminOnly.map((i) => i.label)).toEqual(['Users']);
  });

  it('FieldStaff never sees any office route', () => {
    const fieldPaths = navItemsFor('FieldStaff').map((i) => i.path);
    expect(fieldPaths).not.toContain('/dashboard');
    expect(fieldPaths).not.toContain('/users');
  });

  it('every item has an SVG icon path (icon + word, never colour alone)', () => {
    for (const item of NAV_ITEMS) {
      expect(item.iconPath).toMatch(/^[Mm]/);
    }
  });
});
