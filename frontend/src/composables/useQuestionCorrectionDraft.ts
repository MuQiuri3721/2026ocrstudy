import { reactive, watch } from 'vue'
import type { MarkType, QuestionItem } from '@/types/domain'

/** Keep the editable correction separate from image/crop presentation state. */
export function useQuestionCorrectionDraft(getQuestion: () => QuestionItem | null, isOpen: () => boolean) {
  const form = reactive({ stem: '', answerText: '', markType: 'wrong' as MarkType, score: 0 as number | null })
  watch([() => getQuestion()?.id, isOpen], () => {
    const question = getQuestion()
    if (!question || !isOpen()) return
    form.stem = question.stem
    form.answerText = question.answerText
    form.markType = question.markType
    form.score = question.score
  }, { immediate: true })
  return form
}
