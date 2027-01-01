/** The page someone wanted before they had to sign in, for example from a link in an email. Kept for this tab only. */
const KEY = "civicai_return";

export function rememberPage(path: string, userId?: number) {
  sessionStorage.setItem(KEY, JSON.stringify({ path, userId }));
}

/** The remembered page, once. Not if it was someone else's session that ended. */
export function takePage(userId: number): string | null {
  const saved = sessionStorage.getItem(KEY);
  sessionStorage.removeItem(KEY);
  if (!saved) return null;
  const page = JSON.parse(saved) as { path: string; userId?: number };
  return page.userId === undefined || page.userId === userId ? page.path : null;
}
