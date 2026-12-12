/* Staff areas keep their own look; everything else wears the student brand (app/brand.css). */
export const STAFF_PATH = /^\/(panel|teacher|ads-manager)(\/|$)/;

export function surfaceFor(pathname: string): 'student' | 'staff' {
  return STAFF_PATH.test(pathname) ? 'staff' : 'student';
}
