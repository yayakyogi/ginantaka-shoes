<script lang="ts">
	import SportShoe from '@lucide/svelte/icons/sport-shoe';
	import { cn } from '#lib/utils.ts';
	let { className = '', withLabel = true } = $props();
</script>

<div class={cn('flex items-center gap-2', className)}>
	<div class="bg-black rounded-lg p-1.5">
		<SportShoe size={20} class="text-white" />
	</div>
	{#if withLabel}
		<h1 class="text-base">Ginantaka Shoes</h1>
	{/if}
</div>
