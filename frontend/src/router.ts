import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { session } from './session'

const routes: RouteRecordRaw[] = [
	{ path: '/', name: 'vets', component: () => import('./pages/FindVets.vue') },
	{ path: '/vets/:name', name: 'vet', component: () => import('./pages/VetProfile.vue'), props: true },
	{ path: '/login', name: 'login', component: () => import('./pages/Login.vue') },
	{ path: '/signup', name: 'signup', component: () => import('./pages/Signup.vue') },
	{ path: '/pets', name: 'pets', component: () => import('./pages/Pets.vue'), meta: { owner: true } },
	{ path: '/consults', name: 'consults', component: () => import('./pages/Consults.vue'), meta: { owner: true } },
	{ path: '/payment', name: 'payment', component: () => import('./pages/Payment.vue'), meta: { owner: true } },
	{ path: '/my-data', name: 'my-data', component: () => import('./pages/MyData.vue'), meta: { owner: true } },
	{ path: '/become-a-vet', name: 'become-a-vet', component: () => import('./pages/VetSignup.vue') },
	{
		path: '/application',
		name: 'application',
		component: () => import('./pages/VetApplication.vue'),
		meta: { applicant: true },
	},
	{ path: '/:pathMatch(.*)*', redirect: '/' },
]

const router = createRouter({ history: createWebHistory('/vet'), routes })

router.beforeEach((to) => {
	const blocked =
		(to.meta.owner && !session.isPetOwner) || (to.meta.applicant && !(session.isVetApplicant || session.isVet))
	if (blocked) return session.loggedIn ? { name: 'vets' } : { name: 'login', query: { next: to.fullPath } }
})

export default router