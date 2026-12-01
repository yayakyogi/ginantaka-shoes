<script lang="ts">
	import Logo from '#lib/components/+logo.svelte';
	import type { LayoutProps } from '../$types';

	let { children }: LayoutProps = $props();
</script>

<div class="bg-secondary flex flex-col items-center justify-center h-screen w-full">
	<Logo className="mb-5" />
	{@render children()}
</div>
