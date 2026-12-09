<script lang="ts">
	import { goto } from '$app/navigation';
	import { login } from '#lib/api/auth.ts';
	import { Button } from '#lib/components/ui/button/index.ts';
	import * as Card from '#lib/components/ui/card/index.ts';
	import * as Field from '#lib/components/ui/field/index.ts';
	import { Input } from '#lib/components/ui/input/index.ts';

	let email = $state('');
	let password = $state('');
	let errorText = $state('');
	let submitting = $state(false);

	async function onsubmit(event: SubmitEvent) {
		event.preventDefault();
		submitting = true;
		errorText = '';

		const result = await login(email, password);

		submitting = false;
		if (result.ok) await goto('/products');
		else errorText = result.message;
	}
</script>

<Card.Root class="w-full max-w-md">
	<Card.Header class="text-center">
		<Card.Title class="text-xl font-semibold">Masuk ke Dashboard</Card.Title>
		<Card.Description>Gunakan akun pemilik toko</Card.Description>
	</Card.Header>
	<Card.Content>
		<form {onsubmit}>
			<Field.Group>
				{#if errorText}
					<p role="alert" class="text-destructive text-sm">{errorText}</p>
				{/if}
				<Field.Field>
					<Field.Label for="email">Email</Field.Label>
					<Input
						id="email"
						type="email"
						autocomplete="email"
						placeholder="pemilik@toko.id"
						bind:value={email}
						required
					/>
				</Field.Field>
				<Field.Field>
					<div class="flex items-center justify-between">
						<Field.Label for="password">Kata sandi</Field.Label>
						<a
							href="/forgot-password"
							class="text-muted-foreground text-sm hover:text-foreground hover:underline"
						>
							Lupa kata sandi?
						</a>
					</div>
					<Input
						id="password"
						type="password"
						autocomplete="current-password"
						bind:value={password}
						required
					/>
				</Field.Field>
				<Button type="submit" disabled={submitting}>
					{submitting ? 'Memproses…' : 'Masuk'}
				</Button>
			</Field.Group>
		</form>
	</Card.Content>
</Card.Root>
