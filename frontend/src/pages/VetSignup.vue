<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { Button, ErrorMessage, FormControl } from "frappe-ui";
import { call, errorText } from "../api";
import { cleanPhone } from "../format";

const form = ref({ full_name: "", email: "", phone: "", password: "" });
const consent = ref(false);
const loading = ref(false);
const error = ref("");

const passwordOk = computed(() => form.value.password.length >= 8);

watch(
	() => form.value.phone,
	(value) => {
		const clean = cleanPhone(value);
		if (clean !== value) form.value.phone = clean;
	}
);

async function submit() {
	loading.value = true;
	error.value = "";
	try {
		await call("sjayp_vet.api.auth.signup_vet", {
			...form.value,
			consent: consent.value ? 1 : 0,
		});
		await call("login", { usr: form.value.email, pwd: form.value.password });
		window.location.href = "/vet/application";
	} catch (e) {
		error.value = errorText(e);
		loading.value = false;
	}
}
</script>

<template>
	<form
		class="mx-auto max-w-sm space-y-4 rounded-lg border bg-white p-6"
		@submit.prevent="submit"
	>
		<h1 class="text-xl font-semibold">Join Sjayp Vet as a vet</h1>
		<p class="text-sm text-gray-600">
			You'll need your VCN registration number, a current licence and a Nigerian bank
			account.
		</p>
		<FormControl
			v-model="form.full_name"
			type="text"
			label="Full name (as on your licence)"
			maxlength="80"
			required
		/>
		<FormControl v-model="form.email" type="email" label="Email" maxlength="120" required />
		<FormControl
			v-model="form.phone"
			type="tel"
			label="Phone"
			placeholder="0803 123 4567"
			inputmode="tel"
			maxlength="14"
			required
		/>
		<FormControl
			v-model="form.password"
			type="password"
			label="Password (8+ characters)"
			minlength="8"
			required
		/>
		<label class="flex items-start gap-2 text-sm">
			<input v-model="consent" type="checkbox" class="mt-1" />
			<span
				>I agree to the vet terms and to Sjayp Vet verifying my registration with the
				VCN.</span
			>
		</label>
		<ErrorMessage :message="error" />
		<Button
			type="submit"
			variant="solid"
			class="w-full"
			:loading="loading"
			:disabled="!consent || !passwordOk"
			>Create account</Button
		>
	</form>
</template>
