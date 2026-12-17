<script lang="ts">
	import CircleAlertIcon from '@lucide/svelte/icons/circle-alert';
	import PlusIcon from '@lucide/svelte/icons/plus';
	import DataTable from '#lib/components/data-table/data-table.svelte';
	import * as Alert from '#lib/components/ui/alert/index.ts';
	import { Button } from '#lib/components/ui/button/index.ts';
	import * as Field from '#lib/components/ui/field/index.ts';
	import { Input } from '#lib/components/ui/input/index.ts';
	import { CategoryEditor } from './category-editor.svelte.ts';
	import { categoryColumns } from './columns.ts';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();

	// svelte-ignore state_referenced_locally
	const editor = new CategoryEditor(data.categories);
	const columns = categoryColumns(editor);

	function onCreate(event: SubmitEvent) {
		event.preventDefault();
		editor.create();
	}
</script>

<svelte:head>
	<title>Kategori · Ginantaka Shoes</title>
</svelte:head>

<div class="flex w-full max-w-[880px] flex-col gap-4 pb-8">
	<div>
		<h1 class="text-2xl font-semibold tracking-tight">Kategori</h1>
		<p class="text-muted-foreground mt-1 text-sm">
			Kategori tampil sebagai filter di aplikasi. Kategori yang masih dipakai produk tidak bisa
			dihapus.
		</p>
	</div>

	{#if editor.inUse}
		<Alert.Root variant="destructive">
			<CircleAlertIcon />
			<Alert.Title>Kategori masih dipakai produk</Alert.Title>
			<Alert.Description>
				"{editor.inUse.name}" dipakai {editor.inUse.product_count} produk. Pindahkan produk ke kategori
				lain dulu.
			</Alert.Description>
		</Alert.Root>
	{/if}

	<form onsubmit={onCreate} class="flex flex-wrap items-start gap-2">
		<Field.Field class="max-w-[360px] flex-[1_1_260px]">
			<Field.Label for="new-category" class="sr-only">Nama kategori baru</Field.Label>
			<Input
				id="new-category"
				placeholder="Nama kategori baru"
				bind:value={editor.newName}
				required
				aria-invalid={editor.newNameError ? true : undefined}
				aria-describedby={editor.newNameError ? 'new-category-error' : undefined}
			/>
			{#if editor.newNameError}
				<Field.Error id="new-category-error">{editor.newNameError}</Field.Error>
			{/if}
		</Field.Field>
		<Button type="submit" disabled={editor.busy}>
			<PlusIcon />
			Tambah kategori
		</Button>
	</form>

	<DataTable
		{columns}
		data={editor.categories}
		getRowId={(c) => c.id}
		emptyText="Belum ada kategori"
	/>
</div>
