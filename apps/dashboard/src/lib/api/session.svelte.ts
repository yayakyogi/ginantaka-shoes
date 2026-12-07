import type { User } from '@ginantaka/api-client';

const REFRESH_KEY = 'refresh_token';

/** Access token in memory, refresh token in localStorage (ADR 0003). */
export const session = $state<{ user: User | null; accessToken: string | null }>({
	user: null,
	accessToken: null
});

export const getRefreshToken = (): string | null => localStorage.getItem(REFRESH_KEY);

export function setTokens(access: string, refresh: string): void {
	session.accessToken = access;
	localStorage.setItem(REFRESH_KEY, refresh);
}

export function clearSession(): void {
	session.user = null;
	session.accessToken = null;
	localStorage.removeItem(REFRESH_KEY);
}
