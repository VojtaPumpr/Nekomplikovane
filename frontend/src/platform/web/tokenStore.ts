import type { TokenStore } from "@/core/auth/tokenStore";

const KEY = "kmr.token";

/** Web implementation (localStorage). The mobile app provides its own TokenStore. */
export class LocalStorageTokenStore implements TokenStore {
  async load() {
    try {
      return window.localStorage.getItem(KEY);
    } catch {
      return null;
    }
  }
  async save(token: string | null) {
    try {
      if (token) window.localStorage.setItem(KEY, token);
      else window.localStorage.removeItem(KEY);
    } catch {
      /* private mode */
    }
  }
}
