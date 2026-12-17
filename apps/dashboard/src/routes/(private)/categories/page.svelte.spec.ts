import { beforeEach, describe, expect, it, vi } from 'vitest';
import { render, screen, within } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import type { OwnerCategory } from '@ginantaka/api-client';

vi.mock('svelte-sonner', () => ({ toast: { success: vi.fn(), error: vi.fn() } }));
vi.mock('#lib/api/categories.ts', () => ({
	createCategory: vi.fn(),
	renameCategory: vi.fn(),
	deleteCategory: vi.fn()
}));

import { toast } from 'svelte-sonner';
import { createCategory, deleteCategory, renameCategory } from '#lib/api/categories.ts';
import Page from './+page.svelte';

const sneakers: OwnerCategory = { id: 'c1', name: 'Sneakers', slug: 'sneakers', product_count: 3 };
const sandal: OwnerCategory = { id: 'c2', name: 'Sandal', slug: 'sandal', product_count: 0 };

const owner = { id: 'u1', email: 'owner@test.id', name: 'Owner', role: 'owner' } as const;

const NAME_TAKEN = {
	ok: false,
	code: 'CATEGORY_NAME_TAKEN',
	message: 'Nama kategori sudah dipakai'
} as const;

function setup(categories: OwnerCategory[] = [sneakers, sandal]) {
	const user = userEvent.setup();
	render(Page, { props: { data: { user: owner, categories }, params: {} } });
	return user;
}

const row = (name: string) => {
	const cell = screen.getByRole('cell', { name });
	const tr = cell.closest('tr');
	if (!tr) throw new Error(`no row for ${name}`);
	return within(tr);
};

beforeEach(() => vi.clearAllMocks());

describe('categories page: list', () => {
	it('D-CAT-1: shows each category with its slug and product count', () => {
		setup();

		expect(screen.getAllByRole('columnheader').map((h) => h.textContent?.trim())).toEqual([
			'Nama',
			'Slug',
			'Produk',
			'Aksi'
		]);
		expect(row('Sneakers').getByRole('cell', { name: 'sneakers' })).toBeInTheDocument();
		expect(row('Sneakers').getByRole('cell', { name: '3' })).toBeInTheDocument();
		expect(row('Sandal').getByRole('cell', { name: '0' })).toBeInTheDocument();
	});

	it('D-CAT-1: shows an empty state when there are no categories', () => {
		setup([]);

		expect(screen.getByText('Belum ada kategori')).toBeInTheDocument();
	});
});

describe('categories page: create', () => {
	it('D-CAT-1: creates a category, adds it to the list, and confirms', async () => {
		const boots: OwnerCategory = { id: 'c3', name: 'Boots', slug: 'boots', product_count: 0 };
		vi.mocked(createCategory).mockResolvedValue({ ok: true, category: boots });
		const user = setup();

		await user.type(screen.getByLabelText('Nama kategori baru'), '  Boots ');
		await user.click(screen.getByRole('button', { name: 'Tambah kategori' }));

		expect(createCategory).toHaveBeenCalledWith('Boots');
		expect(row('Boots').getByRole('cell', { name: '0' })).toBeInTheDocument();
		expect(toast.success).toHaveBeenCalledWith('Kategori ditambahkan');
		expect(screen.getByLabelText('Nama kategori baru')).toHaveValue('');
	});

	it('D-CAT-1: shows CATEGORY_NAME_TAKEN on the name field', async () => {
		vi.mocked(createCategory).mockResolvedValue(NAME_TAKEN);
		const user = setup();

		const input = screen.getByLabelText('Nama kategori baru');
		await user.type(input, 'Sneakers');
		await user.click(screen.getByRole('button', { name: 'Tambah kategori' }));

		expect(input).toHaveAttribute('aria-invalid', 'true');
		expect(input).toHaveAccessibleDescription('Nama kategori sudah dipakai');
		expect(screen.getAllByRole('row')).toHaveLength(3); // header + 2 categories
		expect(toast.error).not.toHaveBeenCalled();
	});

	it('D-GEN-1: shows other create errors as an error toast', async () => {
		vi.mocked(createCategory).mockResolvedValue({
			ok: false,
			code: undefined,
			message: 'Terjadi kesalahan, coba lagi'
		});
		const user = setup();

		await user.type(screen.getByLabelText('Nama kategori baru'), 'Boots');
		await user.click(screen.getByRole('button', { name: 'Tambah kategori' }));

		expect(toast.error).toHaveBeenCalledWith('Terjadi kesalahan, coba lagi');
		expect(screen.getByLabelText('Nama kategori baru')).not.toHaveAttribute('aria-invalid');
	});
});

describe('categories page: rename', () => {
	it('D-CAT-1: renames a category inline and confirms', async () => {
		vi.mocked(renameCategory).mockResolvedValue({
			ok: true,
			category: { ...sneakers, name: 'Sepatu Kets', slug: 'sepatu-kets' }
		});
		const user = setup();

		await user.click(row('Sneakers').getByRole('button', { name: 'Ubah nama Sneakers' }));
		const input = screen.getByLabelText('Nama kategori');
		await user.clear(input);
		await user.type(input, 'Sepatu Kets');
		await user.click(screen.getByRole('button', { name: 'Simpan' }));

		expect(renameCategory).toHaveBeenCalledWith('c1', 'Sepatu Kets');
		expect(row('Sepatu Kets').getByRole('cell', { name: '3' })).toBeInTheDocument();
		expect(screen.queryByLabelText('Nama kategori')).not.toBeInTheDocument();
		expect(toast.success).toHaveBeenCalledWith('Kategori diperbarui');
	});

	it('D-CAT-1: shows CATEGORY_NAME_TAKEN on the inline field and keeps editing', async () => {
		vi.mocked(renameCategory).mockResolvedValue(NAME_TAKEN);
		const user = setup();

		await user.click(row('Sandal').getByRole('button', { name: 'Ubah nama Sandal' }));
		const input = screen.getByLabelText('Nama kategori');
		await user.clear(input);
		await user.type(input, 'Sneakers');
		await user.click(screen.getByRole('button', { name: 'Simpan' }));

		expect(input).toHaveAttribute('aria-invalid', 'true');
		expect(input).toHaveAccessibleDescription('Nama kategori sudah dipakai');
	});

	it('D-CAT-1: cancel leaves the name unchanged', async () => {
		const user = setup();

		await user.click(row('Sneakers').getByRole('button', { name: 'Ubah nama Sneakers' }));
		await user.type(screen.getByLabelText('Nama kategori'), ' X');
		await user.click(screen.getByRole('button', { name: 'Batal' }));

		expect(renameCategory).not.toHaveBeenCalled();
		expect(screen.getByRole('cell', { name: 'Sneakers' })).toBeInTheDocument();
	});
});

describe('categories page: delete', () => {
	it('D-CAT-2: deletes after confirming and removes the row', async () => {
		vi.mocked(deleteCategory).mockResolvedValue({ ok: true });
		const user = setup();

		await user.click(row('Sandal').getByRole('button', { name: 'Hapus kategori Sandal' }));
		expect(deleteCategory).not.toHaveBeenCalled();
		await user.click(row('Sandal').getByRole('button', { name: 'Ya, hapus' }));

		expect(deleteCategory).toHaveBeenCalledWith('c2');
		expect(screen.queryByRole('cell', { name: 'Sandal' })).not.toBeInTheDocument();
		expect(toast.success).toHaveBeenCalledWith('Kategori dihapus');
	});

	it('D-CAT-2: shows CATEGORY_IN_USE and keeps the row', async () => {
		vi.mocked(deleteCategory).mockResolvedValue({
			ok: false,
			code: 'CATEGORY_IN_USE',
			message: 'Kategori masih dipakai produk'
		});
		const user = setup();

		await user.click(row('Sneakers').getByRole('button', { name: 'Hapus kategori Sneakers' }));
		await user.click(row('Sneakers').getByRole('button', { name: 'Ya, hapus' }));

		const alert = screen.getByRole('alert');
		expect(alert).toHaveTextContent('Kategori masih dipakai produk');
		expect(alert).toHaveTextContent(
			'"Sneakers" dipakai 3 produk. Pindahkan produk ke kategori lain dulu.'
		);
		expect(toast.error).not.toHaveBeenCalled();
		expect(screen.getByRole('cell', { name: 'Sneakers' })).toBeInTheDocument();
	});

	it('D-CAT-2: the in-use alert clears on the next action', async () => {
		vi.mocked(deleteCategory).mockResolvedValue({
			ok: false,
			code: 'CATEGORY_IN_USE',
			message: 'Kategori masih dipakai produk'
		});
		const user = setup();

		await user.click(row('Sneakers').getByRole('button', { name: 'Hapus kategori Sneakers' }));
		await user.click(row('Sneakers').getByRole('button', { name: 'Ya, hapus' }));
		await user.click(row('Sandal').getByRole('button', { name: 'Ubah nama Sandal' }));

		expect(screen.queryByText('Kategori masih dipakai produk')).not.toBeInTheDocument();
	});
});
