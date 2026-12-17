import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('$app/navigation', () => ({ goto: vi.fn() }));
vi.mock('$app/env/public', () => ({ PUBLIC_API_URL: 'http://api.test' }));

import { createCategory, deleteCategory, listCategories, renameCategory } from './categories.ts';
import { clearSession, setTokens } from './session.svelte.ts';

const json = (body: unknown, status = 200) =>
	new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });

const sneakers = { id: 'c1', name: 'Sneakers', slug: 'sneakers', product_count: 3 };

function stubFetch(handler: (req: Request) => Response | Promise<Response>) {
	const fetchMock = vi.fn(handler);
	vi.stubGlobal('fetch', fetchMock);
	return fetchMock;
}

beforeEach(() => {
	clearSession();
	setTokens('access', 'refresh');
});

afterEach(() => {
	vi.unstubAllGlobals();
	vi.clearAllMocks();
});

describe('listCategories', () => {
	it('D-CAT-1: returns categories with product_count', async () => {
		const fetchMock = stubFetch(() => json([sneakers]));

		await expect(listCategories()).resolves.toEqual([sneakers]);
		const req = fetchMock.mock.calls[0][0];
		expect(req.method).toBe('GET');
		expect(req.url).toBe('http://api.test/owner/categories');
		expect(req.headers.get('Authorization')).toBe('Bearer access');
	});

	it('D-CAT-1: throws the mapped message when the request fails', async () => {
		stubFetch(() => json({ code: 'FORBIDDEN', message: '' }, 403));

		await expect(listCategories()).rejects.toThrow('Anda tidak punya akses');
	});
});

describe('createCategory', () => {
	it('D-CAT-1: posts the name and returns the new category', async () => {
		const fetchMock = stubFetch(() => json({ ...sneakers, product_count: 0 }, 201));

		const result = await createCategory('Sneakers');

		expect(result).toEqual({ ok: true, category: { ...sneakers, product_count: 0 } });
		const req = fetchMock.mock.calls[0][0];
		expect(req.method).toBe('POST');
		expect(await req.text()).toBe('{"name":"Sneakers"}');
	});

	it('D-CAT-1: returns CATEGORY_NAME_TAKEN with its mapped message', async () => {
		stubFetch(() => json({ code: 'CATEGORY_NAME_TAKEN', message: 'taken' }, 409));

		await expect(createCategory('Sneakers')).resolves.toEqual({
			ok: false,
			code: 'CATEGORY_NAME_TAKEN',
			message: 'Nama kategori sudah dipakai'
		});
	});

	it('D-GEN-1: a network failure returns the fallback message', async () => {
		stubFetch(() => {
			throw new TypeError('offline');
		});

		await expect(createCategory('Sneakers')).resolves.toEqual({
			ok: false,
			code: undefined,
			message: 'Terjadi kesalahan, coba lagi'
		});
	});
});

describe('renameCategory', () => {
	it('D-CAT-1: patches the category by id', async () => {
		const fetchMock = stubFetch(() =>
			json({ ...sneakers, name: 'Sepatu Lari', slug: 'sepatu-lari' })
		);

		const result = await renameCategory('c1', 'Sepatu Lari');

		expect(result).toEqual({
			ok: true,
			category: { ...sneakers, name: 'Sepatu Lari', slug: 'sepatu-lari' }
		});
		const req = fetchMock.mock.calls[0][0];
		expect(req.method).toBe('PATCH');
		expect(req.url).toBe('http://api.test/owner/categories/c1');
		expect(await req.text()).toBe('{"name":"Sepatu Lari"}');
	});

	it('D-CAT-1: returns CATEGORY_NOT_FOUND with its mapped message', async () => {
		stubFetch(() => json({ code: 'CATEGORY_NOT_FOUND', message: '' }, 404));

		await expect(renameCategory('nope', 'X')).resolves.toEqual({
			ok: false,
			code: 'CATEGORY_NOT_FOUND',
			message: 'Kategori tidak ditemukan'
		});
	});
});

describe('deleteCategory', () => {
	it('D-CAT-2: deletes the category by id', async () => {
		const fetchMock = stubFetch(() => new Response(null, { status: 204 }));

		await expect(deleteCategory('c1')).resolves.toEqual({ ok: true });
		const req = fetchMock.mock.calls[0][0];
		expect(req.method).toBe('DELETE');
		expect(req.url).toBe('http://api.test/owner/categories/c1');
	});

	it('D-CAT-2: returns CATEGORY_IN_USE with "Kategori masih dipakai produk"', async () => {
		stubFetch(() => json({ code: 'CATEGORY_IN_USE', message: '' }, 409));

		await expect(deleteCategory('c1')).resolves.toEqual({
			ok: false,
			code: 'CATEGORY_IN_USE',
			message: 'Kategori masih dipakai produk'
		});
	});
});
