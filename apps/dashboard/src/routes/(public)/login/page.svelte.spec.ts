import { beforeEach, describe, expect, it, vi } from 'vitest';
import { render, screen } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';

vi.mock('$app/navigation', () => ({ goto: vi.fn() }));
vi.mock('#lib/api/auth.ts', () => ({ login: vi.fn() }));

import { goto } from '$app/navigation';
import { login } from '#lib/api/auth.ts';
import Page from './+page.svelte';

async function fillAndSubmit(email = 'owner@test.id', password = 'secret123') {
	const user = userEvent.setup();
	render(Page);
	await user.type(screen.getByLabelText('Email'), email);
	await user.type(screen.getByLabelText('Kata sandi'), password);
	await user.click(screen.getByRole('button', { name: 'Masuk' }));
}

beforeEach(() => vi.clearAllMocks());

describe('login page', () => {
	it('D-AUTH-1: renders a required email field linked to its label', () => {
		render(Page);
		const email = screen.getByLabelText('Email');
		expect(email).toHaveAttribute('type', 'email');
		expect(email).toBeRequired();
	});

	it('D-AUTH-1: renders a required password field linked to its label', () => {
		render(Page);
		const password = screen.getByLabelText('Kata sandi');
		expect(password).toHaveAttribute('type', 'password');
		expect(password).toBeRequired();
	});

	it('D-AUTH-1: submits the typed credentials and redirects to /products', async () => {
		vi.mocked(login).mockResolvedValue({ ok: true });

		await fillAndSubmit();

		expect(login).toHaveBeenCalledWith('owner@test.id', 'secret123');
		expect(goto).toHaveBeenCalledWith('/products');
	});

	it('D-AUTH-2: shows the no-access message and stays on the page', async () => {
		vi.mocked(login).mockResolvedValue({
			ok: false,
			message: 'Akun ini tidak punya akses dashboard'
		});

		await fillAndSubmit('c@test.id');

		expect(await screen.findByRole('alert')).toHaveTextContent(
			'Akun ini tidak punya akses dashboard'
		);
		expect(goto).not.toHaveBeenCalled();
	});

	it('D-AUTH-3: shows the invalid credentials message', async () => {
		vi.mocked(login).mockResolvedValue({ ok: false, message: 'Email atau password salah' });

		await fillAndSubmit('owner@test.id', 'wrongpass');

		expect(await screen.findByRole('alert')).toHaveTextContent('Email atau password salah');
		expect(goto).not.toHaveBeenCalled();
	});

	it('D-AUTH-7: links to the forgot password page', () => {
		render(Page);
		expect(screen.getByRole('link', { name: 'Lupa kata sandi?' })).toHaveAttribute(
			'href',
			'/forgot-password'
		);
	});
});
