<script setup lang="ts">
import { ref } from "vue";
import { useRoute } from "vue-router";
import { Button, ErrorMessage, FormControl } from "frappe-ui";
import { call, errorText } from "../api";

const route = useRoute();
const email = ref("");
const password = ref("");
const loading = ref(false);
const error = ref("");

function safeNext() {
	const next = String(route.query.next ?? "");
	return next.startsWith("/") && !next.startsWith("//") ? next : "/consults";
}

async function submit() {
	loading.value = true;
	error.value = "";
	try {
		await call("login", { usr: email.value, pwd: password.value });
		window.location.href = `/vet${safeNext()}`;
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
		<h1 class="text-xl font-semibold">Log in</h1>
		<FormControl v-model="email" type="email" label="Email" required />
		<FormControl v-model="password" type="password" label="Password" required />
		<ErrorMessage :message="error" />
		<Button type="submit" variant="solid" class="w-full" :loading="loading">Log in</Button>
		<p class="text-sm">
			New here? <router-link to="/signup" class="underline">Create an account</router-link>
		</p>
		<p class="text-sm"><a href="/login#forgot" class="underline">Forgot password?</a></p>
	</form>
</template>
