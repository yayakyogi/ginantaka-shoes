import { describe, expect, it } from 'vitest';
import { isRedirect } from '@sveltejs/kit';
import { load } from './+page.ts';

describe('root page', () => {
	it('D-AUTH-1: / redirects to /products', async () => {
		const error = await Promise.resolve()
			.then(() => (load as (event: unknown) => unknown)({}))
			.catch((e: unknown) => e);
		expect(isRedirect(error) && [error.status, error.location]).toEqual([307, '/products']);
	});
});
