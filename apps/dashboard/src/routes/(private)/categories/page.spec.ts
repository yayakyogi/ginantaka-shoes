import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { isHttpError } from '@sveltejs/kit';

vi.mock('$app/navigation', () => ({ goto: vi.fn() }));
vi.mock('$app/env/public', () => ({ PUBLIC_API_URL: 'http://api.test' }));

import { clearSession, setTokens } from '#lib/api/session.svelte.ts';
import { load } from './+page.ts';

const json = (body: unknown, status = 200) =>
	new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });

// load only calls the API client, so the load event is not needed.
const run = () => (load as (event: unknown) => Promise<unknown>)({});

beforeEach(() => {
	clearSession();
	setTokens('access', 'refresh');
});

afterEach(() => {
	vi.unstubAllGlobals();
	vi.clearAllMocks();
});

describe('categories load', () => {
	it('D-CAT-1: returns categories with product counts from a mocked fetch', async () => {
		const categories = [
			{ id: 'c1', name: 'Sneakers', slug: 'sneakers', product_count: 3 },
			{ id: 'c2', name: 'Sandal', slug: 'sandal', product_count: 0 }
		];
		vi.stubGlobal(
			'fetch',
			vi.fn(async () => json(categories))
		);

		await expect(run()).resolves.toEqual({ categories });
	});

	it('D-GEN-1: a failed request becomes a page error with the mapped message', async () => {
		vi.stubGlobal(
			'fetch',
			vi.fn(async () => json({ code: 'FORBIDDEN', message: '' }, 403))
		);

		const error = await run().catch((e: unknown) => e);

		expect(isHttpError(error) && [error.status, error.body.message]).toEqual([
			500,
			'Anda tidak punya akses'
		]);
	});
});
