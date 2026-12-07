import { goto } from '$app/navigation';
import { PUBLIC_API_URL } from '$app/env/public';
import { createApiClient, type User } from '@ginantaka/api-client';
import { clearSession, getRefreshToken, session, setTokens } from './session.svelte.ts';

// Look up fetch on every call so tests can replace it with vi.stubGlobal.
const options = { fetch: (req: Request) => globalThis.fetch(req) };

/** No auth middleware: login, refresh, logout, forgot/reset password. */
export const publicApi = createApiClient(PUBLIC_API_URL, options);

/** All other calls (D-GEN-3). Adds the Bearer token; retries once after refresh (D-AUTH-5). */
export const api = createApiClient(PUBLIC_API_URL, options);

let refreshing: Promise<boolean> | null = null;

/** One refresh at a time: tokens rotate, so parallel refreshes would revoke each other. */
export function refreshTokens(): Promise<boolean> {
	refreshing ??= (async () => {
		const refresh_token = getRefreshToken();
		if (!refresh_token) return false;
		const { data } = await publicApi.POST('/auth/refresh', { body: { refresh_token } });
		if (!data) return false;
		setTokens(data.access_token, data.refresh_token);
		return true;
	})().finally(() => (refreshing = null));
	return refreshing;
}

/** After a page reload the access token is gone: refresh, then load /me. */
export async function ensureSession(): Promise<User | null> {
	if (session.user) return session.user;
	if (!session.accessToken && !(await refreshTokens())) return null;
	const { data } = await api.GET('/me');
	session.user = data ?? null;
	return session.user;
}

const pending = new Map<string, Request>();

api.use({
	onRequest({ request, id }) {
		if (session.accessToken) {
			request.headers.set('Authorization', `Bearer ${session.accessToken}`);
		}
		pending.set(id, request.clone()); // a body can only be sent once; keep a copy to retry
		return request;
	},
	async onResponse({ response, id }) {
		const retry = pending.get(id);
		pending.delete(id);
		if (response.status !== 401 || !retry) return response;

		if (!(await refreshTokens())) {
			clearSession();
			await goto('/login');
			return response;
		}
		retry.headers.set('Authorization', `Bearer ${session.accessToken}`);
		return globalThis.fetch(retry);
	},
	onError({ id }) {
		pending.delete(id);
	}
});
