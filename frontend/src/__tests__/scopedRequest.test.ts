import { describe, expect, it, vi } from 'vitest'
import { createScopedRequest } from '@/utils/scopedRequest'

function deferred() {
  let resolve!: () => void
  const promise = new Promise<void>((done) => { resolve = done })
  return { promise, resolve }
}

describe('scoped async views', () => {
  it('deduplicates concurrent requests for the same subject', async () => {
    const request = createScopedRequest(() => 'math')
    const wait = deferred()
    const load = vi.fn(async () => wait.promise)
    const first = request.run(load)
    expect(request.run(load)).toBe(first)
    await Promise.resolve()
    expect(load).toHaveBeenCalledTimes(1)
    wait.resolve()
    await first
  })

  it('starts the new subject immediately and rejects an older response arriving last', async () => {
    let subject = 'math'
    let displayed = ''
    const request = createScopedRequest(() => subject)
    const old = deferred()
    const latest = deferred()
    const load = async (scope: string, current: () => boolean) => {
      await (scope === 'math' ? old.promise : latest.promise)
      if (current()) displayed = scope
    }
    const first = request.run(load)
    await Promise.resolve()
    subject = 'physics'
    const second = request.run(load)
    await Promise.resolve()
    latest.resolve()
    await second
    expect(displayed).toBe('physics')
    old.resolve()
    await first
    expect(displayed).toBe('physics')
  })

  it('invalidates old ownership even after switching away and back to the same subject', async () => {
    let subject = 'math'
    let oldCurrent!: () => boolean
    const old = deferred()
    const request = createScopedRequest(() => subject)
    const first = request.run(async (_scope, current) => { oldCurrent = current; await old.promise })
    await Promise.resolve()
    subject = 'physics'
    await request.run(async () => {})
    subject = 'math'
    await request.run(async () => {})
    expect(oldCurrent()).toBe(false)
    old.resolve()
    await first
  })

  it('prevents a response from writing after component disposal', async () => {
    const request = createScopedRequest(() => 'math')
    let current!: () => boolean
    const wait = deferred()
    const running = request.run(async (_scope, owns) => { current = owns; await wait.promise })
    await Promise.resolve()
    request.invalidate()
    expect(current()).toBe(false)
    wait.resolve()
    await running
  })
})
