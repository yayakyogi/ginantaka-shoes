import { defineEnvVars } from '@sveltejs/kit/env';

export const variables = defineEnvVars({
	PUBLIC_API_URL: {
		description: 'Base URL of the Ginantaka Shoes API, e.g. http://localhost:8000',
		// SPA with adapter-static (ADR 0002): no server, so the value is inlined at build time.
		public: true,
		static: true,
		schema: (value) => {
			if (!value) throw new Error('PUBLIC_API_URL is required');
			return new URL(value).origin;
		}
	}
});
