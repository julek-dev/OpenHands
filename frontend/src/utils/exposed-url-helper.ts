/**
 * Helpers for translating sandbox-exposed URLs to ones the browser can reach.
 *
 * The backend returns absolute URLs like `http://localhost:54321` for each
 * sandbox container port. Those work for a same-machine browser but not for
 * remote access — `localhost` resolves to the user's own device, not the
 * server. Whenever the frontend is loaded from a non-loopback hostname, we
 * substitute that hostname so URLs the frontend hands to the browser
 * (websockets, VSCode iframe, dev-server polling, etc.) actually reach the
 * server.
 */

const LOOPBACK_HOSTNAMES = new Set(["localhost", "127.0.0.1"]);

/**
 * Rewrite a loopback hostname (`localhost` / `127.0.0.1`) in `url` to the
 * current page's hostname when the page itself is not loaded from loopback.
 *
 * Returns the original input on parse errors, null/undefined inputs, or
 * when no rewrite is needed.
 */
export function transformLoopbackUrl(
  url: string | null | undefined,
): string | null {
  if (!url) return url ?? null;

  try {
    const parsed = new URL(url);
    const browserHostname = window.location.hostname;
    if (
      LOOPBACK_HOSTNAMES.has(parsed.hostname) &&
      browserHostname &&
      !LOOPBACK_HOSTNAMES.has(browserHostname)
    ) {
      parsed.hostname = browserHostname;
      return parsed.toString();
    }
    return url;
  } catch {
    return url;
  }
}
