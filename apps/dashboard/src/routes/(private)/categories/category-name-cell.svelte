<script lang="ts">
	import type { OwnerCategory } from '@ginantaka/api-client';
	import * as Field from '#lib/components/ui/field/index.ts';
	import { Input } from '#lib/components/ui/input/index.ts';
	import { EDIT_FORM_ID, type CategoryEditor } from './category-editor.svelte.ts';

	let { category, editor }: { category: OwnerCategory; editor: CategoryEditor } = $props();

	function onsubmit(event: SubmitEvent) {
		event.preventDefault();
		editor.rename(category.id);
	}
</script>

{#if editor.editingId === category.id}
	<!-- The Simpan button lives in the actions cell and submits this form via `form=`. -->
	<form id={EDIT_FORM_ID} {onsubmit}>
		<Field.Field>
			<Field.Label for="edit-category" class="sr-only">Nama kategori</Field.Label>
			<Input
				id="edit-category"
				bind:value={editor.editName}
				required
				aria-invalid={editor.editError ? true : undefined}
				aria-describedby={editor.editError ? 'edit-category-error' : undefined}
			/>
			{#if editor.editError}
				<Field.Error id="edit-category-error">{editor.editError}</Field.Error>
			{/if}
		</Field.Field>
	</form>
{:else}
	<span class="font-medium">{category.name}</span>
{/if}
