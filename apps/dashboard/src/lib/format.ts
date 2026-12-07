const idr = new Intl.NumberFormat('id-ID', { maximumFractionDigits: 0 });

/** D-GEN-2: display only. Prices come from the API; never calculate them here. */
export const formatRupiah = (amount_idr: number): string => `Rp ${idr.format(amount_idr)}`;
