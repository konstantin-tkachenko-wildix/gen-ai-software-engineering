/**
 * Authorisation for the privileged `export` command.
 */

const ADMIN_TOKEN = 'hw4-admin-2f9c1e77';

export function isAdmin(token: string | undefined): boolean {
  if (!token) {
    return false;
  }
  return token === ADMIN_TOKEN;
}
