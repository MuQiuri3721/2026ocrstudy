import { describe, expect, it } from 'vitest'
import {
  buildDemoAdaptiveQuiz,
  buildDemoLearnerProfile,
  buildDemoObsidianGraph,
  buildDemoObsidianPreview,
  buildZipBlob,
  extractObsidianUserNotes
} from '@/utils/obsidianVault'

describe('Wave 6 learner profile & Obsidian double-link vault', () => {
  it('computes 5 cognitive dimensions, archetype, structured insight, cross-subject matrix, and 7-day plan', () => {
    const profile = buildDemoLearnerProfile('math_high')
    expect(profile.dimensions).toHaveLength(5)
    for (const d of profile.dimensions) {
      expect(d.score).toBeGreaterThanOrEqual(25)
      expect(d.score).toBeLessThanOrEqual(100)
      expect(d.basis.length).toBeGreaterThan(4)
    }
    expect(profile.archetype.title.length).toBeGreaterThan(2)
    expect(profile.leverageTargets.length).toBeGreaterThan(0)
    expect(profile.studyPlan).toHaveLength(7)
    expect(profile.insight?.insights).toHaveLength(3)
    expect(profile.insight?.motto.length).toBeGreaterThan(10)
    expect(profile.insight?.reviewRhythm.length).toBeGreaterThan(10)
    expect((profile.subjectMatrix ?? []).length).toBeGreaterThanOrEqual(3)
  })

  it('builds multi-folder Obsidian Vault preview with Wikilinks, Dataview, flashcards, and user-notes guard', () => {
    const vault = buildDemoObsidianPreview('cs_408')
    expect(vault.totalFiles).toBeGreaterThanOrEqual(5)
    expect(vault.totalWikilinks).toBeGreaterThan(0)

    const folders = new Set(vault.files.map((f) => f.folder))
    expect(folders.has('00-MOC')).toBe(true)
    expect(folders.has('01-试卷归档')).toBe(true)
    expect(folders.has('02-错题原子卡')).toBe(true)
    expect(folders.has('03-知识点星图')).toBe(true)
    expect(folders.has('04-个人画像')).toBe(true)

    const moc = vault.files.find((f) => f.folder === '00-MOC')!
    expect(moc.content).toContain('```dataview')
    expect(moc.content).toContain('[[认知画像与7日攻坚处方]]')

    const card = vault.files.find((f) => f.folder === '02-错题原子卡')!
    expect(card.content).toContain('flashcard')
    expect(card.content).toContain('<!-- zhiyue:user-notes-start -->')
  })

  it('builds Obsidian force-directed graph topology and adaptive quiz items', () => {
    const vault = buildDemoObsidianPreview('math_high')
    const graph = buildDemoObsidianGraph(vault)
    expect(graph.stats.nodeCount).toBeGreaterThanOrEqual(5)
    expect(graph.stats.edgeCount).toBeGreaterThan(0)
    expect(graph.nodes.some((n) => n.type === 'moc')).toBe(true)

    const quiz = buildDemoAdaptiveQuiz('math_high', 5)
    expect(quiz.totalCount).toBeGreaterThan(0)
    expect(quiz.totalCount).toBeLessThanOrEqual(5)
    expect(quiz.focusKps.length).toBeGreaterThan(0)
    expect(quiz.items[0].stem.length).toBeGreaterThan(5)
  })

  it('extracts user handwritten notes from Obsidian guard block cleanly', () => {
    const sample = '# Card\n<!-- zhiyue:user-notes-start -->\n- 求导前先检查定义域\n<!-- zhiyue:user-notes-end -->\n'
    expect(extractObsidianUserNotes(sample)).toBe('- 求导前先检查定义域')
    expect(extractObsidianUserNotes('# Plain note without markers')).toBe('')
  })

  it('packs valid UTF-8 ZIP blob starting with PK local file header', async () => {
    const vault = buildDemoObsidianPreview('physics_high')
    const blob = buildZipBlob(vault.files.map((f) => ({ path: f.path, content: f.content })))
    expect(blob.type).toBe('application/zip')
    const bytes = new Uint8Array(await blob.arrayBuffer())
    expect(bytes.length).toBeGreaterThan(100)
    // Standard ZIP local file header signature 0x50 0x4B 0x03 0x04
    expect(Array.from(bytes.slice(0, 4))).toEqual([0x50, 0x4b, 0x03, 0x04])
  })
})
