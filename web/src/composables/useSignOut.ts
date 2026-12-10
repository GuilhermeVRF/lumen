import { useRouter } from 'vue-router'

import { useLogout } from '@/api/auth'

/** End the session and go to the login page, even if the API call fails. */
export function useSignOut() {
  const router = useRouter()
  const logout = useLogout()

  function signOut(): void {
    logout.mutate(undefined, {
      onSettled: () => router.replace({ name: 'login' }),
    })
  }

  return { signOut, isSigningOut: logout.isPending }
}
