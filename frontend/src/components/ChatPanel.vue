<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref } from "vue";
import { Button, ErrorMessage } from "frappe-ui";
import { call, errorText, uploadPrivate } from "../api";
import { dateTime } from "../format";

const MAX_FILE_MB = 10;
const props = defineProps<{ consult: string }>();
const emit = defineEmits<{ read: [] }>();

const messages = ref<any[]>([]);
const role = ref("Owner");
const open = ref(false);
const closesAt = ref<string | null>(null);
const body = ref("");
const file = ref<File | null>(null);
const fileInput = ref<HTMLInputElement | null>(null);
const sending = ref(false);
const error = ref("");
const list = ref<HTMLElement | null>(null);
let timer: number | undefined;

async function load() {
	try {
		const res = await call("sjayp_vet.api.chat.messages", { consult: props.consult });
		const grew = res.messages.length !== messages.value.length;
		messages.value = res.messages;
		role.value = res.role;
		open.value = res.open;
		closesAt.value = res.closes_at;
		emit("read");
		if (grew) {
			await nextTick();
			list.value?.scrollTo({ top: list.value.scrollHeight });
		}
	} catch (e) {
		error.value = errorText(e);
	}
}

function pickFile(event: Event) {
	const picked = (event.target as HTMLInputElement).files?.[0] ?? null;
	if (picked && picked.size > MAX_FILE_MB * 1024 * 1024) {
		error.value = `Files can be up to ${MAX_FILE_MB} MB.`;
		return;
	}
	error.value = "";
	file.value = picked;
}

async function send() {
	if (!body.value.trim() && !file.value) return;
	sending.value = true;
	error.value = "";
	try {
		const attachment = file.value ? await uploadPrivate(file.value) : undefined;
		await call("sjayp_vet.api.chat.send", {
			consult: props.consult,
			body: body.value,
			attachment,
		});
		body.value = "";
		file.value = null;
		if (fileInput.value) fileInput.value.value = "";
		await load();
	} catch (e) {
		error.value = errorText(e);
	} finally {
		sending.value = false;
	}
}

onMounted(() => {
	load();
	timer = window.setInterval(() => {
		if (!document.hidden) load();
	}, 8000);
});
onBeforeUnmount(() => window.clearInterval(timer));
</script>

<template>
	<div class="space-y-3">
		<div ref="list" class="max-h-80 space-y-2 overflow-y-auto rounded border bg-gray-50 p-3">
			<p v-if="!messages.length" class="text-sm text-gray-500">
				No messages yet. Share anything the vet should know.
			</p>
			<div
				v-for="m in messages"
				:key="m.name"
				class="flex"
				:class="m.sender_role === role ? 'justify-end' : 'justify-start'"
			>
				<div
					class="max-w-[80%] rounded-lg px-3 py-2 text-sm"
					:class="m.sender_role === role ? 'bg-brand-700 text-white' : 'border bg-white'"
				>
					<div class="mb-0.5 text-xs opacity-70">
						{{ m.sender_role === role ? "You" : m.sender_role }} ·
						{{ dateTime(m.creation) }}
					</div>
					<div class="whitespace-pre-wrap">{{ m.body }}</div>
					<a
						v-if="m.attachment"
						:href="m.attachment"
						target="_blank"
						rel="noopener"
						class="mt-1 block underline"
						>Open attachment</a
					>
				</div>
			</div>
		</div>

		<template v-if="open">
			<textarea
				v-model="body"
				rows="3"
				maxlength="2000"
				placeholder="Write a message"
				class="w-full rounded border-gray-300 bg-white text-sm"
			/>
			<div class="flex flex-wrap items-center gap-3">
				<input
					ref="fileInput"
					type="file"
					accept="image/*,.pdf"
					class="text-sm"
					@change="pickFile"
				/>
				<span class="text-xs text-gray-500">{{ body.length }}/2000</span>
				<Button
					variant="solid"
					class="ml-auto"
					:loading="sending"
					:disabled="!body.trim() && !file"
					@click="send"
					>Send</Button
				>
			</div>
			<p v-if="closesAt" class="text-xs text-gray-500">
				Messaging stays open until {{ dateTime(closesAt) }}.
			</p>
		</template>
		<p v-else class="text-sm text-gray-500">
			Messaging is closed for this consultation. Book a follow-up to talk to the vet again.
		</p>
		<ErrorMessage :message="error" />
	</div>
</template>
