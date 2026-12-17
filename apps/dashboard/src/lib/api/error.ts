/** Rule #3: clients map `code`, never parse `message`. */
const MESSAGES: Record<string, string> = {
	INVALID_CREDENTIALS: 'Email atau password salah',
	RESET_CODE_INVALID: 'Kode reset salah',
	RESET_CODE_EXPIRED: 'Kode reset sudah kedaluwarsa, minta kode baru',
	RESET_TOO_MANY_ATTEMPTS: 'Terlalu banyak percobaan, minta kode baru',
	CATEGORY_NAME_TAKEN: 'Nama kategori sudah dipakai',
	CATEGORY_NOT_FOUND: 'Kategori tidak ditemukan',
	CATEGORY_IN_USE: 'Kategori masih dipakai produk',
	BRAND_NAME_TAKEN: 'Nama merek sudah dipakai',
	BRAND_IN_USE: 'Merek masih dipakai produk',
	VARIANT_EXISTS: 'Varian dengan ukuran dan warna ini sudah ada',
	SKU_TAKEN: 'SKU sudah dipakai',
	IMAGE_LIMIT_REACHED: 'Maksimal 5 foto',
	IMAGE_TOO_LARGE: 'Ukuran file terlalu besar',
	UNSUPPORTED_IMAGE_TYPE: 'Format file harus JPEG, PNG, atau WebP',
	NOT_FOUND: 'Data tidak ditemukan',
	FORBIDDEN: 'Anda tidak punya akses',
	VALIDATION_ERROR: 'Periksa kembali isian Anda'
};

export const errorMessage = (code: string | undefined): string =>
	(code && MESSAGES[code]) || 'Terjadi kesalahan, coba lagi';
