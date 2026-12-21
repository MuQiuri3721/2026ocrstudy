import { describe, expect, it } from 'vitest'
import {
  adaptLiveAnalysis,
  adaptLiveGraph,
  adaptLiveMasteryOverview,
  adaptLiveQuestion,
  adaptLiveReviewItem,
  adaptLiveTask
} from '@/api/liveAdapters'

describe('liveAdapters', () => {
  it('shows an unknown model honestly and preserves real audit metadata', () => {
    expect(adaptLiveAnalysis({}, 1).model).toBe('未记录')
    const analysis = adaptLiveAnalysis({ model: 'qwen-plus', promptVer: 'v2', vlmTriggerRate: 0.5 }, 1)
    expect(analysis.model).toBe('qwen-plus')
    expect(analysis.vlmTriggerRate).toBe(0.5)
  })

  it('does not fabricate a demo page for a live task that has no parsed pages', () => {
    expect(adaptLiveTask({ id: 8, status: 'QUEUED' }).pages).toEqual([])
    expect(adaptLiveTask({ id: 9, pages: [] }).pages).toEqual([])
  })

  it('does not replace missing live image paths with an unrelated demo paper', () => {
    const page = adaptLiveTask({ id: 9, pages: [{ id: 1, pageNo: 1 }] }).pages?.[0]
    expect(page?.rawImageUrl).toBe('')
    expect(page?.processedImageUrl).toBe('')
  })

  it('adaptLiveTask maps T013 fields and guards broken relative image paths', () => {
    const task = adaptLiveTask({
      id: 7,
      taskNo: 'TSK-20261210-007',
      traceId: 'tr-007',
      fileId: 12,
      fileName: '江苏省高三模拟数学卷.pdf',
      subject: 'math_high',
      status: 'SUCCEEDED',
      progress: 100,
      questionCount: 18,
      wrongCount: 4,
      pages: [
        { id: 1, pageNo: 1, rawImagePath: 'demo/paper-2.png', processedImagePath: '/api/files/12/preview' }
      ]
    })

    expect(task.fileName).toBe('江苏省高三模拟数学卷.pdf')
    expect(task.questionCount).toBe(18)
    expect(task.wrongCount).toBe(4)
    // demo/ 与 uploads/ 这类相对路径一律等鉴权 blob 到位再显示，绝不再回退成内置演示卷，
    // 否则真实题框会画在另一张卷子上（历史上就是「框错了」的根因）。
    expect(task.pages?.[0].rawImageUrl).toBe('')
    expect(task.pages?.[0].serverRawPath).toBe('demo/paper-2.png')
    expect(task.pages?.[0].processedImageUrl).toBe('/api/files/12/preview')
  })

  it('adaptLiveQuestion avoids duplicate Q prefix, scales bbox, and preserves originals', () => {
    const q = adaptLiveQuestion(
      {
        id: 21,
        qid: 'Q14',
        bboxCoord: '[100, 200, 500, 350]',
        stem: '校正后题干 $x^2-1=0$',
        originalStem: '原始 OCR 题干',
        answerText: '校正作答',
        originalAnswer: '原始作答',
        vlmCandidateStem: 'VLM 题干 $x^2-1=0$',
        vlmCandidateAnswer: 'VLM 作答 $x=\\pm 1$',
        reviewReason: 'vlm_conflict',
        vlmEditRatio: 0.615,
        needsReview: 1,
        markType: 'wrong',
        kpCodes: ['HS-M-DER-003']
      },
      7,
      0
    )

    expect(q.qid).toBe('14')
    expect(q.bbox).toEqual({ x: 0.1, y: 0.2, w: 0.4, h: 0.15 })
    expect(q.originalStem).toBe('原始 OCR 题干')
    expect(q.originalAnswer).toBe('原始作答')
    expect(q.vlmCandidateStem).toBe('VLM 题干 $x^2-1=0$')
    expect(q.vlmCandidateAnswer).toBe('VLM 作答 $x=\\pm 1$')
    expect(q.reviewReason).toBe('vlm_conflict')
    expect(q.vlmEditRatio).toBe(0.615)
    expect(q.needsReview).toBe(true)
    expect(q.knowledgePoints[0].kpName).toBe('导数与函数单调性')
  })

  it('adaptLiveAnalysis joins claims with citations and constructs prerequisite edges', () => {
    const bundle = adaptLiveAnalysis(
      {
        summary: '整卷摘要',
        items: [
          {
            questionId: 21,
            qid: '14',
            errorType: '概念混淆',
            minSupportSim: 0.91,
            claimsJson: JSON.stringify([{ claim_id: 'c1', text: '遗漏定义域 $x>0$' }]),
            citationsJson: JSON.stringify([{ claim_id: 'c1', chunk_codes: ['CHK-001', 'CHK-002'] }]),
            rootCauseChain: JSON.stringify([
              { code: 'HS-M-DER-003', name: '导数与单调性', mastery: 0.4 },
              { code: 'HS-M-FUNC-002', name: '函数单调性', mastery: 0.55 }
            ])
          }
        ]
      },
      7
    )

    expect(bundle.questionAnalyses[0].claims[0].chunkCodes).toEqual(['CHK-001', 'CHK-002'])
    expect(bundle.questionAnalyses[0].rootCauseEdges).toEqual([
      { from: 'HS-M-FUNC-002', to: 'HS-M-DER-003', edgeType: 'hard' }
    ])
  })

  it('adaptLiveGraph computes reverse BFS depths from target node', () => {
    const g = adaptLiveGraph(
      {
        nodes: [
          { code: 'A', name: '目标节点', mastery: 0.4 },
          { code: 'B', name: '一级先修', mastery: 0.6 },
          { code: 'C', name: '二级根因', mastery: 0.5 }
        ],
        edges: [
          { from: 'B', to: 'A', edgeType: 'hard' },
          { from: 'C', to: 'B', edgeType: 'soft' }
        ]
      },
      'A'
    )

    const byCode = Object.fromEntries(g.nodes.map((n) => [n.code, n]))
    expect(byCode.A.depth).toBe(0)
    expect(byCode.A.isTarget).toBe(true)
    expect(byCode.B.depth).toBe(1)
    expect(byCode.C.depth).toBe(2)
    expect(byCode.C.isRootCause).toBe(true)
  })

  it('adaptLiveMasteryOverview consumes real T013 chapter & examWeight fields', () => {
    const ov = adaptLiveMasteryOverview({
      weakTop: [
        { kpCode: 'HS-M-DER-003', name: '导数与函数单调性', chapter: '一元函数导数', mastery: 0.38, examWeight: 1.45 },
        { kpCode: 'HS-M-DER-002', name: '导数的运算', chapter: '一元函数导数', mastery: 0.62, examWeight: 1.2 }
      ],
      errorTypes: [{ errorType: '概念混淆', count: 3 }]
    })

    expect(ov.weakTopList[0].chapter).toBe('一元函数导数')
    expect(ov.weakTopList[0].examWeight).toBe(1.45)
    expect(ov.chapterDistribution).toHaveLength(1)
    expect(ov.chapterDistribution[0]).toEqual({ chapter: '一元函数导数', mastery: 0.5, questionCount: 2 })
  })

  it('adaptLiveReviewItem consumes real T013 review metadata and falls back safely', () => {
    const enriched = adaptLiveReviewItem({
      id: 3,
      questionId: 18,
      taskId: 2,
      fileName: '高三月考数学卷.pdf',
      qid: 'Q18',
      kpCode: 'HS-M-DER-003',
      kpName: '导数与函数单调性',
      stem: '求 $f(x)=x\\ln x$ 的单调区间',
      studentAnswer: '未限定 $x>0$',
      errorType: '隐含条件遗漏',
      explanation: JSON.stringify([
        { claim_id: 'c1', text: '定义域 $(0,+\\infty)$ 不可忽略' },
        { claim_id: 'c2', text: '令 $f\'(x)=\\ln x+1=0$ 得极小值点 $x=e^{-1}$' }
      ]),
      citations: ['CHK-DER-01', 'CHK-FUNC-02'],
      state: 'REVIEW',
      stability: 3.5,
      difficulty: 6.2
    })

    expect(enriched.qid).toBe('Q18')
    expect(enriched.taskTitle).toBe('高三月考数学卷.pdf')
    expect(enriched.studentAnswer).toContain('$x>0$')
    expect(enriched.errorType).toBe('隐含条件遗漏')
    expect(enriched.correctSolution).toContain('1. 定义域 $(0,+\\infty)$ 不可忽略')
    expect(enriched.correctSolution).toContain('2. 令 $f\'(x)=\\ln x+1=0$')
    expect(enriched.citations).toEqual(['CHK-DER-01', 'CHK-FUNC-02'])

    const legacy = adaptLiveReviewItem({ id: 4, questionId: 9, stem: '旧版接口仅含题干' })
    expect(legacy.qid).toBe('Q9')
    expect(legacy.citations).toEqual([])
    expect(legacy.errorType).toBe('错题巩固')
  })
})
