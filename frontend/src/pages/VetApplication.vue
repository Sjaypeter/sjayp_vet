<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { Badge, Button, ErrorMessage, FormControl } from "frappe-ui";
import { call, errorText, uploadPrivate } from "../api";
import { cleanPhone, digitsOnly, hhmm, naira, WEEKDAYS } from "../format";
import { loadReference, reference } from "../reference";

const FIELDS = [
	"full_name",
	"phone",
	"bio",
	"years_of_experience",
	"vcn_registration_no",
	"licence_expiry",
	"licence_file",
	"bank_code",
	"account_number",
];
const app = ref<any>(null);
const fees = ref<Record<string, number | null>>({});
const banks = ref<{ name: string; code: string }[]>([]);
const saving = ref(false);
const uploading = ref(false);
const error = ref("");
const notice = ref("");

const editable = computed(() => ["Draft", "Rejected"].includes(app.value?.verification_status));

function hydrate(data: any) {
	data.availability = (data.availability ?? []).map((r: any) => ({
		...r,
		start_time: hhmm(r.start_time),
		end_time: hhmm(r.end_time),
	}));
	fees.value = Object.fromEntries(
		(data.fees ?? []).map((f: any) => [f.consultation_type, f.fee])
	);
	app.value = data;
}

watch(
	() => [app.value?.phone, app.value?.account_number],
	() => {
		if (!app.value) return;
		const phone = cleanPhone(app.value.phone ?? "");
		const account = digitsOnly(app.value.account_number ?? "", 10);
		if (phone !== (app.value.phone ?? "")) app.value.phone = phone;
		if (account !== (app.value.account_number ?? "")) app.value.account_number = account;
	}
);

const has = (table: string, key: string, value: string) =>
	(app.value[table] ?? []).some((r: any) => r[key] === value);
function toggle(table: string, key: string, value: string) {
	const rows = app.value[table] ?? [];
	app.value[table] = has(table, key, value)
		? rows.filter((r: any) => r[key] !== value)
		: [...rows, { [key]: value }];
}

async function upload(event: Event) {
	const file = (event.target as HTMLInputElement).files?.[0];
	if (!file) return;
	uploading.value = true;
	error.value = "";
	try {
		app.value.licence_file = await uploadPrivate(file);
	} catch (e) {
		error.value = errorText(e);
	} finally {
		uploading.value = false;
	}
}

function payload() {
	const data: Record<string, any> = Object.fromEntries(
		FIELDS.map((f) => [f, app.value[f] === "" ? null : app.value[f]])
	);
	data.species_treated = app.value.species_treated;
	data.specialties = app.value.specialties;
	data.availability = app.value.availability;
	data.fees = Object.entries(fees.value)
		.filter(([, fee]) => fee)
		.map(([consultation_type, fee]) => ({ consultation_type, fee: Number(fee) }));
	return data;
}

async function save() {
	saving.value = true;
	error.value = "";
	notice.value = "";
	try {
		hydrate(await call("sjayp_vet.api.onboarding.save_application", { data: payload() }));
		notice.value = "Saved.";
	} catch (e) {
		error.value = errorText(e);
	} finally {
		saving.value = false;
	}
}

async function submit() {
	await save();
	if (error.value) return;
	try {
		await call("sjayp_vet.api.onboarding.submit_application");
		hydrate(await call("sjayp_vet.api.onboarding.get_application", {}, "GET"));
		notice.value = "Submitted. Our team will review your application and contact you.";
	} catch (e) {
		error.value = errorText(e);
	}
}

onMounted(async () => {
	try {
		const [data] = await Promise.all([
			call("sjayp_vet.api.onboarding.get_application", {}, "GET"),
			loadReference(),
		]);
		hydrate(data);
		banks.value = await call("sjayp_vet.api.onboarding.list_banks", {}, "GET").catch(() => []);
	} catch (e) {
		error.value = errorText(e);
	}
});
</script>

<template>
	<div v-if="app" class="space-y-6">
		<div class="flex flex-wrap items-center gap-3">
			<h1 class="mr-auto text-2xl font-semibold">Your vet application</h1>
			<Badge
				:label="app.verification_status"
				:theme="app.verification_status === 'Approved' ? 'green' : 'orange'"
			/>
		</div>
		<div
			v-if="app.review_notes"
			class="rounded border border-orange-200 bg-orange-50 p-3 text-sm"
		>
			<strong>Reviewer note:</strong> {{ app.review_notes }}
		</div>
		<div
			v-if="app.verification_status === 'Approved'"
			class="rounded border border-brand-200 bg-brand-50 p-3 text-sm"
		>
			You're approved. Open the <a href="/app" class="underline">Vet desk</a>, connect your
			Google Calendar on your profile, then switch on "Accepting bookings".
		</div>
		<p v-else-if="!editable" class="text-sm text-gray-600">
			Your application is under review and can't be changed right now.
		</p>

		<fieldset :disabled="!editable" class="space-y-6">
			<section class="grid gap-4 rounded-lg border bg-white p-4 sm:grid-cols-2">
				<h2 class="font-medium sm:col-span-2">Profile</h2>
				<FormControl
					v-model="app.full_name"
					type="text"
					label="Full name"
					maxlength="80"
				/>
				<FormControl
					v-model="app.phone"
					type="tel"
					label="Phone"
					inputmode="tel"
					maxlength="14"
				/>
				<FormControl
					v-model="app.years_of_experience"
					type="number"
					label="Years in practice"
					min="0"
					max="60"
				/>
				<FormControl
					v-model="app.bio"
					type="textarea"
					label="Short bio for owners"
					maxlength="1000"
					class="sm:col-span-2"
				/>
			</section>

			<section class="grid gap-4 rounded-lg border bg-white p-4 sm:grid-cols-2">
				<h2 class="font-medium sm:col-span-2">Licence</h2>
				<FormControl
					v-model="app.vcn_registration_no"
					type="text"
					label="VCN registration number"
					maxlength="30"
				/>
				<FormControl
					v-model="app.licence_expiry"
					type="date"
					label="Licence expiry date"
				/>
				<label class="text-sm sm:col-span-2">
					<span class="text-gray-600"
						>Licence document (PDF or photo, kept private)</span
					>
					<input
						type="file"
						accept=".pdf,image/*"
						class="mt-1 block text-sm"
						@change="upload"
					/>
					<span v-if="uploading" class="text-gray-500">Uploading…</span>
					<span v-else-if="app.licence_file" class="text-brand-700"
						>✓ Licence uploaded</span
					>
				</label>
			</section>

			<section class="grid gap-4 rounded-lg border bg-white p-4 sm:grid-cols-2">
				<h2 class="font-medium sm:col-span-2">Payouts</h2>
				<FormControl
					v-if="banks.length"
					v-model="app.bank_code"
					type="select"
					label="Bank"
					:options="[
						{ label: 'Choose…', value: '' },
						...banks.map((b) => ({ label: b.name, value: b.code })),
					]"
				/>
				<FormControl
					v-else
					v-model="app.bank_code"
					type="text"
					label="Bank code"
					maxlength="10"
				/>
				<FormControl
					v-model="app.account_number"
					type="text"
					label="Account number (10-digit NUBAN)"
					inputmode="numeric"
					maxlength="10"
				/>
				<p v-if="app.account_name" class="text-sm text-gray-600 sm:col-span-2">
					Verified account name: {{ app.account_name }}
				</p>
			</section>

			<section class="space-y-3 rounded-lg border bg-white p-4">
				<h2 class="font-medium">Animals you treat</h2>
				<div class="flex flex-wrap gap-3">
					<label
						v-for="s in reference?.species ?? []"
						:key="s"
						class="flex items-center gap-1 text-sm"
					>
						<input
							type="checkbox"
							:checked="has('species_treated', 'species', s)"
							@change="toggle('species_treated', 'species', s)"
						/>
						{{ s }}
					</label>
				</div>
				<h2 class="pt-2 font-medium">Special interests</h2>
				<div class="flex flex-wrap gap-3">
					<label
						v-for="s in reference?.specialties ?? []"
						:key="s"
						class="flex items-center gap-1 text-sm"
					>
						<input
							type="checkbox"
							:checked="has('specialties', 'specialty', s)"
							@change="toggle('specialties', 'specialty', s)"
						/>
						{{ s }}
					</label>
				</div>
			</section>

			<section class="space-y-3 rounded-lg border bg-white p-4">
				<h2 class="font-medium">Your fees</h2>
				<p class="text-sm text-gray-600">
					Leave a type empty if you don't offer it. Sjayp Vet keeps 15%.
				</p>
				<div
					v-for="t in reference?.consultation_types ?? []"
					:key="t.name"
					class="grid items-end gap-2 sm:grid-cols-[1fr_12rem]"
				>
					<div class="text-sm">
						<div class="font-medium">{{ t.name }} ({{ t.duration_minutes }} min)</div>
						<div class="text-gray-500">
							Between {{ naira(t.min_fee) }} and {{ naira(t.max_fee) }}
						</div>
					</div>
					<FormControl
						v-model="fees[t.name]"
						type="number"
						placeholder="Fee in naira"
						:min="t.min_fee"
						:max="t.max_fee"
						step="500"
					/>
				</div>
			</section>

			<section class="space-y-3 rounded-lg border bg-white p-4">
				<div class="flex items-center">
					<h2 class="mr-auto font-medium">Weekly availability</h2>
					<button
						type="button"
						class="text-sm underline"
						@click="
							app.availability.push({
								weekday: 'Monday',
								start_time: '09:00',
								end_time: '12:00',
							})
						"
					>
						Add hours
					</button>
				</div>
				<div
					v-for="(row, i) in app.availability"
					:key="i"
					class="grid items-end gap-2 sm:grid-cols-[10rem_8rem_8rem_auto]"
				>
					<FormControl v-model="row.weekday" type="select" :options="WEEKDAYS" />
					<input
						v-model="row.start_time"
						type="time"
						class="rounded border-gray-300 bg-white text-sm"
					/>
					<input
						v-model="row.end_time"
						type="time"
						class="rounded border-gray-300 bg-white text-sm"
					/>
					<button
						type="button"
						class="text-sm text-gray-500 underline"
						@click="app.availability.splice(i, 1)"
					>
						Remove
					</button>
				</div>
			</section>
		</fieldset>

		<ErrorMessage :message="error" />
		<p v-if="notice" class="text-sm text-brand-700">{{ notice }}</p>
		<div v-if="editable" class="flex gap-2">
			<Button :loading="saving" @click="save">Save draft</Button>
			<Button variant="solid" :loading="saving" @click="submit">Submit for review</Button>
		</div>
	</div>
	<ErrorMessage v-else :message="error" />
</template>
