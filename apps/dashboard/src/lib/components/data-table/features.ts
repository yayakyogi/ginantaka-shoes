import { createColumnHelper, tableFeatures, type RowData } from '@tanstack/svelte-table';

/**
 * TanStack Table v9 features shared by every DataTable. Only what is registered here is
 * bundled; add sorting, filtering or pagination here when a page needs it.
 */
export const features = tableFeatures({});

export type DataTableFeatures = typeof features;

/** Typed column helper for a DataTable row type: `const col = columnHelper<Category>()`. */
export const columnHelper = <TData extends RowData>() =>
	createColumnHelper<DataTableFeatures, TData>();
