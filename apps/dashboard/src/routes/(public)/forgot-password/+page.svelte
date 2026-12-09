<script lang="ts">
	import { requestPasswordReset, resetPassword } from '#lib/api/auth.ts';
	import { Button } from '#lib/components/ui/button/index.ts';
	import * as Card from '#lib/components/ui/card/index.ts';
	import * as Field from '#lib/components/ui/field/index.ts';
	import { Input } from '#lib/components/ui/input/index.ts';

	type Step = 'email' | 'reset' | 'done';

	let step = $state<Step>('email');
	let email = $state('');
	let code = $state('');
	let password = $state('');
	let errorText = $state('');
	let submitting = $state(false);

	async function onRequestCode(event: SubmitEvent) {
		event.preventDefault();
		submitting = true;
		errorText = '';

		const result = await requestPasswordReset(email);

		submitting = false;
		if (result.ok) step = 'reset';
		else errorText = result.message;
	}

	async function onReset(event: SubmitEvent) {
		event.preventDefault();
		submitting = true;
		errorText = '';

		const result = await resetPassword(email, code, password);

		submitting = false;
		if (result.ok) step = 'done';
		else errorText = result.message;
	}

	function requestNewCode() {
		step = 'email';
		code = '';
		password = '';
		errorText = '';
	}
</script>

<Card.Root class="w-full max-w-md">
	<Card.Header class="text-center">
		<Card.Title class="text-xl font-semibold">Lupa kata sandi</Card.Title>
		{#if step === 'email'}
			<Card.Description>
				Masukkan email akun pemilik toko untuk menerima kode reset
			</Card.Description>
		{/if}
	</Card.Header>
	<Card.Content>
		{#if step === 'email'}
			<form onsubmit={onRequestCode}>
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
					<Button type="submit" disabled={submitting}>
						{submitting ? 'Memproses…' : 'Kirim kode'}
					</Button>
					<a
						href="/login"
						class="text-muted-foreground text-center text-sm hover:text-foreground hover:underline"
					>
						Kembali ke halaman masuk
					</a>
				</Field.Group>
			</form>
		{:else if step === 'reset'}
			<form onsubmit={onReset}>
				<Field.Group>
					<p class="text-muted-foreground text-sm">
						Jika email terdaftar, kode sudah dikirim
						<span class="sr-only">ke {email}</span>
					</p>
					{#if errorText}
						<p role="alert" class="text-destructive text-sm">{errorText}</p>
					{/if}
					<Field.Field>
						<Field.Label for="code">Kode reset</Field.Label>
						<Input
							id="code"
							inputmode="numeric"
							autocomplete="one-time-code"
							maxlength={6}
							placeholder="123456"
							bind:value={code}
							required
						/>
					</Field.Field>
					<Field.Field>
						<Field.Label for="new-password">Kata sandi baru</Field.Label>
						<Input
							id="new-password"
							type="password"
							autocomplete="new-password"
							minlength={8}
							bind:value={password}
							required
						/>
						<Field.Description>Minimal 8 karakter</Field.Description>
					</Field.Field>
					<Button type="submit" disabled={submitting}>
						{submitting ? 'Memproses…' : 'Simpan kata sandi'}
					</Button>
					<Button type="button" variant="ghost" onclick={requestNewCode}>Minta kode baru</Button>
				</Field.Group>
			</form>
		{:else}
			<div class="flex flex-col gap-4 text-center">
				<p class="text-sm">Kata sandi berhasil diubah. Silakan masuk dengan kata sandi baru.</p>
				<Button href="/login">Masuk</Button>
			</div>
		{/if}
	</Card.Content>
</Card.Root>
