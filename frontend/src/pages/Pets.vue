<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { Button, ErrorMessage, FormControl } from "frappe-ui";
import { call, errorText } from "../api";
import { loadReference, reference } from "../reference";

const ENTRY_TYPES = ["Allergy", "Condition", "Vaccination", "Surgery", "Medication"];
const pets = ref<any[]>([]);
const form = ref<any>(null);
const saving = ref(false);
const error = ref("");

const blank = () => ({
	pet_name: "",
	species: "",
	breed: "",
	sex: "",
	neutered: 0,
	date_of_birth: "",
	approx_age_months: null,
	weight_kg: null,
	microchip_no: "",
	medical_history: [] as any[],
});

const breeds = computed(() =>
	(reference.value?.breeds ?? []).filter((b: any) => b.species === form.value?.species)
);

async function load() {
	pets.value = await call("sjayp_vet.api.pets.list_pets", {}, "GET");
}

async function edit(name?: string) {
	error.value = "";
	form.value = name ? await call("sjayp_vet.api.pets.get_pet", { name }, "GET") : blank();
}

async function save() {
	saving.value = true;
	error.value = "";
	try {
		const data = Object.fromEntries(
			Object.entries(form.value).map(([k, v]) => [k, v === "" ? null : v])
		);
		await call("sjayp_vet.api.pets.save_pet", { data });
		form.value = null;
		await load();
	} catch (e) {
		error.value = errorText(e);
	} finally {
		saving.value = false;
	}
}

async function archive(name: string) {
	if (!window.confirm("Remove this animal from your list?")) return;
	await call("sjayp_vet.api.pets.archive_pet", { name });
	form.value = null;
	await load();
}

onMounted(() => {
	loadReference();
	load().catch((e) => (error.value = errorText(e)));
});
</script>

<template>
	<div class="space-y-4">
		<div class="flex items-center">
			<h1 class="mr-auto text-2xl font-semibold">My pets</h1>
			<Button v-if="!form" variant="solid" @click="edit()">Add an animal</Button>
		</div>
		<ErrorMessage :message="error" />

		<form v-if="form" class="space-y-4 rounded-lg border bg-white p-4" @submit.prevent="save">
			<div class="grid gap-4 sm:grid-cols-2">
				<FormControl
					v-model="form.pet_name"
					type="text"
					label="Name"
					maxlength="60"
					required
				/>
				<FormControl
					v-model="form.species"
					type="select"
					label="Species"
					:options="[{ label: 'Choose…', value: '' }, ...(reference?.species ?? []).map((s: string) => ({ label: s, value: s }))]"
					@update:model-value="form.breed = ''"
				/>
				<FormControl
					v-model="form.breed"
					type="select"
					label="Breed"
					:options="[{ label: 'Unknown / not listed', value: '' }, ...breeds.map((b: any) => ({ label: b.breed_name, value: b.name }))]"
				/>
				<FormControl
					v-model="form.sex"
					type="select"
					label="Sex"
					:options="[
						{ label: 'Unknown', value: '' },
						{ label: 'Male', value: 'Male' },
						{ label: 'Female', value: 'Female' },
					]"
				/>
				<FormControl
					v-model="form.date_of_birth"
					type="date"
					label="Date of birth (if known)"
				/>
				<FormControl
					v-model="form.approx_age_months"
					type="number"
					label="Approx. age in months (if no birth date)"
					min="0"
					max="600"
				/>
				<FormControl
					v-model="form.weight_kg"
					type="number"
					label="Weight (kg)"
					min="0"
					max="2000"
					step="0.1"
				/>
				<FormControl
					v-model="form.microchip_no"
					type="text"
					label="Microchip number"
					maxlength="20"
				/>
			</div>
			<label class="flex items-center gap-2 text-sm">
				<input v-model="form.neutered" type="checkbox" :true-value="1" :false-value="0" />
				Neutered / spayed
			</label>

			<div class="space-y-2">
				<div class="flex items-center">
					<h2 class="mr-auto font-medium">Medical history</h2>
					<Button
						type="button"
						@click="
							form.medical_history.push({
								entry_type: 'Vaccination',
								detail: '',
								date: '',
							})
						"
						>Add entry</Button
					>
				</div>
				<div
					v-for="(row, i) in form.medical_history"
					:key="i"
					class="grid items-end gap-2 sm:grid-cols-[10rem_1fr_10rem_auto]"
				>
					<FormControl v-model="row.entry_type" type="select" :options="ENTRY_TYPES" />
					<FormControl
						v-model="row.detail"
						type="text"
						placeholder="e.g. Rabies vaccine"
						maxlength="140"
					/>
					<FormControl v-model="row.date" type="date" />
					<Button
						type="button"
						variant="ghost"
						@click="form.medical_history.splice(i, 1)"
						>Remove</Button
					>
				</div>
			</div>

			<div class="flex gap-2">
				<Button type="submit" variant="solid" :loading="saving">Save</Button>
				<Button type="button" @click="form = null">Cancel</Button>
				<Button
					v-if="form.name"
					type="button"
					variant="ghost"
					class="ml-auto"
					@click="archive(form.name)"
					>Remove animal</Button
				>
			</div>
		</form>

		<p v-if="!pets.length && !form" class="text-gray-500">
			Add your first animal to book a consultation.
		</p>
		<div class="grid gap-3 sm:grid-cols-2">
			<button
				v-for="p in pets"
				:key="p.name"
				class="rounded-lg border bg-white p-4 text-left hover:border-brand-600"
				@click="edit(p.name)"
			>
				<div class="font-medium">{{ p.pet_name }}</div>
				<div class="text-sm text-gray-600">
					{{ p.species }}<span v-if="p.breed"> · {{ p.breed }}</span>
				</div>
			</button>
		</div>
	</div>
</template>
