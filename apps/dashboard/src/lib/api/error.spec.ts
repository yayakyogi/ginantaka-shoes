import { describe, expect, it } from 'vitest';
import { errorMessage } from './error.ts';

describe('errorMessage', () => {
	it('D-AUTH-3: maps INVALID_CREDENTIALS', () => {
		expect(errorMessage('INVALID_CREDENTIALS')).toBe('Email atau password salah');
	});

	it('D-CAT-1: maps CATEGORY_NAME_TAKEN and CATEGORY_NOT_FOUND', () => {
		expect(errorMessage('CATEGORY_NAME_TAKEN')).toBe('Nama kategori sudah dipakai');
		expect(errorMessage('CATEGORY_NOT_FOUND')).toBe('Kategori tidak ditemukan');
	});

	it('D-CAT-2: maps CATEGORY_IN_USE', () => {
		expect(errorMessage('CATEGORY_IN_USE')).toBe('Kategori masih dipakai produk');
	});

	it('D-GEN-1: falls back for unknown or missing codes', () => {
		expect(errorMessage('SOMETHING_NEW')).toBe('Terjadi kesalahan, coba lagi');
		expect(errorMessage(undefined)).toBe('Terjadi kesalahan, coba lagi');
	});
});
