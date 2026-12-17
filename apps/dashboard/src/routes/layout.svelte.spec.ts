import { describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/svelte';
import { createRawSnippet } from 'svelte';
import { toast } from 'svelte-sonner';
import Layout from './+layout.svelte';

const children = createRawSnippet(() => ({ render: () => '<main>halaman</main>' }));

describe('root layout', () => {
	it('D-GEN-1: mounts the toaster so any page can show a toast', async () => {
		render(Layout, { props: { children, data: {}, params: {} } });

		toast.success('Kategori ditambahkan');

		expect(await screen.findByText('Kategori ditambahkan')).toBeInTheDocument();
		expect(screen.getByText('halaman')).toBeInTheDocument();
	});

	it('D-GEN-1: toasts stay light even when the OS prefers dark mode', async () => {
		// jsdom's matchMedia stub matches nothing, so `prefers-color-scheme: light` is false,
		// which mode-watcher reads as a dark OS.
		const { container } = render(Layout, { props: { children, data: {}, params: {} } });

		toast.success('Tersimpan');
		await screen.findByText('Tersimpan');

		expect(
			container.ownerDocument
				.querySelector('[data-sonner-toaster]')
				?.getAttribute('data-sonner-theme')
		).toBe('light');
	});
});
