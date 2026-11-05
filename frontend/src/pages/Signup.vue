<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { Button, ErrorMessage, FormControl } from "frappe-ui";
import { call, errorText } from "../api";
import { cleanPhone } from "../format";
import { loadReference, reference } from "../reference";

const form = ref({ full_name: "", email: "", phone: "", state: "", password: "" });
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
		await call("sjayp_vet.api.auth.signup_owner", {
			...form.value,
			consent: consent.value ? 1 : 0,
		});
		await call("login", { usr: form.value.email, pwd: form.value.password });
		window.location.href = "/vet/pets";
	} catch (e) {
		error.value = errorText(e);
		loading.value = false;
	}
}

onMounted(loadReference);
</script>

<template>
	<form
		class="mx-auto max-w-sm space-y-4 rounded-lg border bg-white p-6"
		@submit.prevent="submit"
	>
		<h1 class="text-xl font-semibold">Create your account</h1>
		<FormControl
			v-model="form.full_name"
			type="text"
			label="Full name"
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
			v-model="form.state"
			type="select"
			label="State"
			:options="[{ label: 'Choose…', value: '' }, ...(reference?.states ?? []).map((s: string) => ({ label: s, value: s }))]"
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
				>I agree to the terms and to Sjayp Vet processing my data under the Nigeria Data
				Protection Act.</span
			>
		</label>
		<ErrorMessage :message="error" />
		<Button
			type="submit"
			variant="solid"
			class="w-full"
			:loading="loading"
			:disabled="!consent || !passwordOk"
			>Sign up</Button
		>
		<p class="text-sm">
			Are you a vet?
			<router-link to="/become-a-vet" class="underline">Apply here</router-link>
		</p>
	</form>
</template>
