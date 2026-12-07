import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('$app/navigation', () => ({ goto: vi.fn() }));
// $app/env/public needs the SvelteKit dev server at runtime; provide a fixed value in tests.
vi.mock('$app/env/public', () => ({ PUBLIC_API_URL: 'http://api.test' }));

import { goto } from '$app/navigation';
import { api, ensureSession, publicApi } from './client.ts';
import { clearSession, session, setTokens } from './session.svelte.ts';

const json = (body: unknown, status = 200) =>
	new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });

const user = { id: 'u1', email: 'owner@test.id', name: 'Owner', role: 'owner' };

/** Fake API: /auth/refresh succeeds or fails; other calls need "Bearer new". */
function fakeApi({ refreshOk }: { refreshOk: boolean }) {
	const calls = { refresh: 0 };
	const fetchMock = vi.fn(async (req: Request) => {
		if (req.url.endsWith('/auth/refresh')) {
			calls.refresh++;
			return refreshOk
				? json({ access_token: 'new', refresh_token: 'r2' })
				: json({ code: 'REFRESH_TOKEN_INVALID', message: '' }, 401);
		}
		if (req.url.endsWith('/auth/login')) {
			return json({ code: 'INVALID_CREDENTIALS', message: '' }, 401);
		}
		return req.headers.get('Authorization') === 'Bearer new'
			? json(user)
			: json({ code: 'UNAUTHENTICATED', message: '' }, 401);
	});
	vi.stubGlobal('fetch', fetchMock);
	return { fetchMock, calls };
}

beforeEach(() => {
	clearSession();
	setTokens('expired', 'r1');
});

afterEach(() => {
	vi.unstubAllGlobals();
	vi.clearAllMocks();
});

describe('api client', () => {
	it('D-AUTH-5: refreshes once on 401 and retries with the new token', async () => {
		const { calls } = fakeApi({ refreshOk: true });

		const { data } = await api.GET('/me');

		expect(data).toEqual(user);
		expect(calls.refresh).toBe(1);
		expect(session.accessToken).toBe('new');
		expect(localStorage.getItem('refresh_token')).toBe('r2');
	});

	it('D-AUTH-5: clears the session and goes to /login when refresh fails', async () => {
		fakeApi({ refreshOk: false });

		await api.GET('/me');

		expect(session.accessToken).toBeNull();
		expect(localStorage.getItem('refresh_token')).toBeNull();
		expect(goto).toHaveBeenCalledWith('/login');
	});

	it('D-AUTH-5: parallel 401s share a single refresh', async () => {
		const { calls } = fakeApi({ refreshOk: true });

		const results = await Promise.all([api.GET('/me'), api.GET('/me')]);

		expect(calls.refresh).toBe(1);
		expect(results.map((r) => r.data)).toEqual([user, user]);
	});

	it('D-AUTH-5: retries a POST with its original body', async () => {
		const bodies: string[] = [];
		const fetchMock = vi.fn(async (req: Request) => {
			if (req.url.endsWith('/auth/refresh')) {
				return json({ access_token: 'new', refresh_token: 'r2' });
			}
			bodies.push(await req.text());
			return req.headers.get('Authorization') === 'Bearer new'
				? json({ id: 'c1', name: 'Sneakers', product_count: 0 }, 201)
				: json({ code: 'UNAUTHENTICATED', message: '' }, 401);
		});
		vi.stubGlobal('fetch', fetchMock);

		const { response } = await api.POST('/owner/categories', { body: { name: 'Sneakers' } });

		expect(response.status).toBe(201);
		expect(bodies).toEqual(['{"name":"Sneakers"}', '{"name":"Sneakers"}']);
	});

	it('D-AUTH-3: a failed login on publicApi never triggers a refresh', async () => {
		const { calls } = fakeApi({ refreshOk: true });

		const { error } = await publicApi.POST('/auth/login', {
			body: { email: 'x@test.id', password: 'wrongpass' }
		});

		expect(error?.code).toBe('INVALID_CREDENTIALS');
		expect(calls.refresh).toBe(0);
	});
});

describe('ensureSession', () => {
	it('D-AUTH-5: restores the user from the refresh token after a reload', async () => {
		fakeApi({ refreshOk: true });
		session.accessToken = null; // a reload loses the in-memory access token

		await expect(ensureSession()).resolves.toEqual(user);
		expect(session.user).toEqual(user);
	});

	it('D-AUTH-5: returns null without a refresh token', async () => {
		const { calls } = fakeApi({ refreshOk: true });
		clearSession();

		await expect(ensureSession()).resolves.toBeNull();
		expect(calls.refresh).toBe(0);
	});
});
