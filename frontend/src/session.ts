import { reactive } from 'vue'

export const session = reactive({
	user: 'Guest',
	fullName: '',
	csrfToken: '',
	loggedIn: false,
	isPetOwner: false,
	isVetApplicant: false,
	isVet: false,
})

export async function loadSession() {
	const res = await fetch('/api/method/sjayp_vet.api.portal.boot', {
		credentials: 'same-origin',
		headers: { Accept: 'application/json' },
	})
	const data = (await res.json()).message ?? {}
	Object.assign(session, {
		user: data.user ?? 'Guest',
		fullName: data.full_name ?? '',
		csrfToken: data.csrf_token ?? '',
		loggedIn: Boolean(data.user) && data.user !== 'Guest',
		isPetOwner: Boolean(data.is_pet_owner),
		isVetApplicant: Boolean(data.is_vet_applicant),
		isVet: Boolean(data.is_vet),
	})
}