import { describe, expect, it } from 'vitest'
import { buildDemoMathPaperFile } from '@/utils/samplePaperFile'
import { getDemoPaperSvgs } from '@/data/demoPaperSvg'
import { DEFAULT_SUBJECT_PACKS, normalizeStageLabel } from '@/stores/subject'
import {
  DEMO_ANALYSIS,
  DEMO_CHUNKS,
  DEMO_MASTERY_OVERVIEW,
  DEMO_PREREQ_GRAPHS,
  DEMO_QUESTIONS,
  DEMO_REVIEWS,
  DEMO_TASKS,
  DEMO_VARIANTS
} from '@/data/demoData'

describe('demoData referential integrity', () => {
  it('ensures every cited chunkCode across analyses and reviews exists in DEMO_CHUNKS', () => {
    for (const bundle of Object.values(DEMO_ANALYSIS)) {
      for (const qa of bundle.questionAnalyses) {
        for (const claim of qa.claims) {
          expect(claim.chunkCodes.length).toBeGreaterThan(0)
          for (const code of claim.chunkCodes) {
            expect(DEMO_CHUNKS[code], `Missing chunk ${code}`).toBeDefined()
          }
        }
      }
    }
    for (const review of DEMO_REVIEWS) {
      for (const code of review.citations) {
        expect(DEMO_CHUNKS[code], `Missing review chunk ${code}`).toBeDefined()
      }
    }
  })

  it('ensures every variant question links to a valid question in the same task', () => {
    for (const [taskIdStr, variants] of Object.entries(DEMO_VARIANTS)) {
      const qs = DEMO_QUESTIONS[Number(taskIdStr)] || []
      const qIds = new Set(qs.map((q) => q.id))
      for (const v of variants) {
        expect(qIds.has(v.questionId)).toBe(true)
      }
    }
  })

  it('ensures all prerequisite graphs are acyclic DAGs with mastery in [0, 1]', () => {
    for (const [kpCode, graph] of Object.entries(DEMO_PREREQ_GRAPHS)) {
      expect(graph.targetCode).toBe(kpCode)
      const adj = new Map<string, string[]>()
      for (const node of graph.nodes) {
        expect(node.mastery).toBeGreaterThanOrEqual(0)
        expect(node.mastery).toBeLessThanOrEqual(1)
        adj.set(node.code, [])
      }
      for (const edge of graph.edges) {
        expect(adj.has(edge.from)).toBe(true)
        expect(adj.has(edge.to)).toBe(true)
        adj.get(edge.from)!.push(edge.to)
      }
      const indeg = new Map<string, number>(graph.nodes.map((n) => [n.code, 0]))
      for (const edge of graph.edges) {
        indeg.set(edge.to, (indeg.get(edge.to) || 0) + 1)
      }
      const queue = Array.from(indeg.entries())
        .filter(([, d]) => d === 0)
        .map(([k]) => k)
      let visited = 0
      while (queue.length) {
        const cur = queue.shift()!
        visited += 1
        for (const nxt of adj.get(cur) || []) {
          const nd = (indeg.get(nxt) || 1) - 1
          indeg.set(nxt, nd)
          if (nd === 0) queue.push(nxt)
        }
      }
      expect(visited).toBe(graph.nodes.length)
    }
  })

  it('ensures task counts and mastery overview values stay within valid mathematical ranges', () => {
    expect(DEMO_TASKS.length).toBeGreaterThan(0)
    expect(DEMO_MASTERY_OVERVIEW.overallMastery).toBeGreaterThanOrEqual(0)
    expect(DEMO_MASTERY_OVERVIEW.overallMastery).toBeLessThanOrEqual(1)
    for (const qList of Object.values(DEMO_QUESTIONS)) {
      for (const q of qList) {
        if (q.score != null) {
          expect(q.score).toBeGreaterThanOrEqual(0)
          expect(q.score).toBeLessThanOrEqual(q.fullScore)
        }
      }
    }
  })

  it('generates valid PNG demo paper files across multiple subjects', async () => {
    for (const sub of ['math_high', 'physics_high', 'cs_408']) {
      const file = await buildDemoMathPaperFile(sub)
      expect(file.type).toBe('image/png')
      expect(file.name.endsWith('.png')).toBe(true)
      const buf = new Uint8Array(await file.arrayBuffer())
      expect(buf.length).toBeGreaterThan(20)
      expect(Array.from(buf.slice(0, 4))).toEqual([0x89, 0x50, 0x4e, 0x47])
    }
  })

  it('registers multi-stage multi-subject packs and demo tasks across math, physics, and cs_408', () => {
    const stages = new Set(DEFAULT_SUBJECT_PACKS.map((p) => p.stage))
    expect(stages.has('初中')).toBe(true)
    expect(stages.has('高中')).toBe(true)
    expect(stages.has('大学 / 考研')).toBe(true)
    expect(DEFAULT_SUBJECT_PACKS.length).toBeGreaterThanOrEqual(7)

    const subjects = new Set(DEMO_TASKS.map((t) => t.subject))
    expect(subjects.has('math_high')).toBe(true)
    expect(subjects.has('physics_high')).toBe(true)
    expect(subjects.has('cs_408')).toBe(true)

    const csSvg = decodeURIComponent(getDemoPaperSvgs('cs_408').processed)
    expect(csSvg).toContain('408')
    expect(csSvg).not.toContain('高三数学')
    const phySvg = decodeURIComponent(getDemoPaperSvgs('physics_high').processed)
    expect(phySvg).toContain('物理')
    expect(phySvg).not.toContain('高三数学')
  })

  it('aligns 34 subject packs (11 university) and stage normalization for HomeView tabs', () => {
    expect(DEFAULT_SUBJECT_PACKS).toHaveLength(34)
    const uniPacks = DEFAULT_SUBJECT_PACKS.filter((p) => p.stage === '大学 / 考研')
    expect(uniPacks).toHaveLength(11)
    const uniCodes = new Set(uniPacks.map((p) => p.code))
    for (const code of ['database_systems', 'discrete_math', 'probability_stats', 'software_engineering']) {
      expect(uniCodes.has(code)).toBe(true)
    }
    expect(normalizeStageLabel('university')).toBe('大学 / 考研')
    expect(normalizeStageLabel('大学 / 考研')).toBe('大学 / 考研')
    expect(normalizeStageLabel('high')).toBe('高中')
    expect(normalizeStageLabel('高中')).toBe('高中')
    expect(normalizeStageLabel('middle')).toBe('初中')
    expect(normalizeStageLabel('初中')).toBe('初中')
    expect(normalizeStageLabel('primary')).toBe('小学')
    expect(normalizeStageLabel('小学')).toBe('小学')
  })
})
