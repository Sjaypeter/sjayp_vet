import { ref } from 'vue'
import { call } from './api'

export const reference = ref<any>(null)
let pending: Promise<any> | null = null

export function loadReference() {
	pending ??= call('sjayp_vet.api.vets.reference_data', {}, 'GET').then((data) => (reference.value = data))
	return pending
}