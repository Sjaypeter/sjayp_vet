<script setup lang="ts">
import { ref } from "vue";
import { Button, ErrorMessage } from "frappe-ui";
import { call, errorText } from "../api";

const MAX_COMMENT = 1000;
const props = defineProps<{ consult: string; vetName?: string }>();
const emit = defineEmits<{ done: [] }>();

const rating = ref(0);
const hover = ref(0);
const comment = ref("");
const saving = ref(false);
const error = ref("");

async function submit() {
	if (!rating.value) return;
	saving.value = true;
	error.value = "";
	try {
		await call("sjayp_vet.api.reviews.submit", {
			consult: props.consult,
			rating: rating.value,
			comment: comment.value,
		});
		emit("done");
	} catch (e) {
		error.value = errorText(e);
	} finally {
		saving.value = false;
	}
}
</script>

<template>
	<div class="space-y-3 rounded border border-dashed p-3">
		<p class="text-sm font-medium">
			How was your consultation<span v-if="vetName"> with {{ vetName }}</span
			>?
		</p>
		<div class="flex gap-1" role="radiogroup" aria-label="Rating">
			<button
				v-for="n in 5"
				:key="n"
				type="button"
				role="radio"
				class="text-3xl leading-none"
				:style="{ color: n <= (hover || rating) ? '#f59e0b' : '#d1d5db' }"
				:aria-checked="rating === n"
				:aria-label="`${n} star${n > 1 ? 's' : ''}`"
				@mouseenter="hover = n"
				@mouseleave="hover = 0"
				@click="rating = n"
			>
				★
			</button>
		</div>
		<textarea
			v-model="comment"
			rows="3"
			:maxlength="MAX_COMMENT"
			placeholder="Anything other pet owners should know? (optional)"
			class="w-full rounded border-gray-300 bg-white text-sm"
		/>
		<div class="flex items-center gap-3">
			<span class="text-xs text-gray-500">{{ comment.length }}/{{ MAX_COMMENT }}</span>
			<Button
				variant="solid"
				class="ml-auto"
				:disabled="!rating"
				:loading="saving"
				@click="submit"
				>Submit rating</Button
			>
		</div>
		<ErrorMessage :message="error" />
	</div>
</template>
