import type { OwnerCategory } from '@ginantaka/api-client';
import { createRawSnippet } from 'svelte';
import { renderComponent, renderSnippet } from '@tanstack/svelte-table';
import { columnHelper } from '#lib/components/data-table/features.ts';
import CategoryActionsCell from './category-actions-cell.svelte';
import CategoryNameCell from './category-name-cell.svelte';
import type { CategoryEditor } from './category-editor.svelte.ts';

const col = columnHelper<OwnerCategory>();

const escape = (text: string) => text.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

/** A cell or header with fixed classes around plain text (escaped: raw snippets are HTML). */
const styled = (className: string) =>
	createRawSnippet<[string]>((text) => ({
		render: () => `<span class="${className}">${escape(text())}</span>`
	}));

const slugText = styled('text-muted-foreground font-mono text-[13px]');
const rightText = styled('block text-right tabular-nums');
const srOnly = styled('sr-only');

/** D-CAT-1 list columns, as in the Kategori wireframe: Nama, Slug, Produk, actions. */
export function categoryColumns(editor: CategoryEditor) {
	return col.columns([
		col.accessor('name', {
			header: 'Nama',
			cell: ({ row }) => renderComponent(CategoryNameCell, { category: row.original, editor })
		}),
		col.accessor('slug', {
			header: 'Slug',
			cell: ({ getValue }) => renderSnippet(slugText, getValue())
		}),
		col.accessor('product_count', {
			header: () => renderSnippet(rightText, 'Produk'),
			cell: ({ getValue }) => renderSnippet(rightText, String(getValue()))
		}),
		col.display({
			id: 'actions',
			header: () => renderSnippet(srOnly, 'Aksi'),
			cell: ({ row }) => renderComponent(CategoryActionsCell, { category: row.original, editor })
		})
	]);
}
