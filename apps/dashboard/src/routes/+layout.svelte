<script lang="ts">
	import './layout.css';
	import favicon from '#lib/assets/favicon.svg';
	import { Toaster } from '#lib/components/ui/sonner/index.ts';
	import type { LayoutProps } from './$types';

	let { children }: LayoutProps = $props();
</script>

<svelte:head>
	<link rel="icon" href={favicon} />
</svelte:head>

<!-- D-GEN-1: one toaster for every page; call `toast` from svelte-sonner to show a message. -->
<!-- theme="light": the app has no dark mode yet; without it, mode-watcher follows the OS. -->
<Toaster theme="light" richColors position="top-right" />

{@render children()}
