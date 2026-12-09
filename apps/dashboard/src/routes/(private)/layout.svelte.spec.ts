import { beforeEach, describe, expect, it, vi } from 'vitest';
import { createRawSnippet } from 'svelte';
import { render, screen, within } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';

const current = vi.hoisted(() => ({ url: new URL('http://localhost/products') }));

vi.mock('$app/state', () => ({ page: current }));
vi.mock('$app/navigation', () => ({ goto: vi.fn() }));
vi.mock('#lib/api/auth.ts', () => ({ logout: vi.fn() }));

import { goto } from '$app/navigation';
import { logout } from '#lib/api/auth.ts';
import Layout from './+layout.svelte';

const user = { id: 'u1', email: 'owner@test.id', name: 'Pemilik Toko', role: 'owner' as const };
const children = createRawSnippet(() => ({ render: () => '<p>Isi halaman</p>' }));

function renderAt(path: string) {
	current.url = new URL(`http://localhost${path}`);
	return render(Layout, { props: { data: { user }, params: {}, children } });
}

// The breadcrumb's current page also has role="link", so look for menu links inside the sidebar only.
const menuLink = (name: string) =>
	within(document.querySelector<HTMLElement>('[data-sidebar="content"]')!).getByRole('link', {
		name
	});

beforeEach(() => vi.clearAllMocks());

describe('private layout', () => {
	it('renders the page content', () => {
		renderAt('/products');
		expect(screen.getByText('Isi halaman')).toBeInTheDocument();
	});

	it('links the sidebar menus to their pages', () => {
		renderAt('/products');
		expect(menuLink('Produk')).toHaveAttribute('href', '/products');
		expect(menuLink('Kategori')).toHaveAttribute('href', '/categories');
	});

	it('marks the current menu active and shows it in the breadcrumb', () => {
		renderAt('/categories');
		expect(menuLink('Kategori')).toHaveAttribute('aria-current', 'page');
		expect(menuLink('Produk')).not.toHaveAttribute('aria-current');
		expect(screen.getByRole('navigation', { name: 'breadcrumb' })).toHaveTextContent('Kategori');
	});

	it('shows the owner name and email in the user menu', () => {
		renderAt('/products');
		expect(screen.getByText('Pemilik Toko')).toBeInTheDocument();
		expect(screen.getByText('owner@test.id')).toBeInTheDocument();
	});

	it('D-AUTH-6: "Keluar" in the user menu logs out and returns to /login', async () => {
		vi.mocked(logout).mockResolvedValue();
		const user$ = userEvent.setup();

		renderAt('/products');
		await user$.click(screen.getByRole('button', { name: /Pemilik Toko/ }));
		// jsdom cannot position the floating menu, so role queries treat its items as hidden
		// (and give them no accessible name); find the item by its text instead.
		const item = await screen.findByText('Keluar');
		expect(item).toHaveAttribute('role', 'menuitem');
		await user$.click(item);

		expect(logout).toHaveBeenCalledOnce();
		expect(goto).toHaveBeenCalledWith('/login');
	});
});
