import createClient, { type ClientOptions } from 'openapi-fetch';

import type { components, paths } from './schema';

export type { components, paths };
export type ApiError = components['schemas']['ErrorResponse'];
export type User = components['schemas']['UserOut'];
export type OwnerCategory = components['schemas']['OwnerCategoryOut'];

/** Typed client for the Ginantaka Shoes API (ADR 0005). */
export function createApiClient(baseUrl: string, options: Omit<ClientOptions, 'baseUrl'> = {}) {
	return createClient<paths>({ baseUrl, ...options });
}

export type ApiClient = ReturnType<typeof createApiClient>;
