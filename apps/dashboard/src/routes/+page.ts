import { redirect } from '@sveltejs/kit';
import type { PageLoad } from './$types';

/** Dashboard PRD §1: `/` redirects to `/products`; the (private) guard handles the session. */
export const load: PageLoad = () => {
	redirect(307, '/products');
};
