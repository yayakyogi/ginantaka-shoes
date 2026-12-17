import { error } from '@sveltejs/kit';
import { listCategories } from '#lib/api/categories.ts';
import type { PageLoad } from './$types';

export const load: PageLoad = async () => {
	try {
		return { categories: await listCategories() };
	} catch (e) {
		error(500, e instanceof Error ? e.message : 'Terjadi kesalahan, coba lagi');
	}
};
