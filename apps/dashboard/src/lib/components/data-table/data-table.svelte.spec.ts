import { describe, expect, it } from 'vitest';
import { render, screen, within } from '@testing-library/svelte';
import { createRawSnippet } from 'svelte';
import { renderSnippet } from '@tanstack/svelte-table';
import { columnHelper } from './features.ts';
import DataTable from './data-table.svelte';

type Shoe = { id: string; name: string; stock: number };

const col = columnHelper<Shoe>();

const stockBadge = createRawSnippet<[{ stock: number }]>((params) => ({
	render: () => `<strong>${params().stock} pcs</strong>`
}));

const columns = col.columns([
	col.accessor('name', { header: 'Nama' }),
	col.display({
		id: 'stock',
		header: 'Stok',
		cell: ({ row }) => renderSnippet(stockBadge, { stock: row.original.stock })
	})
]);

const shoes: Shoe[] = [
	{ id: 's1', name: 'Runner', stock: 4 },
	{ id: 's2', name: 'Loafer', stock: 0 }
];

describe('DataTable', () => {
	it('D-CAT-1: renders a header per column and a row per item', () => {
		render(DataTable<Shoe>, { props: { columns, data: shoes } });

		expect(screen.getAllByRole('columnheader').map((h) => h.textContent?.trim())).toEqual([
			'Nama',
			'Stok'
		]);
		const [, first, second] = screen.getAllByRole('row');
		expect(within(first).getByRole('cell', { name: 'Runner' })).toBeInTheDocument();
		expect(within(second).getByRole('cell', { name: 'Loafer' })).toBeInTheDocument();
	});

	it('D-CAT-1: renders custom cells from the column definition', () => {
		render(DataTable<Shoe>, { props: { columns, data: shoes } });

		expect(screen.getByText('4 pcs').tagName).toBe('STRONG');
	});

	it('D-CAT-1: shows the empty text when there is no data', () => {
		render(DataTable<Shoe>, { props: { columns, data: [], emptyText: 'Belum ada sepatu' } });

		expect(screen.getByRole('cell', { name: 'Belum ada sepatu' })).toBeInTheDocument();
	});

	it('D-CAT-1: re-renders when the data prop changes', async () => {
		const { rerender } = render(DataTable<Shoe>, { props: { columns, data: shoes } });

		await rerender({ columns, data: [shoes[1]] });

		expect(screen.queryByRole('cell', { name: 'Runner' })).not.toBeInTheDocument();
		expect(screen.getByRole('cell', { name: 'Loafer' })).toBeInTheDocument();
	});
});
