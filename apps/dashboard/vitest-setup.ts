import '@testing-library/jest-dom/vitest';

// jsdom has no matchMedia; the sidebar's IsMobile (svelte/reactivity MediaQuery) needs it.
// Report "desktop" (no media query matches) unless a test overrides it.
if (!window.matchMedia) {
	window.matchMedia = (query: string) =>
		({
			matches: false,
			media: query,
			onchange: null,
			addEventListener: () => {},
			removeEventListener: () => {},
			addListener: () => {},
			removeListener: () => {},
			dispatchEvent: () => false
		}) as MediaQueryList;
}
