<script setup lang="ts">
import { onMounted, ref } from "vue";
import { Badge, Button, ErrorMessage } from "frappe-ui";
import ChatPanel from "../components/ChatPanel.vue";
import ReviewForm from "../components/ReviewForm.vue";
import SlotPicker from "../components/SlotPicker.vue";
import { call, downloadUrl, errorText } from "../api";
import { dateTime, naira, STATUS_THEME } from "../format";

const CHAT_STATUSES = ["Confirmed", "In Progress", "Awaiting Notes", "Completed", "Closed"];
const FINISHED = ["Completed", "Closed"];

const consults = ref<any[]>([]);
const documents = ref<Record<string, any>>({});
const rescheduling = ref("");
const chatting = ref("");
const reviewing = ref("");
const busy = ref("");
const error = ref("");

async function load() {
	consults.value = await call("sjayp_vet.api.booking.my_consults", {}, "GET");
}

async function act(name: string, action: () => Promise<unknown>) {
	busy.value = name;
	error.value = "";
	try {
		await action();
		await load();
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = "";
	}
}

const pay = (c: any) =>
	act(c.name, async () => {
		const checkout = await call("sjayp_vet.api.payments.init_payment", { consult: c.name });
		window.location.href = checkout.authorization_url;
	});

const join = (c: any) =>
	act(c.name, async () => {
		const res = await call("sjayp_vet.api.consult.join", { consult: c.name });
		window.location.href = res.meet_url;
	});

function cancel(c: any) {
	const note =
		c.status === "Confirmed"
			? "Cancelling 6 or more hours before the start is refunded in full. Later cancellations are not refunded."
			: "This releases the slot.";
	if (!window.confirm(`Cancel this consultation? ${note}`)) return;
	act(c.name, () => call("sjayp_vet.api.booking.cancel", { consult: c.name }));
}

const reschedule = (c: any, slot: { start: string }) =>
	act(c.name, async () => {
		await call("sjayp_vet.api.booking.reschedule", {
			consult: c.name,
			scheduled_start: slot.start,
		});
		rescheduling.value = "";
	});

async function showDocuments(c: any) {
	try {
		documents.value[c.name] = await call(
			"sjayp_vet.api.documents.consult_documents",
			{ consult: c.name },
			"GET"
		);
	} catch (e) {
		error.value = errorText(e);
	}
}

function toggle(panel: typeof chatting, name: string) {
	panel.value = panel.value === name ? "" : name;
}

function reviewed(c: any) {
	c.reviewed = true;
	reviewing.value = "";
}

onMounted(() => load().catch((e) => (error.value = errorText(e))));
</script>

<template>
	<div class="space-y-4">
		<h1 class="text-2xl font-semibold">My consults</h1>
		<ErrorMessage :message="error" />
		<p v-if="!consults.length" class="text-gray-500">
			No consultations yet. <router-link to="/" class="underline">Find a vet</router-link>.
		</p>
		<article
			v-for="c in consults"
			:key="c.name"
			class="space-y-3 rounded-lg border bg-white p-4"
		>
			<div class="flex flex-wrap items-center gap-3">
				<div class="mr-auto">
					<div class="font-medium">{{ c.consultation_type }} with {{ c.vet_name }}</div>
					<div class="text-sm text-gray-600">
						{{ dateTime(c.scheduled_start)
						}}<span v-if="c.pet_name"> · {{ c.pet_name }}</span> · {{ naira(c.fee) }}
					</div>
				</div>
				<Badge :label="c.status" :theme="STATUS_THEME[c.status] ?? 'gray'" />
				<Badge
					v-if="c.refund_status && c.refund_status !== 'Not Applicable'"
					:label="`Refund: ${c.refund_status}`"
					theme="orange"
				/>
			</div>

			<p v-if="c.status === 'No-Show Review'" class="text-sm text-gray-600">
				The call didn't start, so we're checking the call records. We'll email you the
				outcome.
			</p>

			<div class="flex flex-wrap gap-2">
				<Button
					v-if="c.status === 'Pending Payment'"
					variant="solid"
					:loading="busy === c.name"
					@click="pay(c)"
					>Pay now</Button
				>
				<Button
					v-if="['Confirmed', 'In Progress'].includes(c.status)"
					variant="solid"
					:loading="busy === c.name"
					@click="join(c)"
				>
					Join video call
				</Button>
				<Button v-if="CHAT_STATUSES.includes(c.status)" @click="toggle(chatting, c.name)">
					Messages<span
						v-if="c.unread"
						class="ml-1 rounded-full bg-red-600 px-1.5 text-xs text-white"
						>{{ c.unread }}</span
					>
				</Button>
				<Button v-if="c.status === 'Confirmed'" @click="toggle(rescheduling, c.name)"
					>Reschedule</Button
				>
				<Button
					v-if="['Pending Payment', 'Confirmed'].includes(c.status)"
					variant="ghost"
					@click="cancel(c)"
					>Cancel</Button
				>
				<Button v-if="FINISHED.includes(c.status)" @click="showDocuments(c)"
					>Summary and documents</Button
				>
				<Button
					v-if="FINISHED.includes(c.status) && !c.reviewed"
					@click="toggle(reviewing, c.name)"
					>Rate this consult</Button
				>
			</div>

			<ChatPanel v-if="chatting === c.name" :consult="c.name" @read="c.unread = 0" />

			<ReviewForm
				v-if="reviewing === c.name"
				:consult="c.name"
				:vet-name="c.vet_name"
				@done="reviewed(c)"
			/>

			<div v-if="rescheduling === c.name" class="rounded border border-dashed p-3">
				<SlotPicker
					:vet="c.vet"
					:consultation-type="c.consultation_type"
					@select="reschedule(c, $event)"
				/>
			</div>

			<div v-if="documents[c.name]" class="space-y-2 rounded bg-gray-50 p-3 text-sm">
				<p v-if="documents[c.name].outcome">
					<strong>Outcome:</strong> {{ documents[c.name].outcome }}
				</p>
				<p v-if="documents[c.name].summary" class="whitespace-pre-line">
					{{ documents[c.name].summary }}
				</p>
				<div class="flex flex-wrap gap-3">
					<a
						v-for="rx in documents[c.name].prescriptions"
						:key="rx.name"
						:href="downloadUrl('Vet Prescription', rx.name)"
						class="underline"
					>
						Prescription {{ rx.name }} (PDF)
					</a>
					<a
						v-for="ref in documents[c.name].referrals"
						:key="ref.name"
						:href="downloadUrl('Referral', ref.name)"
						class="underline"
					>
						Referral {{ ref.name }} (PDF)
					</a>
				</div>
			</div>
		</article>
	</div>
</template>
