<script setup lang="ts">
import { onMounted, ref } from "vue";
import { call } from "../api";

const props = defineProps<{ vet: string }>();
const data = ref<any>(null);

const stars = (n: number) => "★".repeat(n) + "☆".repeat(5 - n);

onMounted(async () => {
	try {
		data.value = await call("sjayp_vet.api.reviews.vet_reviews", { vet: props.vet }, "GET");
	} catch {
		data.value = null;
	}
});
</script>

<template>
	<section v-if="data" class="space-y-3">
		<h2 class="text-lg font-semibold">Reviews</h2>
		<p v-if="!data.rating_count" class="text-sm text-gray-500">No reviews yet.</p>
		<p v-else class="text-sm">
			<span style="color: #f59e0b">{{ stars(Math.round(data.rating_avg)) }}</span>
			{{ Number(data.rating_avg).toFixed(1) }} from {{ data.rating_count }} review{{
				data.rating_count === 1 ? "" : "s"
			}}
		</p>
		<article
			v-for="(r, i) in data.reviews"
			:key="i"
			class="rounded border bg-white p-3 text-sm"
		>
			<div>
				<span style="color: #f59e0b">{{ stars(r.rating) }}</span>
				<span class="text-gray-500"> · {{ r.author }} · {{ r.date }}</span>
			</div>
			<p v-if="r.comment" class="mt-1 whitespace-pre-line">{{ r.comment }}</p>
		</article>
	</section>
</template>
