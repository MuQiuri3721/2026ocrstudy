/** Deduplicate the current scope while preventing an older scope from writing back. */
export function createScopedRequest(getScope: () => string) {
  let version = 0
  let active: { scope: string; version: number; promise: Promise<void> } | null = null

  function run(work: (scope: string, isCurrent: () => boolean) => Promise<void>): Promise<void> {
    const scope = getScope()
    if (active?.scope === scope) return active.promise
    const owner = ++version
    const isCurrent = () => owner === version && scope === getScope()
    const promise = Promise.resolve().then(() => {
      if (isCurrent()) return work(scope, isCurrent)
    }).finally(() => {
      if (active?.version === owner) active = null
    })
    active = { scope, version: owner, promise }
    return promise
  }

  function invalidate() {
    version += 1
    active = null
  }

  return { run, invalidate }
}
