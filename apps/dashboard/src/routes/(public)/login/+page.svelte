<script lang="ts">
	import { Button } from '#lib/components/ui/button/index.ts';
	import * as Card from '#lib/components/ui/card/index.ts';
	import * as Field from '#lib/components/ui/field/index.ts';
	import { Input } from '#lib/components/ui/input/index.ts';
</script>

<div class="max-w-md">
	<Card.Root>
		<Card.Header class="text-center">
			<Card.Title class="text-xl font-semibold">Welcome Back</Card.Title>
			<Card.Description>Login with your Google account</Card.Description>
		</Card.Header>
		<Card.CardContent class="flex flex-col items-center">
			<Button variant="outline" class="w-full">
				<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">
					<path
						d="M12.48 10.92v3.28h7.84c-.24 1.84-.853 3.187-1.787 4.133-1.147 1.147-2.933 2.4-6.053 2.4-4.827 0-8.6-3.893-8.6-8.72s3.773-8.72 8.6-8.72c2.6 0 4.507 1.027 5.907 2.347l2.307-2.307C18.747 1.44 16.133 0 12.48 0 5.867 0 .307 5.387.307 12s5.56 12 12.173 12c3.573 0 6.267-1.173 8.373-3.36 2.16-2.16 2.84-5.213 2.84-7.667 0-.76-.053-1.467-.173-2.053H12.48z"
						fill="currentColor"
					/>
				</svg>
				Login with Google
			</Button>
			<Field.FieldSeparator class="w-full *:data-[slot=field-separator-content]:bg-card my-1">
				Or continue with
			</Field.FieldSeparator>
			<Field.Group>
				<Field.Field>
					<Field.FieldLabel for="email">Email</Field.FieldLabel>
					<Input id="email" type="email" placeholder="janedoe@email.com" required />
				</Field.Field>
				<Field.Field>
					<div class="flex items-center justify-between">
						<Field.FieldLabel for="password">Password</Field.FieldLabel>
						<a
							href="/forgot-password"
							class="text-muted-foreground hover:underline hover:text-black"
						>
							Forgot password?
						</a>
					</div>
					<Input id="password" type="password" placeholder="***" required />
				</Field.Field>
				<Field.Field>
					<Button>Login</Button>
					<p class="text-muted-foreground text-center">
						Dont have an account?
						<a href="/sign-up" class="underline hover:text-black">Sign Up</a>
					</p>
				</Field.Field>
			</Field.Group>
		</Card.CardContent>
	</Card.Root>

	<p class="text-muted-foreground text-center text-sm mx-16 mt-5">
		By clicking continue, you agree to our <a href="#" class="underline hover:text-black">
			Term of Service
		</a>
		and
		<a href="#" class="underline hover:text-black">Privacy Policy</a>
	</p>
</div>
