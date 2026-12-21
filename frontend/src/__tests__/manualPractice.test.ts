import { describe, expect, it } from 'vitest'
import { buildManualPracticeNote, canAutomaticallyGrade } from '@/utils/manualPractice'
import type { AdaptiveQuizItem } from '@/types/domain'

const original: AdaptiveQuizItem = {
  itemType: 'question', questionId: 9, kpCode: 'MATH-1', kpName: '算术', difficulty: 1,
  stem: '1+1等于多少？', referenceAnswer: '3', leverageScore: 1, leverageReason: '', explanation: ''
}

describe('manual original-paper practice', () => {
  it('never automatically grades an original question even if an older backend sends the student answer as a reference', () => {
    expect(canAutomaticallyGrade(original)).toBe(false)
    expect(canAutomaticallyGrade({ ...original, referenceAnswer: null, referenceAnswerAvailable: false })).toBe(false)
  })

  it('preserves a correct short answer for human review without inventing a score or mastery', () => {
    const note = buildManualPracticeNote(original, '2')
    expect(note.markdown).toContain('## 本次作答\n\n2')
    expect(note.markdown).toContain('待人工复核')
    expect(note.markdown).toContain('未自动评分，也未更新掌握度')
    expect(note.markdown).not.toContain('参考答案：3')
    expect(note).not.toHaveProperty('score')
    expect(note).not.toHaveProperty('masteryAfter')
  })

  it('allows server grading only for a variant with a usable reference answer', () => {
    const variant = { ...original, itemType: 'variant' as const, variantId: 88, referenceAnswer: '2' }
    expect(canAutomaticallyGrade(variant)).toBe(true)
    expect(canAutomaticallyGrade({ ...variant, referenceAnswerAvailable: false })).toBe(false)
    expect(canAutomaticallyGrade({ ...variant, referenceAnswer: ' ' })).toBe(false)
  })
})
