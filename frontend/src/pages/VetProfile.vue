<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import { Button, ErrorMessage, FormControl } from "frappe-ui";
import SlotPicker from "../components/SlotPicker.vue";
import VetReviews from "../components/VetReviews.vue";
import { call, errorText } from "../api";
import { dateTime, naira } from "../format";
import { loadReference, reference } from "../reference";
import { session } from "../session";

const props = defineProps<{ name: string }>();
const router = useRouter();

const vet = ref<any>(null);
const pets = ref<any[]>([]);
const error = ref("");
const consultationType = ref("");
const slot = ref<{ start: string; end: string } | null>(null);
const pet = ref("");
const complaint = ref("");
const duration = ref("");
const booking = ref(false);

const offered = computed(() =>
	(vet.value?.fees ?? []).filter((f: any) => f.consultation_type !== "Follow-up")
);
const ctype = computed(() =>
	reference.value?.consultation_types.find((t: any) => t.name === consultationType.value)
);
const fee = computed(
	() => offered.value.find((f: any) => f.consultation_type === consultationType.value)?.fee
);
const eligiblePets = computed(() =>
	pets.value.filter((p) => !vet.value?.species.length || vet.value.species.includes(p.species))
);
const canBook = computed(
	() =>
		slot.value &&
		complaint.value.trim() &&
		(!ctype.value?.requires_pet || pet.value) &&
		!booking.value
);

onMounted(async () => {
	try {
		const [profile] = await Promise.all([
			call("sjayp_vet.api.vets.get_vet", { vet: props.name }, "GET"),
			loadReference(),
		]);
		vet.value = profile;
		consultationType.value = offered.value[0]?.consultation_type ?? "";
		if (session.isPetOwner) pets.value = await call("sjayp_vet.api.pets.list_pets", {}, "GET");
	} catch (e) {
		error.value = errorText(e);
	}
});

async function book() {
	if (!session.isPetOwner) {
		router.push({ name: "login", query: { next: `/vets/${props.name}` } });
		return;
	}
	booking.value = true;
	error.value = "";
	try {
		const hold = await call("sjayp_vet.api.booking.create_hold", {
			vet: props.name,
			consultation_type: consultationType.value,
			scheduled_start: slot.value!.start,
			pet: ctype.value?.requires_pet ? pet.value : undefined,
			chief_complaint: complaint.value,
			symptom_duration: duration.value || undefined,
		});
		const checkout = await call("sjayp_vet.api.payments.init_payment", { consult: hold.name });
		window.location.href = checkout.authorization_url;
	} catch (e) {
		error.value = errorText(e);
		booking.value = false;
	}
}
</script>

<template>
	<ErrorMessage v-if="!vet" :message="error" />
	<div v-if="vet" class="grid gap-6 md:grid-cols-5">
		<section class="space-y-3 md:col-span-2">
			<img
				v-if="vet.photo"
				:src="vet.photo"
				alt=""
				class="h-28 w-28 rounded-full object-cover"
			/>
			<h1 class="text-2xl font-semibold">{{ vet.full_name }}</h1>
			<p class="text-sm text-brand-700">✓ VCN-verified veterinarian</p>
			<p class="text-sm text-gray-600">
				{{
					vet.rating_count
						? `★ ${Number(vet.rating_avg).toFixed(1)} from ${vet.rating_count} reviews`
						: "New on Sjayp Vet"
				}}
			</p>
			<p v-if="vet.bio" class="whitespace-pre-line text-gray-700">{{ vet.bio }}</p>
			<p class="text-sm">
				<span class="text-gray-500">Treats:</span> {{ vet.species.join(", ") }}
			</p>
			<p v-if="vet.specialties.length" class="text-sm">
				<span class="text-gray-500">Special interests:</span>
				{{ vet.specialties.join(", ") }}
			</p>
			<VetReviews :vet="vet.name" class="pt-3" />
		</section>

		<section class="space-y-4 rounded-lg border bg-white p-4 md:col-span-3">
			<h2 class="text-lg font-medium">Book a video consultation</h2>
			<FormControl
				v-model="consultationType"
				type="select"
				label="Consultation"
				:options="offered.map((f: any) => ({ label: `${f.consultation_type} · ${naira(f.fee)}`, value: f.consultation_type }))"
			/>
			<p v-if="ctype" class="text-sm text-gray-500">
				{{ ctype.duration_minutes }} minutes. {{ ctype.description }}
			</p>
			<SlotPicker
				v-if="consultationType"
				:key="consultationType"
				:vet="vet.name"
				:consultation-type="consultationType"
				@select="slot = $event"
			/>

			<template v-if="slot">
				<div v-if="ctype?.requires_pet">
					<FormControl
						v-if="eligiblePets.length"
						v-model="pet"
						type="select"
						label="Which animal?"
						:options="[{ label: 'Choose…', value: '' }, ...eligiblePets.map((p: any) => ({ label: `${p.pet_name} (${p.species})`, value: p.name }))]"
					/>
					<p v-else-if="session.isPetOwner" class="text-sm">
						Add your animal first on
						<router-link to="/pets" class="underline">My pets</router-link>.
					</p>
				</div>
				<FormControl
					v-model="complaint"
					type="textarea"
					label="What's wrong?"
					placeholder="Describe the problem and any changes you've noticed"
					maxlength="1000"
				/>
				<FormControl
					v-model="duration"
					type="text"
					label="How long has this been going on?"
					placeholder="e.g. 3 days"
					maxlength="60"
				/>
				<Button variant="solid" :loading="booking" :disabled="!canBook" @click="book">
					{{
						session.isPetOwner
							? `Hold ${dateTime(slot.start)} and pay ${naira(fee)}`
							: "Log in to book"
					}}
				</Button>
				<p class="text-xs text-gray-500">
					The slot is held for 15 minutes while you pay. Cancel 6+ hours before for a
					full refund.
				</p>
			</template>
			<ErrorMessage :message="error" />
		</section>
	</div>
</template>
