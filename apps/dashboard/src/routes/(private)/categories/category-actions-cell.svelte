<script lang="ts">
	import type { OwnerCategory } from '@ginantaka/api-client';
	import PencilIcon from '@lucide/svelte/icons/pencil';
	import TrashIcon from '@lucide/svelte/icons/trash';
	import { Button } from '#lib/components/ui/button/index.ts';
	import { EDIT_FORM_ID, type CategoryEditor } from './category-editor.svelte.ts';

	let { category, editor }: { category: OwnerCategory; editor: CategoryEditor } = $props();
</script>

<div class="flex justify-end gap-1 whitespace-nowrap">
	{#if editor.editingId === category.id}
		<Button size="sm" variant="ghost" onclick={() => editor.cancelEdit()}>Batal</Button>
		<Button type="submit" form={EDIT_FORM_ID} size="sm" disabled={editor.busy}>Simpan</Button>
	{:else if editor.confirmingId === category.id}
		<Button size="sm" variant="ghost" onclick={() => editor.cancelDelete()}>Batal</Button>
		<Button
			size="sm"
			variant="destructive"
			disabled={editor.busy}
			onclick={() => editor.remove(category)}
		>
			Ya, hapus
		</Button>
	{:else}
		<Button
			size="icon-sm"
			variant="ghost"
			aria-label={`Ubah nama ${category.name}`}
			onclick={() => editor.startEdit(category)}
		>
			<PencilIcon />
		</Button>
		<Button
			size="icon-sm"
			variant="ghost"
			aria-label={`Hapus kategori ${category.name}`}
			onclick={() => editor.askDelete(category.id)}
		>
			<TrashIcon />
		</Button>
	{/if}
</div>
