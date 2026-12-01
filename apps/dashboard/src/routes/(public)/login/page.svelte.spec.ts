import { describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/svelte';
import Page from './+page.svelte';

// UI-only tests. Submit behaviour (D-AUTH-1/2/3) is added with the auth logic.
describe('login page', () => {
	it('D-AUTH-1: renders a required email field linked to its label', () => {
		render(Page);
		const email = screen.getByLabelText('Email');
		expect(email).toHaveAttribute('type', 'email');
		expect(email).toBeRequired();
	});

	it('D-AUTH-1: renders a required password field linked to its label', () => {
		render(Page);
		const password = screen.getByLabelText('Password');
		expect(password).toHaveAttribute('type', 'password');
		expect(password).toBeRequired();
	});

	it('D-AUTH-1: renders the login button', () => {
		render(Page);
		expect(screen.getByRole('button', { name: 'Login' })).toBeInTheDocument();
	});

	it('D-AUTH-7: links to the forgot password page', () => {
		render(Page);
		expect(screen.getByRole('link', { name: 'Forgot password?' })).toHaveAttribute(
			'href',
			'/forgot-password'
		);
	});
});
