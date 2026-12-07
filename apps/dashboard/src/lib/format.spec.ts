import { describe, expect, it } from 'vitest';
import { formatRupiah } from './format.ts';

describe('Rupiah format', () => {
	it('D-GEN-2: formats integer IDR with dot separators', () => {
		expect(formatRupiah(125000)).toBe('Rp 125.000');
	});

	it('D-GEN-2: formats zero', () => {
		expect(formatRupiah(0)).toBe('Rp 0');
	});
});
