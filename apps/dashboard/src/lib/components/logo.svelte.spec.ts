import { describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/svelte';
import Logo from './+logo.svelte';

// Layout component shared by public and app layouts (no AC ID of its own).
describe('Logo', () => {
	it('shows the store name by default', () => {
		render(Logo);
		expect(screen.getByText('Ginantaka Shoes')).toBeInTheDocument();
	});

	it('hides the store name when withLabel is false', () => {
		render(Logo, { withLabel: false });
		expect(screen.queryByText('Ginantaka Shoes')).not.toBeInTheDocument();
	});

	it('merges className onto the root element', () => {
		const { container } = render(Logo, { className: 'mb-5' });
		expect(container.firstElementChild).toHaveClass('flex', 'mb-5');
	});
});
