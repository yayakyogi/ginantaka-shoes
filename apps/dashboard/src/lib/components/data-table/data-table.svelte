<script lang="ts" generics="TData extends RowData">
	import { createTable, FlexRender, type ColumnDef, type RowData } from '@tanstack/svelte-table';
	import * as Table from '#lib/components/ui/table/index.ts';
	import { features, type DataTableFeatures } from './features.ts';

	type Props = {
		columns: ColumnDef<DataTableFeatures, TData>[];
		data: TData[];
		/** Stable row identity, so a row's cell state survives inserts and deletes. */
		getRowId?: (row: TData, index: number) => string;
		emptyText?: string;
	};

	let { columns, data, getRowId, emptyText = 'Tidak ada data' }: Props = $props();

	const table = createTable({
		features,
		get data() {
			return data;
		},
		get columns() {
			return columns;
		},
		get getRowId() {
			return getRowId;
		}
	});
</script>

<div class="overflow-hidden rounded-md border">
	<Table.Root>
		<Table.Header>
			{#each table.getHeaderGroups() as headerGroup (headerGroup.id)}
				<Table.Row>
					{#each headerGroup.headers as header (header.id)}
						<Table.Head colspan={header.colSpan}>
							{#if !header.isPlaceholder}
								<FlexRender {header} />
							{/if}
						</Table.Head>
					{/each}
				</Table.Row>
			{/each}
		</Table.Header>
		<Table.Body>
			{#each table.getRowModel().rows as row (row.id)}
				<Table.Row>
					{#each row.getAllCells() as cell (cell.id)}
						<Table.Cell>
							<FlexRender {cell} />
						</Table.Cell>
					{/each}
				</Table.Row>
			{:else}
				<Table.Row>
					<Table.Cell colspan={columns.length} class="text-muted-foreground h-24 text-center">
						{emptyText}
					</Table.Cell>
				</Table.Row>
			{/each}
		</Table.Body>
	</Table.Root>
</div>
