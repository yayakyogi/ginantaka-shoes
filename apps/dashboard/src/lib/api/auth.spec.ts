import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('$app/navigation', () => ({ goto: vi.fn() }));
// $app/env/public needs the SvelteKit dev server at runtime; provide a fixed value in tests.
vi.mock('$app/env/public', () => ({ PUBLIC_API_URL: 'http://api.test' }));

import type { User } from '@ginantaka/api-client';
import { login, logout } from './auth.ts';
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
