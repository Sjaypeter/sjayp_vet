<script setup lang="ts">
import { FrappeUIProvider } from "frappe-ui";
import { call } from "./api";
import { session } from "./session";

async function logout() {
	await call("logout", {}, "GET").catch(() => null);
	window.location.href = "/vet";
}
</script>

<template>
	<FrappeUIProvider>
		<div class="min-h-screen bg-gray-50 text-gray-900">
			<div class="bg-amber-50 px-4 py-2 text-center text-sm text-amber-900">
				Emergency? Take your animal to the nearest veterinary clinic now. Video consults
				are not for emergencies.
			</div>
			<header class="border-b bg-white">
				<nav class="mx-auto flex max-w-5xl flex-wrap items-center gap-4 px-4 py-3 text-sm">
					<router-link to="/" class="mr-auto text-lg font-semibold text-brand-700"
						>Sjayp Vet</router-link
					>
					<router-link to="/">Find a vet</router-link>
					<template v-if="session.isPetOwner">
						<router-link to="/pets">My pets</router-link>
						<router-link to="/consults">My consults</router-link>
					</template>
					<router-link v-if="session.isVetApplicant || session.isVet" to="/application"
						>My application</router-link
					>
					<a v-if="session.isVet" href="/app">Vet desk</a>
					<template v-if="session.loggedIn">
						<span class="text-gray-500">{{ session.fullName }}</span>
						<button class="text-gray-600 underline" @click="logout">Log out</button>
					</template>
					<template v-else>
						<router-link to="/login">Log in</router-link>
						<router-link
							to="/signup"
							class="rounded bg-brand-700 px-3 py-1.5 text-white hover:bg-brand-800"
							>Sign up</router-link
						>
					</template>
				</nav>
			</header>
			<main class="mx-auto max-w-5xl px-4 py-6">
				<router-view />
			</main>
		</div>
	</FrappeUIProvider>
</template>
