import { describe, expect, it } from 'vitest'
import { effectScope, nextTick, reactive } from 'vue'
import { useQuestionCorrectionDraft } from '@/composables/useQuestionCorrectionDraft'
import { DEMO_QUESTIONS } from '@/data/demoData'

describe('question correction draft', () => {
  it('preserves edited text, mark and score across crop toggles and late image loading', async () => {
    const props = reactive({ question: structuredClone(DEMO_QUESTIONS[101][0]), open: true, image: '', crop: true })
    const scope = effectScope()
    const form = scope.run(() => useQuestionCorrectionDraft(() => props.question, () => props.open))!
    Object.assign(form, { stem: '已改题干', answerText: '已改答案', markType: 'correct', score: 5 })
    props.crop = false
    props.image = 'blob:late-page'
    props.question = { ...props.question }
    await nextTick()
    expect(form).toMatchObject({ stem: '已改题干', answerText: '已改答案', markType: 'correct', score: 5 })
    scope.stop()
  })

  it('initializes the newly selected question and a reopened editor from saved values', async () => {
    const question = structuredClone(DEMO_QUESTIONS[101][0])
    const props = reactive({ question, open: true })
    const scope = effectScope()
    const form = scope.run(() => useQuestionCorrectionDraft(() => props.question, () => props.open))!
    form.stem = '未保存的草稿'
    props.question = { ...question, id: question.id + 999, stem: '另一道题' }
    await nextTick()
    expect(form.stem).toBe('另一道题')
    props.open = false
    await nextTick()
    form.stem = '关闭后的草稿'
    props.open = true
    await nextTick()
    expect(form.stem).toBe('另一道题')
    scope.stop()
  })
})
