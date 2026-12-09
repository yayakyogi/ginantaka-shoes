import { beforeEach, describe, expect, it, vi } from 'vitest';
import { isRedirect } from '@sveltejs/kit';

vi.mock('#lib/api/client.ts', () => ({ ensureSession: vi.fn() }));

import { ensureSession } from '#lib/api/client.ts';
import { load } from './+layout.ts';

const user = { id: 'u1', email: 'owner@test.id', name: 'Owner', role: 'owner' as const };
// The guard only uses ensureSession, so the load event is not needed.
const run = () => (load as (event: unknown) => Promise<unknown>)({});

beforeEach(() => vi.clearAllMocks());

describe('private layout guard', () => {
	it('D-AUTH-4: redirects to /login without a session', async () => {
		vi.mocked(ensureSession).mockResolvedValue(null);
		const error = await run().catch((e: unknown) => e);
		expect(isRedirect(error) && [error.status, error.location]).toEqual([307, '/login']);
	});

	it('D-AUTH-4: returns the user when a session exists', async () => {
		vi.mocked(ensureSession).mockResolvedValue(user);
		await expect(run()).resolves.toEqual({ user });
	});
});
