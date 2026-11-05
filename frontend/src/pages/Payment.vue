<script setup lang="ts">
import { onMounted, ref } from "vue";
import { useRoute } from "vue-router";
import { ErrorMessage } from "frappe-ui";
import { call, errorText } from "../api";
import { dateTime } from "../format";

const route = useRoute();
const paymentRef = String(route.query.reference ?? "");
const result = ref<any>(null);
const error = ref("");
let attempts = 0;

async function check() {
	try {
		result.value = await call("sjayp_vet.api.payments.payment_status", {
			reference: paymentRef,
		});
		if (result.value.payment_status === "Initialized" && ++attempts < 10)
			setTimeout(check, 3000);
	} catch (e) {
		error.value = errorText(e);
	}
}

onMounted(() => (paymentRef ? check() : (error.value = "Missing payment reference.")));
</script>

<template>
	<div class="mx-auto max-w-lg space-y-4 rounded-lg border bg-white p-6">
		<ErrorMessage :message="error" />
		<template v-if="result">
			<template v-if="result.payment_status === 'Success'">
				<h1 class="text-xl font-semibold text-brand-700">You're booked</h1>
				<p>Your consultation is on {{ dateTime(result.consult.scheduled_start) }}.</p>
				<p class="text-sm text-gray-600">
					The vet's Google Calendar invite with the video link is on its way to your
					email. You can also join from My consults 10 minutes before the start.
				</p>
			</template>
			<template v-else-if="result.payment_status === 'Orphaned'">
				<h1 class="text-xl font-semibold">That slot was taken</h1>
				<p>
					Your payment arrived after the hold expired and someone else booked the time.
					We're refunding you in full.
				</p>
			</template>
			<template v-else-if="result.payment_status === 'Failed'">
				<h1 class="text-xl font-semibold text-red-700">
					We couldn't confirm this payment
				</h1>
				<p>Please contact support with reference {{ paymentRef }}.</p>
			</template>
			<template v-else>
				<h1 class="text-xl font-semibold">Waiting for Paystack…</h1>
				<p class="text-sm text-gray-600">
					This usually takes a few seconds. You can also check My consults shortly.
				</p>
			</template>
		</template>
		<router-link to="/consults" class="inline-block text-sm underline"
			>Go to My consults</router-link
		>
	</div>
</template>
