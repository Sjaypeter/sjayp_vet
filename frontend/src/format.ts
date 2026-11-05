export const naira = (amount: number | string | null | undefined) =>
	new Intl.NumberFormat('en-NG', { style: 'currency', currency: 'NGN', maximumFractionDigits: 0 }).format(Number(amount || 0))

export const toDate = (value: string) => new Date(value.replace(' ', 'T'))

export const dateTime = (value?: string | null) =>
	value
		? toDate(value).toLocaleString('en-NG', { weekday: 'short', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })
		: ''

export const clock = (value: string) => toDate(value).toLocaleTimeString('en-NG', { hour: 'numeric', minute: '2-digit' })

export const isoDate = (d: Date) =>
	`${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`

export const hhmm = (value?: string | null) =>
	value ? value.split(':').slice(0, 2).map((part) => part.padStart(2, '0')).join(':') : ''

/** Nigerian phone: 0XXXXXXXXXX (11 digits) or +234XXXXXXXXXX (14 characters). */
export const cleanPhone = (value: string) => {
	const raw = (value ?? '').replace(/[^\d+]/g, '')
	if (raw.startsWith('+')) return `+${raw.slice(1).replace(/\D/g, '')}`.slice(0, 14)
	if (raw.startsWith('234')) return raw.slice(0, 13)
	return raw.replace(/\D/g, '').slice(0, 11)
}

export const digitsOnly = (value: string, max: number) => (value ?? '').replace(/\D/g, '').slice(0, max)

export const WEEKDAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']

export const STATUS_THEME: Record<string, string> = {
	'Pending Payment': 'orange',
	Confirmed: 'blue',
	'In Progress': 'blue',
	'Awaiting Notes': 'blue',
	Completed: 'green',
	Closed: 'gray',
	Cancelled: 'red',
	Expired: 'gray',
	'No-Show Review': 'orange',
	'Owner No-Show': 'red',
	'Vet No-Show': 'red',
}