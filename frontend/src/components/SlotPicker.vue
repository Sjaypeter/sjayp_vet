<script setup lang="ts">
import { ref, watch } from "vue";
import { ErrorMessage } from "frappe-ui";
import { call, errorText } from "../api";
import { clock, isoDate } from "../format";

type Slot = { start: string; end: string };
const props = defineProps<{ vet: string; consultationType: string }>();
const emit = defineEmits<{ select: [slot: Slot] }>();

const date = ref(isoDate(new Date(Date.now() + 86_400_000)));
const minDate = isoDate(new Date());
const slots = ref<Slot[]>([]);
const selected = ref("");
const loading = ref(false);
const error = ref("");

async function load() {
	if (!props.consultationType || !date.value) return;
	loading.value = true;
	error.value = "";
	selected.value = "";
	try {
		slots.value = await call(
			"sjayp_vet.api.vets.get_slots",
			{ vet: props.vet, consultation_type: props.consultationType, date: date.value },
			"GET"
		);
	} catch (e) {
		error.value = errorText(e);
		slots.value = [];
	} finally {
		loading.value = false;
	}
}

watch(() => [props.consultationType, date.value], load, { immediate: true });

function pick(slot: Slot) {
	selected.value = slot.start;
	emit("select", slot);
}
</script>

<template>
	<div class="space-y-3">
		<label class="block text-sm">
			<span class="text-gray-600">Date</span>
			<input
				v-model="date"
				type="date"
				:min="minDate"
				class="mt-1 block rounded border-gray-300 bg-white text-sm"
			/>
		</label>
		<p v-if="loading" class="text-sm text-gray-500">Loading times…</p>
		<p v-else-if="!slots.length && !error" class="text-sm text-gray-500">
			No free times on this day. Try another date.
		</p>
		<div class="flex flex-wrap gap-2">
			<button
				v-for="slot in slots"
				:key="slot.start"
				type="button"
				class="rounded border px-3 py-1.5 text-sm"
				:class="
					selected === slot.start
						? 'border-brand-700 bg-brand-700 text-white'
						: 'border-gray-300 bg-white hover:border-brand-600'
				"
				@click="pick(slot)"
			>
				{{ clock(slot.start) }}
			</button>
		</div>
		<ErrorMessage :message="error" />
	</div>
</template>
