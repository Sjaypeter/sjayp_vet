<script setup lang="ts">
import { onMounted, ref, watch } from "vue";
import { ErrorMessage, FormControl } from "frappe-ui";
import { call, errorText } from "../api";
import { naira } from "../format";
import { loadReference, reference } from "../reference";

const species = ref("");
const consultationType = ref("");
const vets = ref<any[]>([]);
const loading = ref(false);
const error = ref("");

async function load() {
	loading.value = true;
	error.value = "";
	try {
		vets.value = await call(
			"sjayp_vet.api.vets.list_vets",
			{
				species: species.value || undefined,
				consultation_type: consultationType.value || undefined,
			},
			"GET"
		);
	} catch (e) {
		error.value = errorText(e);
	} finally {
		loading.value = false;
	}
}

const fromFee = (vet: any) => Math.min(...vet.fees.map((f: any) => f.fee));
watch([species, consultationType], load);
onMounted(() => {
	loadReference();
	load();
});
</script>

<template>
	<div class="space-y-6">
		<div>
			<h1 class="text-2xl font-semibold">Talk to a verified vet by video</h1>
			<p class="text-gray-600">
				Every vet is checked against their VCN registration before they can take bookings.
			</p>
		</div>
		<div class="flex flex-wrap gap-4">
			<FormControl
				v-model="species"
				type="select"
				label="Animal"
				:options="[{ label: 'Any animal', value: '' }, ...(reference?.species ?? []).map((s: string) => ({ label: s, value: s }))]"
			/>
			<FormControl
				v-model="consultationType"
				type="select"
				label="Consultation"
				:options="[{ label: 'Any type', value: '' }, ...(reference?.consultation_types ?? []).map((t: any) => ({ label: t.name, value: t.name }))]"
			/>
		</div>
		<ErrorMessage :message="error" />
		<p v-if="loading" class="text-gray-500">Loading vets…</p>
		<p v-else-if="!vets.length" class="text-gray-500">No vets match these filters yet.</p>
		<div class="grid gap-4 sm:grid-cols-2">
			<router-link
				v-for="vet in vets"
				:key="vet.name"
				:to="`/vets/${vet.name}`"
				class="flex gap-4 rounded-lg border bg-white p-4 hover:border-brand-600"
			>
				<img
					v-if="vet.photo"
					:src="vet.photo"
					alt=""
					class="h-16 w-16 rounded-full object-cover"
				/>
				<div
					v-else
					class="flex h-16 w-16 items-center justify-center rounded-full bg-brand-50 text-xl text-brand-700"
				>
					{{ vet.full_name.charAt(0) }}
				</div>
				<div class="min-w-0">
					<div class="font-medium">{{ vet.full_name }}</div>
					<div class="text-sm text-gray-600">
						{{
							vet.rating_count
								? `★ ${Number(vet.rating_avg).toFixed(1)} (${vet.rating_count})`
								: "New on Sjayp Vet"
						}}
						<span v-if="vet.years_of_experience">
							· {{ vet.years_of_experience }} yrs</span
						>
					</div>
					<div class="truncate text-sm text-gray-500">{{ vet.species.join(", ") }}</div>
					<div class="text-sm">From {{ naira(fromFee(vet)) }}</div>
				</div>
			</router-link>
		</div>
	</div>
</template>
