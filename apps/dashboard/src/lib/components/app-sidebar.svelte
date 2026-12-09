<script lang="ts">
	import SportShoe from '@lucide/svelte/icons/sport-shoe';
	import type { User } from '@ginantaka/api-client';
	import type { ComponentProps } from 'svelte';
	import { page } from '$app/state';
	import NavUser from '#lib/components/nav-user.svelte';
	import * as Sidebar from '#lib/components/ui/sidebar/index.js';
	import { isActive, navItems } from '#lib/nav.ts';

	let {
		user,
		collapsible = 'icon',
		...restProps
	}: ComponentProps<typeof Sidebar.Root> & { user: User } = $props();
</script>

<Sidebar.Root {collapsible} {...restProps}>
	<Sidebar.Header>
		<Sidebar.Menu>
			<Sidebar.MenuItem>
				<Sidebar.MenuButton size="lg">
					{#snippet child({ props })}
						<a href="/products" {...props}>
							<div
								class="bg-sidebar-primary text-sidebar-primary-foreground flex aspect-square size-8 items-center justify-center rounded-lg"
							>
								<SportShoe class="size-4" />
							</div>
							<div class="grid flex-1 text-start text-sm leading-tight">
								<span class="truncate font-medium">Ginantaka Shoes</span>
								<span class="truncate text-xs">Dashboard pemilik</span>
							</div>
						</a>
					{/snippet}
				</Sidebar.MenuButton>
			</Sidebar.MenuItem>
		</Sidebar.Menu>
	</Sidebar.Header>
	<Sidebar.Content>
		<Sidebar.Group>
			<Sidebar.GroupLabel>Menu</Sidebar.GroupLabel>
			<Sidebar.Menu>
				{#each navItems as item (item.url)}
					{@const active = isActive(page.url.pathname, item.url)}
					<Sidebar.MenuItem>
						<Sidebar.MenuButton isActive={active} tooltipContent={item.title}>
							{#snippet child({ props })}
								<a href={item.url} aria-current={active ? 'page' : undefined} {...props}>
									<item.icon />
									<span>{item.title}</span>
								</a>
							{/snippet}
						</Sidebar.MenuButton>
					</Sidebar.MenuItem>
				{/each}
			</Sidebar.Menu>
		</Sidebar.Group>
	</Sidebar.Content>
	<Sidebar.Footer>
		<NavUser {user} />
	</Sidebar.Footer>
	<Sidebar.Rail />
</Sidebar.Root>
