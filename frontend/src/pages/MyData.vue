<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { Button, ErrorMessage } from "frappe-ui";
import { call, errorText } from "../api";

const busy = ref("");
const error = ref("");
const deletion = ref<any>(null);

const STATUS_TEXT: Record<string, string> = {
	"Pending Verification": "We emailed you a link. Click it to confirm the request.",
	"Pending Approval": "Confirmed. We'll process it within 30 days and email you when it's done.",
	"On Hold": "Your request is on hold. We'll contact you by email.",
	Deleted: "Your personal details have been removed.",
};
const statusText = computed(() => STATUS_TEXT[deletion.value?.status] ?? "");

async function download() {
	busy.value = "export";
	error.value = "";
	try {
		const data = await call("sjayp_vet.api.privacy.export_my_data", {});
		const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
		const url = URL.createObjectURL(blob);
		const link = document.createElement("a");
		link.href = url;
		link.download = `sjayp-vet-my-data-${new Date().toISOString().slice(0, 10)}.json`;
		link.click();
		URL.revokeObjectURL(url);
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = "";
	}
}

async function requestDeletion() {
	const ok = window.confirm(
		"Ask us to delete your account? Your name, phone number and address will be removed. " +
			"Consultation records are kept because vets must keep clinical records."
	);
	if (!ok) return;
	busy.value = "delete";
	error.value = "";
	try {
		deletion.value = await call("sjayp_vet.api.privacy.request_deletion", {});
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = "";
	}
}

onMounted(async () => {
	try {
		deletion.value = await call("sjayp_vet.api.privacy.deletion_status", {}, "GET");
	} catch {
		deletion.value = null;
	}
});
</script>

<template>
	<div class="max-w-2xl space-y-6">
		<h1 class="text-2xl font-semibold">My data</h1>
		<p class="text-sm text-gray-600">
			Read how we use your data in our
			<a href="/privacy" class="underline">privacy notice</a> and
			<a href="/terms" class="underline">terms</a>.
		</p>

		<section class="space-y-2 rounded-lg border bg-white p-4">
			<h2 class="font-medium">Download your data</h2>
			<p class="text-sm text-gray-600">
				A file with your account, pets, consultations, visit summaries, prescriptions,
				referrals, messages, reviews and payments.
			</p>
			<Button :loading="busy === 'export'" @click="download">Download (JSON)</Button>
		</section>

		<section class="space-y-2 rounded-lg border bg-white p-4">
			<h2 class="font-medium">Delete your account</h2>
			<p class="text-sm text-gray-600">
				We remove your name, phone number and address and close your account. Consultation
				and prescription records are kept, without your details, because vets are required
				to keep clinical records.
			</p>
			<p v-if="deletion?.status" class="text-sm font-medium">
				{{ deletion.status }}: {{ statusText }}
			</p>
			<Button
				v-if="!deletion?.status || deletion.status === 'Deleted'"
				variant="subtle"
				theme="red"
				:loading="busy === 'delete'"
				@click="requestDeletion"
			>
				Request deletion
			</Button>
		</section>
		<ErrorMessage :message="error" />
	</div>
</template>
