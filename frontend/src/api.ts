import { session } from './session'

export class ApiError extends Error {}

function errorMessage(body: any, status: number): string {
	let text = ''
	try {
		const raw = body?._server_messages
		const list = typeof raw === 'string' ? JSON.parse(raw) : raw ?? []
		text = list
			.map((m: any) => (typeof m === 'string' ? JSON.parse(m).message : m?.message))
			.filter(Boolean)
			.join(' ')
	} catch {
		text = ''
	}
	if (!text && Array.isArray(body?.errors)) text = body.errors.map((e: any) => e?.message).filter(Boolean).join(' ')
	if (!text && typeof body?.message === 'string') text = body.message
	if (!text && typeof body?.exception === 'string') text = body.exception.replace(/^[\w.]+:\s*/, '')
	if (text) return text.replace(/<[^>]*>/g, '')
	if (status === 403) return 'You are not allowed to do that. Try logging in again.'
	if (status === 429) return 'Too many attempts. Please wait a little and try again.'
	if (status >= 500) return 'The server hit an error. Please try again in a moment.'
	return 'Something went wrong. Please try again.'
}

async function readBody(res: Response) {
	const text = await res.text()
	try {
		return JSON.parse(text)
	} catch {
		return { raw: text }
	}
}

export async function call<T = any>(
	method: string,
	params: Record<string, any> = {},
	httpMethod: 'GET' | 'POST' = 'POST',
): Promise<T> {
	let url = `/api/method/${method}`
	const headers: Record<string, string> = { Accept: 'application/json', 'X-Frappe-CSRF-Token': session.csrfToken }
	const init: RequestInit = { method: httpMethod, headers, credentials: 'same-origin' }
	if (httpMethod === 'GET') {
		const query = new URLSearchParams()
		for (const [key, value] of Object.entries(params)) {
			if (value !== undefined && value !== null) query.set(key, typeof value === 'object' ? JSON.stringify(value) : String(value))
		}
		url += `?${query}`
	} else {
		headers['Content-Type'] = 'application/json'
		init.body = JSON.stringify(params)
	}
	const res = await fetch(url, init)
	const body = await readBody(res)
	if (!res.ok) {
		console.error(`[api] ${method} failed (${res.status})`, body)
		throw new ApiError(errorMessage(body, res.status))
	}
	return body.message as T
}

export async function uploadPrivate(file: File): Promise<string> {
	const form = new FormData()
	form.append('file', file, file.name)
	form.append('is_private', '1')
	const res = await fetch('/api/method/upload_file', {
		method: 'POST',
		body: form,
		credentials: 'same-origin',
		headers: { 'X-Frappe-CSRF-Token': session.csrfToken },
	})
	const body = await readBody(res)
	if (!res.ok) {
		console.error(`[api] upload_file failed (${res.status})`, body)
		throw new ApiError(errorMessage(body, res.status))
	}
	return body.message.file_url
}

export const downloadUrl = (doctype: string, name: string) =>
	`/api/method/sjayp_vet.api.documents.download?${new URLSearchParams({ doctype, name })}`

export const errorText = (e: unknown) => (e instanceof Error ? e.message : String(e))