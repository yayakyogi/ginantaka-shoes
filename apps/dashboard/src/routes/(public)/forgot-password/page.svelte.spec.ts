import { beforeEach, describe, expect, it, vi } from 'vitest';
import { render, screen } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';

vi.mock('#lib/api/auth.ts', () => ({ requestPasswordReset: vi.fn(), resetPassword: vi.fn() }));

import { requestPasswordReset, resetPassword } from '#lib/api/auth.ts';
import Page from './+page.svelte';

const SENT = 'Jika email terdaftar, kode sudah dikirim';

async function goToResetStep(email = 'owner@test.id') {
	vi.mocked(requestPasswordReset).mockResolvedValue({ ok: true });
	const user = userEvent.setup();
	render(Page);
	await user.type(screen.getByLabelText('Email'), email);
	await user.click(screen.getByRole('button', { name: 'Kirim kode' }));
	await screen.findByText(SENT);
	return user;
}

async function submitReset(user: ReturnType<typeof userEvent.setup>) {
	await user.type(screen.getByLabelText('Kode reset'), '123456');
	await user.type(screen.getByLabelText('Kata sandi baru'), 'newsecret1');
	await user.click(screen.getByRole('button', { name: 'Simpan kata sandi' }));
}

beforeEach(() => vi.clearAllMocks());

describe('forgot password page', () => {
	it('D-AUTH-7: step 1 renders a required email field and a link back to /login', () => {
		render(Page);
		const email = screen.getByLabelText('Email');
		expect(email).toHaveAttribute('type', 'email');
		expect(email).toBeRequired();
		expect(screen.getByRole('link', { name: 'Kembali ke halaman masuk' })).toHaveAttribute(
			'href',
			'/login'
		);
	});

	it('D-AUTH-7: step 1 requests a code and always shows the sent message', async () => {
		await goToResetStep('unknown@test.id');

		expect(requestPasswordReset).toHaveBeenCalledWith('unknown@test.id');
		expect(screen.getByText(SENT)).toBeInTheDocument();
		expect(screen.getByLabelText('Kode reset')).toBeRequired();
	});

	it('D-AUTH-7: step 1 shows an error and stays when the request fails', async () => {
		vi.mocked(requestPasswordReset).mockResolvedValue({
			ok: false,
			message: 'Terjadi kesalahan, coba lagi'
		});
		const user = userEvent.setup();
		render(Page);
		await user.type(screen.getByLabelText('Email'), 'owner@test.id');
		await user.click(screen.getByRole('button', { name: 'Kirim kode' }));

		expect(await screen.findByRole('alert')).toHaveTextContent('Terjadi kesalahan, coba lagi');
		expect(screen.queryByLabelText('Kode reset')).not.toBeInTheDocument();
	});

	it('D-AUTH-7: step 2 requires a new password of at least 8 characters', async () => {
		await goToResetStep();
		const password = screen.getByLabelText('Kata sandi baru');
		expect(password).toHaveAttribute('type', 'password');
		expect(password).toHaveAttribute('minlength', '8');
		expect(password).toBeRequired();
	});

	it('D-AUTH-7: step 2 resets the password and shows success with a link to /login', async () => {
		vi.mocked(resetPassword).mockResolvedValue({ ok: true });
		const user = await goToResetStep();

		await submitReset(user);

		expect(resetPassword).toHaveBeenCalledWith('owner@test.id', '123456', 'newsecret1');
		expect(await screen.findByText(/Kata sandi berhasil diubah/)).toBeInTheDocument();
		expect(screen.getByRole('link', { name: 'Masuk' })).toHaveAttribute('href', '/login');
	});

	it('D-AUTH-7: step 2 shows the mapped reset error and stays on the form', async () => {
		vi.mocked(resetPassword).mockResolvedValue({
			ok: false,
			message: 'Kode reset sudah kedaluwarsa, minta kode baru'
		});
		const user = await goToResetStep();

		await submitReset(user);

		expect(await screen.findByRole('alert')).toHaveTextContent(
			'Kode reset sudah kedaluwarsa, minta kode baru'
		);
		expect(screen.getByLabelText('Kode reset')).toBeInTheDocument();
	});

	it('D-AUTH-7: "Minta kode baru" returns to step 1', async () => {
		const user = await goToResetStep();

		await user.click(screen.getByRole('button', { name: 'Minta kode baru' }));

		expect(screen.getByRole('button', { name: 'Kirim kode' })).toBeInTheDocument();
		expect(screen.getByLabelText('Email')).toHaveValue('owner@test.id');
		expect(screen.queryByLabelText('Kode reset')).not.toBeInTheDocument();
	});
});
