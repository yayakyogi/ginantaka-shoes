import { publicApi } from './client.ts';
import { errorMessage } from './error.ts';
import { clearSession, getRefreshToken, session, setTokens } from './session.svelte.ts';

export type AuthResult = { ok: true } | { ok: false; message: string };
export type LoginResult = AuthResult;

const NOT_OWNER = 'Akun ini tidak punya akses dashboard';

/**
 * Logs in through `publicApi`: a 401 here means wrong credentials, never an expired token,
 * so it must not go through the refresh middleware.
 */
export async function login(email: string, password: string): Promise<LoginResult> {
	try {
		const { data, error } = await publicApi.POST('/auth/login', { body: { email, password } });
		if (!data) return { ok: false, message: errorMessage(error?.code) }; // D-AUTH-3

		if (data.user.role !== 'owner') {
			// D-AUTH-2: revoke the customer's refresh token instead of keeping a session.
			await publicApi.POST('/auth/logout', { body: { refresh_token: data.refresh_token } });
			return { ok: false, message: NOT_OWNER };
		}

		setTokens(data.access_token, data.refresh_token); // D-AUTH-1
		session.user = data.user;
		return { ok: true };
	} catch {
		return { ok: false, message: errorMessage(undefined) };
	}
}

/** D-AUTH-6: revoke the refresh token; the local session is cleared even if the request fails. */
export async function logout(): Promise<void> {
	const refresh_token = getRefreshToken();
	try {
		if (refresh_token) await publicApi.POST('/auth/logout', { body: { refresh_token } });
	} catch {
		// Offline or API down: the token expires on its own; never keep the user logged in.
	} finally {
		clearSession();
	}
}

/** D-AUTH-7 step 1 (AUTH-6). Always 202, so success never reveals whether the email exists. */
export async function requestPasswordReset(email: string): Promise<AuthResult> {
	try {
		const { response, error } = await publicApi.POST('/auth/password/forgot', { body: { email } });
		if (response.ok) return { ok: true };
		return { ok: false, message: errorMessage(error?.code) };
	} catch {
		return { ok: false, message: errorMessage(undefined) };
	}
}

/**
 * D-AUTH-7 step 2 (AUTH-7). Each reset error code maps to its own message via `errorMessage`.
 * On success the API revokes all refresh tokens, so any local session is cleared too.
 */
export async function resetPassword(
	email: string,
	code: string,
	newPassword: string
): Promise<AuthResult> {
	try {
		const { response, error } = await publicApi.POST('/auth/password/reset', {
			body: { email, code, new_password: newPassword }
		});
		if (response.ok) {
			clearSession();
			return { ok: true };
		}
		return { ok: false, message: errorMessage(error?.code) };
	} catch {
		return { ok: false, message: errorMessage(undefined) };
	}
}
