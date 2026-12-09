import { redirect } from '@sveltejs/kit';
import { ensureSession } from '#lib/api/client.ts';
import type { LayoutLoad } from './$types';

export const load: LayoutLoad = async () => {
	if (await ensureSession()) redirect(307, '/products');
};
