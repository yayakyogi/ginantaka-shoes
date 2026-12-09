import PackageIcon from '@lucide/svelte/icons/package';
import TagsIcon from '@lucide/svelte/icons/tags';

/** Sidebar menus of the private area; the header breadcrumb reuses their titles. */
export const navItems = [
	{ title: 'Produk', url: '/products', icon: PackageIcon },
	{ title: 'Kategori', url: '/categories', icon: TagsIcon }
];

export const isActive = (pathname: string, url: string) =>
	pathname === url || pathname.startsWith(`${url}/`);

export const currentNavItem = (pathname: string) =>
	navItems.find((item) => isActive(pathname, item.url));
