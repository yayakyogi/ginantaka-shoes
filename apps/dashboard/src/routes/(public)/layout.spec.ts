import { beforeEach, describe, expect, it, vi } from 'vitest';
import { isRedirect } from '@sveltejs/kit';

vi.mock('#lib/api/client.ts', () => ({ ensureSession: vi.fn() }));

import { ensureSession } from '#lib/api/client.ts';
import { load } from './+layout.ts';

const user = { id: 'u1', email: 'owner@test.id', name: 'Owner', role: 'owner' as const };
const run = () => (load as (event: unknown) => Promise<unknown>)({});

beforeEach(() => vi.clearAllMocks());

describe('public layout guard', () => {
	it('D-AUTH-1: a logged-in owner is sent to /products', async () => {
		vi.mocked(ensureSession).mockResolvedValue(user);
		const error = await run().catch((e: unknown) => e);
		expect(isRedirect(error) && [error.status, error.location]).toEqual([307, '/products']);
	});

	it('shows the public page without a session', async () => {
		vi.mocked(ensureSession).mockResolvedValue(null);
		await expect(run()).resolves.toBeUndefined();
	});
});
