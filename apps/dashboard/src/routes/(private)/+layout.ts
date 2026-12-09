import { redirect } from '@sveltejs/kit';
import { ensureSession } from '#lib/api/client.ts';
import type { LayoutLoad } from './$types';

export const load: LayoutLoad = async () => {
	const user = await ensureSession();
	if (!user) redirect(307, '/login');
	return { user };
};
