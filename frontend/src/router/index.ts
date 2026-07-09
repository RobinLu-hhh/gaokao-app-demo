import { createRouter, createWebHashHistory, type RouteRecordRaw } from 'vue-router'

const routes: RouteRecordRaw[] = [
  { path: '/', name: 'login', component: () => import('@/views/LoginView.vue') },
  { path: '/home', name: 'splash', component: () => import('@/views/SplashView.vue') },
  { path: '/step/1', name: 'step1', component: () => import('@/views/Step1Province.vue'), meta: { step: 1 } },
  { path: '/step/2', name: 'step2', component: () => import('@/views/Step2Score.vue'), meta: { step: 2 } },
  { path: '/step/3', name: 'step3', component: () => import('@/views/Step3Subjects.vue'), meta: { step: 3 } },
  { path: '/step/4', name: 'step4', component: () => import('@/views/Step4School.vue'), meta: { step: 4 } },
  { path: '/step/5', name: 'step5', component: () => import('@/views/Step5Region.vue'), meta: { step: 5 } },
  { path: '/step/6', name: 'step6', component: () => import('@/views/Step6Major.vue'), meta: { step: 6 } },
  { path: '/step/7', name: 'step7', component: () => import('@/views/Step7Weights.vue'), meta: { step: 7 } },
  { path: '/confirm', name: 'confirm', component: () => import('@/views/ConfirmView.vue') },
  { path: '/results', name: 'results', component: () => import('@/views/ResultsView.vue') },
  { path: '/:pathMatch(.*)*', redirect: '/' },
]

export const router = createRouter({
  history: createWebHashHistory(),
  routes,
  scrollBehavior() {
    return { top: 0 }
  },
})
