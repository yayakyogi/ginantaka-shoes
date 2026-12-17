import type { OwnerCategory } from '@ginantaka/api-client';
import { toast } from 'svelte-sonner';
import { createCategory, deleteCategory, renameCategory } from '#lib/api/categories.ts';

const NAME_TAKEN = 'CATEGORY_NAME_TAKEN';

/** The inline rename form; its submit button sits in another table cell. */
export const EDIT_FORM_ID = 'edit-category-form';

/**
 * State and actions of the categories page (D-CAT-1, D-CAT-2), shared by the page and its
 * table cells. The list is kept locally so a mutation updates it without refetching.
 * Outcomes are toasts (D-GEN-1), except CATEGORY_NAME_TAKEN (on its field) and
 * CATEGORY_IN_USE (an alert above the form), as in the Kategori wireframe.
 */
export class CategoryEditor {
	categories = $state<OwnerCategory[]>([]);

	busy = $state(false);

	newName = $state('');
	newNameError = $state('');

	editingId = $state<string | null>(null);
	editName = $state('');
	editError = $state('');

	confirmingId = $state<string | null>(null);

	/** D-CAT-2: the category whose delete was blocked by CATEGORY_IN_USE, shown as an alert. */
	inUse = $state<OwnerCategory | null>(null);

	constructor(categories: OwnerCategory[]) {
		this.categories = categories;
	}

	async create() {
		this.inUse = null;
		this.newNameError = '';
		this.busy = true;
		const result = await createCategory(this.newName.trim());
		this.busy = false;

		if (result.ok) {
			this.categories = [...this.categories, result.category];
			this.newName = '';
			toast.success('Kategori ditambahkan');
		} else if (result.code === NAME_TAKEN) {
			this.newNameError = result.message;
		} else {
			toast.error(result.message);
		}
	}

	startEdit(category: OwnerCategory) {
		this.inUse = null;
		this.confirmingId = null;
		this.editingId = category.id;
		this.editName = category.name;
		this.editError = '';
	}

	cancelEdit() {
		this.editingId = null;
		this.editError = '';
	}

	async rename(id: string) {
		this.editError = '';
		this.busy = true;
		const result = await renameCategory(id, this.editName.trim());
		this.busy = false;

		if (result.ok) {
			this.categories = this.categories.map((c) => (c.id === id ? result.category : c));
			this.editingId = null;
			toast.success('Kategori diperbarui');
		} else if (result.code === NAME_TAKEN) {
			this.editError = result.message;
		} else {
			toast.error(result.message);
		}
	}

	askDelete(id: string) {
		this.inUse = null;
		this.editingId = null;
		this.confirmingId = id;
	}

	cancelDelete() {
		this.confirmingId = null;
	}

	async remove(category: OwnerCategory) {
		this.inUse = null;
		this.busy = true;
		const result = await deleteCategory(category.id);
		this.busy = false;
		this.confirmingId = null;

		if (result.ok) {
			this.categories = this.categories.filter((c) => c.id !== category.id);
			toast.success('Kategori dihapus');
		} else if (result.code === 'CATEGORY_IN_USE') {
			this.inUse = category;
		} else {
			toast.error(result.message);
		}
	}
}
