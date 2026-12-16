import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('$app/navigation', () => ({ goto: vi.fn() }));
// $app/env/public needs the SvelteKit dev server at runtime; provide a fixed value in tests.
vi.mock('$app/env/public', () => ({ PUBLIC_API_URL: 'http://api.test' }));

import type { User } from '@ginantaka/api-client';
import { login, logout, requestPasswordReset, resetPassword } from './auth.ts';
import { clearSession, session, setTokens } from './session.svelte.ts';

const json = (body: unknown, status = 200) =>
	new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });

const tokens = { access_token: 'a1', refresh_token: 'r1' };
const owner = { id: 'u1', email: 'owner@test.id', name: 'Owner', role: 'owner' };
const customer = { ...owner, id: 'u2', email: 'c@test.id', role: 'customer' };

function stubFetch(handler: (req: Request) => Response | Promise<Response>) {
	const fetchMock = vi.fn(handler);
	vi.stubGlobal('fetch', fetchMock);
	return fetchMock;
}

beforeEach(() => clearSession());
afterEach(() => vi.unstubAllGlobals());

describe('login', () => {
	it('D-AUTH-1: owner login stores tokens and user', async () => {
		stubFetch(() => json({ ...tokens, user: owner }));

		await expect(login('owner@test.id', 'secret123')).resolves.toEqual({ ok: true });
		expect(session.accessToken).toBe('a1');
		expect(session.user).toEqual(owner);
		expect(localStorage.getItem('refresh_token')).toBe('r1');
	});

	it('D-AUTH-2: customer login is refused and its refresh token revoked', async () => {
		const logoutBodies: unknown[] = [];
		stubFetch(async (req) => {
			if (req.url.endsWith('/auth/logout')) {
				logoutBodies.push(await req.json());
				return new Response(null, { status: 204 });
			}
			return json({ ...tokens, user: customer });
		});

		await expect(login('c@test.id', 'secret123')).resolves.toEqual({
			ok: false,
			message: 'Akun ini tidak punya akses dashboard'
		});
		expect(logoutBodies).toEqual([{ refresh_token: 'r1' }]);
		expect(session.accessToken).toBeNull();
		expect(session.user).toBeNull();
		expect(localStorage.getItem('refresh_token')).toBeNull();
	});

	it('D-AUTH-3: INVALID_CREDENTIALS shows the mapped message', async () => {
		stubFetch(() => json({ code: 'INVALID_CREDENTIALS', message: 'x' }, 401));

		await expect(login('owner@test.id', 'wrongpass')).resolves.toEqual({
			ok: false,
			message: 'Email atau password salah'
		});
		expect(session.accessToken).toBeNull();
	});

	it('D-GEN-1: a network failure shows the generic message', async () => {
		stubFetch(() => Promise.reject(new TypeError('Failed to fetch')));

		await expect(login('owner@test.id', 'secret123')).resolves.toEqual({
			ok: false,
			message: 'Terjadi kesalahan, coba lagi'
		});
	});
});

describe('logout', () => {
	beforeEach(() => {
		setTokens('a1', 'r1');
		session.user = owner as User;
	});

	it('D-AUTH-6: revokes the refresh token and clears the session', async () => {
		const logoutBodies: unknown[] = [];
		stubFetch(async (req) => {
			logoutBodies.push(await req.json());
			return new Response(null, { status: 204 });
		});

		await logout();

		expect(logoutBodies).toEqual([{ refresh_token: 'r1' }]);
		expect(session.accessToken).toBeNull();
		expect(session.user).toBeNull();
		expect(localStorage.getItem('refresh_token')).toBeNull();
	});

	it('D-AUTH-6: clears the session even when the request fails', async () => {
		stubFetch(() => Promise.reject(new TypeError('Failed to fetch')));

		await logout();

		expect(session.accessToken).toBeNull();
		expect(localStorage.getItem('refresh_token')).toBeNull();
	});
});

describe('requestPasswordReset', () => {
	it('D-AUTH-7: posts the email and succeeds on 202', async () => {
		const calls: { url: string; body: unknown }[] = [];
		stubFetch(async (req) => {
			calls.push({ url: req.url, body: await req.json() });
			return new Response(null, { status: 202 });
		});

		await expect(requestPasswordReset('owner@test.id')).resolves.toEqual({ ok: true });
		expect(calls).toEqual([
			{ url: 'http://api.test/auth/password/forgot', body: { email: 'owner@test.id' } }
		]);
	});

	it('D-GEN-1: a network failure shows the generic message', async () => {
		stubFetch(() => Promise.reject(new TypeError('Failed to fetch')));

		await expect(requestPasswordReset('owner@test.id')).resolves.toEqual({
			ok: false,
			message: 'Terjadi kesalahan, coba lagi'
		});
	});
});

describe('resetPassword', () => {
	it('D-AUTH-7: posts email, code and new password, succeeds on 204 and clears the session', async () => {
		setTokens('old-access', 'old-refresh');
		const calls: { url: string; body: unknown }[] = [];
		stubFetch(async (req) => {
			calls.push({ url: req.url, body: await req.json() });
			return new Response(null, { status: 204 });
		});

		await expect(resetPassword('owner@test.id', '123456', 'newsecret1')).resolves.toEqual({
			ok: true
		});
		expect(calls).toEqual([
			{
				url: 'http://api.test/auth/password/reset',
				body: { email: 'owner@test.id', code: '123456', new_password: 'newsecret1' }
			}
		]);
		expect(session.accessToken).toBeNull();
		expect(localStorage.getItem('refresh_token')).toBeNull();
	});

	it.each([
		['RESET_CODE_INVALID', 400, 'Kode reset salah'],
		['RESET_CODE_EXPIRED', 400, 'Kode reset sudah kedaluwarsa, minta kode baru'],
		['RESET_TOO_MANY_ATTEMPTS', 429, 'Terlalu banyak percobaan, minta kode baru']
	])('D-AUTH-7: %s shows its own message', async (code, status, message) => {
		stubFetch(() => json({ code, message: 'x' }, status));

		await expect(resetPassword('owner@test.id', '000000', 'newsecret1')).resolves.toEqual({
			ok: false,
			message
		});
	});

	it('D-GEN-1: a network failure shows the generic message', async () => {
		stubFetch(() => Promise.reject(new TypeError('Failed to fetch')));

		await expect(resetPassword('owner@test.id', '123456', 'newsecret1')).resolves.toEqual({
			ok: false,
			message: 'Terjadi kesalahan, coba lagi'
		});
	});
});
