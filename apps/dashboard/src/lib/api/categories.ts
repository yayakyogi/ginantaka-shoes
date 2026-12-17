import type { OwnerCategory } from '@ginantaka/api-client';
import { api } from './client.ts';
import { errorMessage } from './error.ts';

export type Failure = { ok: false; code: string | undefined; message: string };
export type CategoryResult = { ok: true; category: OwnerCategory } | Failure;
export type DeleteResult = { ok: true } | Failure;

const failure = (code: string | undefined): Failure => ({
	ok: false,
	code,
	message: errorMessage(code)
});

/** OCAT-1. Throws with the mapped message so `load` can turn it into a page error. */
export async function listCategories(): Promise<OwnerCategory[]> {
	const { data, error } = await api.GET('/owner/categories');
	if (!data) throw new Error(errorMessage(error?.code));
	return data;
}

/** D-CAT-1 (OCAT-2). `code` lets the page show CATEGORY_NAME_TAKEN on the field. */
export async function createCategory(name: string): Promise<CategoryResult> {
	try {
		const { data, error } = await api.POST('/owner/categories', { body: { name } });
		return data ? { ok: true, category: data } : failure(error?.code);
	} catch {
		return failure(undefined);
	}
}

/** D-CAT-1 (OCAT-3). */
export async function renameCategory(id: string, name: string): Promise<CategoryResult> {
	try {
		const { data, error } = await api.PATCH('/owner/categories/{id}', {
			params: { path: { id } },
			body: { name }
		});
		return data ? { ok: true, category: data } : failure(error?.code);
	} catch {
		return failure(undefined);
	}
}

/** D-CAT-2 (OCAT-4). A category with products comes back as CATEGORY_IN_USE. */
export async function deleteCategory(id: string): Promise<DeleteResult> {
	try {
		const { response, error } = await api.DELETE('/owner/categories/{id}', {
			params: { path: { id } }
		});
		return response.ok ? { ok: true } : failure(error?.code);
	} catch {
		return failure(undefined);
	}
}
