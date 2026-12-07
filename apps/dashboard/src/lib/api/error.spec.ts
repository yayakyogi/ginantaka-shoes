import { describe, expect, it } from 'vitest';
import { errorMessage } from './error.ts';

describe('errorMessage', () => {
	it('D-AUTH-3: maps INVALID_CREDENTIALS', () => {
		expect(errorMessage('INVALID_CREDENTIALS')).toBe('Email atau password salah');
	});

	it('D-CAT-2: maps CATEGORY_IN_USE', () => {
		expect(errorMessage('CATEGORY_IN_USE')).toBe('Kategori masih dipakai produk');
	});

	it('D-GEN-1: falls back for unknown or missing codes', () => {
		expect(errorMessage('SOMETHING_NEW')).toBe('Terjadi kesalahan, coba lagi');
		expect(errorMessage(undefined)).toBe('Terjadi kesalahan, coba lagi');
	});
});
