import type { AdaptiveQuizItem } from '@/types/domain'

/** Original papers contain student answers, which cannot be used as an answer key. */
export function canAutomaticallyGrade(item: AdaptiveQuizItem): boolean {
  return item.itemType === 'variant' && Boolean(item.variantId)
    && item.referenceAnswerAvailable !== false && Boolean(item.referenceAnswer?.trim())
}

export function buildManualPracticeNote(item: AdaptiveQuizItem, answer: string) {
  return {
    title: `待人工复核 · ${item.kpName} · 第${item.questionId}题`,
    markdown: [
      '# 原卷复做 · 待人工复核',
      '',
      `知识点：${item.kpName}（${item.kpCode}）`,
      `原题编号：${item.questionId}`,
      '',
      '## 题目', '', item.stem,
      '', '## 本次作答', '', answer.trim(),
      '', '## 复核状态', '',
      '待人工复核。本题未提供可验证的标准答案，已保留作答；未自动评分，也未更新掌握度。',
      '', '请对照教师提供的答案或课程资料复核，再决定是否加入 FSRS 复习。'
    ].join('\n')
  }
}
