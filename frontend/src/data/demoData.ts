import type {
  KnowledgeChunkDetail,
  MasteryOverview,
  MasteryTrendPoint,
  ParseTaskItem,
  PrerequisiteGraph,
  QuestionItem,
  ReviewItem,
  TaskAnalysisBundle,
  VariantQuestionItem
} from '@/types/domain'
import { DEMO_PAPER_PROCESSED_SVG, DEMO_PAPER_RAW_SVG } from './demoPaperSvg'
import {
  EXTRA_DEMO_ANALYSIS,
  EXTRA_DEMO_CHUNKS,
  EXTRA_DEMO_PREREQ_GRAPHS,
  EXTRA_DEMO_QUESTIONS,
  EXTRA_DEMO_REVIEWS,
  EXTRA_DEMO_TASKS,
  EXTRA_DEMO_VARIANTS
} from './multiSubjectDemo'

export const DEMO_CHUNKS: Record<string, KnowledgeChunkDetail> = {
  ...EXTRA_DEMO_CHUNKS,
  'CHK-0104': {
    chunkCode: 'CHK-0104',
    kpCode: 'KP-DRV-03',
    kpName: '乘积函数的求导法则',
    chapter: '一元函数导数及其应用',
    chunkType: 'definition',
    content:
      '若函数 $u(x)$ 与 $v(x)$ 均可导，则乘积函数 $[u(x)v(x)]\' = u\'(x)v(x) + u(x)v\'(x)$。特别地，对形如 $g(x)e^x$ 的函数有 $[g(x)e^x]\' = [g\'(x) + g(x)]e^x$，切忌遗漏第二项 $g(x)e^x$。',
    source: '人教 A 版选择性必修二 · 第五章 5.2.2 导数的四则运算法则',
    curriculumRef: '课标要求 4.2.2：能利用导数四则运算法则求简单复合与乘积函数导数'
  },
  'CHK-0118': {
    chunkCode: 'CHK-0118',
    kpCode: 'KP-DRV-07',
    kpName: '利用导数判定函数极值点',
    chapter: '一元函数导数及其应用',
    chunkType: 'pitfall',
    content:
      '可导函数 $f(x)$ 在 $x_0$ 处取得极值的必要条件是 $f\'(x_0)=0$，充分条件是 $f\'(x)$ 在 $x_0$ 两侧**异号**（左负右正为极小值点，左正右负为极大值点）。且极值点必须严格落在函数定义域内部。',
    source: '人教 A 版选择性必修二 · 第五章 5.3.2 函数的极值与最大(小)值',
    curriculumRef: '课标要求 4.2.3：结合函数图象理解极值与导数变号的充要关系'
  },
  'CHK-0209': {
    chunkCode: 'CHK-0209',
    kpCode: 'KP-SEQ-04',
    kpName: '等比数列片段和性质与指数运算',
    chapter: '数列',
    chunkType: 'method',
    content:
      '等比数列 $\\{a_n\\}$ 中，当 $q \\neq -1$ 时，$S_n, S_{2n}-S_n, S_{3n}-S_{2n}$ 成公比为 $q^n$ 的等比数列，故 $\\frac{S_{2n}}{S_n} = 1 + q^n$。解 $q^3 = 8$ 须仔细核验幂次根，$2^3 = 8$ 而非 $3^3 = 27$。',
    source: '人教 A 版选择性必修二 · 第四章 4.3.2 等比数列的前 n 项和公式',
    curriculumRef: '课标要求 4.1.3：掌握等比数列求和公式及片段和结构性质'
  },
  'CHK-0315': {
    chunkCode: 'CHK-0315',
    kpCode: 'KP-TRG-06',
    kpName: '三角函数整体代换与配角技巧',
    chapter: '三角函数',
    chunkType: 'method',
    content:
      '已知角 $\\theta = \\alpha + \\frac{\\pi}{6}$ 的三角函数值求 $\\sin 2\\alpha$ 时，应将目标角表示为 $2\\alpha = 2\\theta - \\frac{\\pi}{3}$，再展开 $\\sin(2\\theta - \\frac{\\pi}{3}) = \\sin 2\\theta\\cos\\frac{\\pi}{3} - \\cos 2\\theta\\sin\\frac{\\pi}{3}$，不可直接用 $\\sin 2\\theta$ 替代 $\\sin 2\\alpha$。',
    source: '人教 A 版必修一 · 第五章 5.5.1 两角和与差的正弦、余弦公式',
    curriculumRef: '课标要求 3.3.2：熟练进行角的拆配与恒等变换'
  },
  'CHK-0412': {
    chunkCode: 'CHK-0412',
    kpCode: 'KP-ALG-09',
    kpName: '一元二次方程根的分布（韦达定理约束）',
    chapter: '函数与方程基础',
    chunkType: 'pitfall',
    content:
      '二次方程 $Ax^2 + Bx + C = 0\\ (A \\neq 0)$ 在区间 $(0, +\\infty)$ 上有两个不等正根的充要条件为三联约束：$\\Delta = B^2 - 4AC > 0$ 且 $x_1 + x_2 = -\\frac{B}{A} > 0$ 且 $x_1 x_2 = \\frac{C}{A} > 0$。仅判 $\\Delta > 0$ 会混入负根。',
    source: '人教 A 版必修一 · 第二章 2.3 二次函数与一元二次方程、不等式',
    curriculumRef: '课标要求 1.2.3：掌握二次函数零点分布与参数范围等价转化'
  },
  'CHK-0507': {
    chunkCode: 'CHK-0507',
    kpCode: 'KP-CON-05',
    kpName: '椭圆焦点弦长最值与斜率不存在边界',
    chapter: '平面解析几何',
    chunkType: 'pitfall',
    content:
      '设过椭圆右焦点的直线为 $y = k(x-c)$ 时，**遗漏了斜率不存在的直线 $x = c$**（通径，长度为 $\\frac{2b^2}{a}$）。对椭圆 $\\frac{x^2}{4} + \\frac{y^2}{3} = 1$，通径长为 $\\frac{2\\times 3}{2} = 3$；应改设 $x = my + c$ 以一次性覆盖竖直直线。',
    source: '人教 A 版选择性必修一 · 第三章 3.1.2 椭圆的简单几何性质',
    curriculumRef: '课标要求 3.4.2：理解焦点弦性质并严谨讨论斜率不存在情形'
  }
}

export const DEMO_TASKS: ParseTaskItem[] = [
  ...EXTRA_DEMO_TASKS,
  {
    id: 101,
    taskNo: 'TSK-20261210-0101',
    traceId: 'tr-20261210-9f81c2',
    fileId: 501,
    fileName: '2026届高三数学阶段性诊断测试（一）.pdf',
    subject: 'math_high',
    subjectName: '高中数学',
    pageRange: '1-1',
    status: 'SUCCEEDED',
    stage: 'COMPLETED',
    progress: 100,
    retryCount: 0,
    createdAt: '2026-12-09 21:14:08',
    finishedAt: '2026-12-09 21:14:26',
    questionCount: 6,
    wrongCount: 5,
    avgMastery: 0.61,
    pages: [
      {
        id: 1001,
        pageNo: 1,
        rawImageUrl: DEMO_PAPER_RAW_SVG,
        processedImageUrl: DEMO_PAPER_PROCESSED_SVG,
        layoutType: 'double_column',
        width: 960,
        height: 1280,
        avgConfidence: 0.914,
        piiMasks: [
          { x: 0.029, y: 0.026, w: 0.068, h: 0.942, label: '密封线姓名/准考证' },
          { x: 0.12, y: 0.072, w: 0.5, h: 0.022, label: '页眉姓名/学号' }
        ]
      }
    ]
  },
  {
    id: 102,
    taskNo: 'TSK-20261206-0089',
    traceId: 'tr-20261206-4c19e0',
    fileId: 488,
    fileName: '导数与数列专题周测（第14周）.jpg',
    subject: 'math_high',
    subjectName: '高中数学',
    pageRange: '1-1',
    status: 'SUCCEEDED',
    stage: 'COMPLETED',
    progress: 100,
    retryCount: 0,
    createdAt: '2026-12-06 19:40:12',
    finishedAt: '2026-12-06 19:40:29',
    questionCount: 8,
    wrongCount: 3,
    avgMastery: 0.72,
    pages: [
      {
        id: 1002,
        pageNo: 1,
        rawImageUrl: DEMO_PAPER_RAW_SVG,
        processedImageUrl: DEMO_PAPER_PROCESSED_SVG,
        layoutType: 'double_column',
        width: 960,
        height: 1280,
        avgConfidence: 0.938
      }
    ]
  },
  {
    id: 103,
    taskNo: 'TSK-20261201-0064',
    traceId: 'tr-20261201-7e20b1',
    fileId: 451,
    fileName: '十一月月考数学试卷（选修一综合）.pdf',
    subject: 'math_high',
    subjectName: '高中数学',
    pageRange: '1-4',
    status: 'PARTIAL',
    stage: 'GENERATING',
    progress: 78,
    retryCount: 1,
    errorMsg: '第 3 页 1 道题二次校验超时，已保留结构化结果，可免 OCR 仅重试生成',
    createdAt: '2026-12-01 20:05:33',
    finishedAt: '2026-12-01 20:06:01',
    questionCount: 12,
    wrongCount: 4,
    avgMastery: 0.65,
    pages: [
      {
        id: 1003,
        pageNo: 1,
        rawImageUrl: DEMO_PAPER_RAW_SVG,
        processedImageUrl: DEMO_PAPER_PROCESSED_SVG,
        layoutType: 'double_column',
        width: 960,
        height: 1280,
        avgConfidence: 0.882
      }
    ]
  }
]

export const DEMO_QUESTIONS: Record<number, QuestionItem[]> = {
  ...EXTRA_DEMO_QUESTIONS,
  101: [
    {
      id: 201,
      taskId: 101,
      pageId: 1001,
      pageNo: 1,
      qid: '1',
      bbox: { x: 0.125, y: 0.148, w: 0.39, h: 0.115 },
      stem: '已知集合 $A = \\{x \\mid x^2 - 3x - 4 \\le 0\\}$，$B = \\{x \\mid \\ln x < 1\\}$，则 $A \\cap B =$（　）',
      originalStem: '已知集合 $A = \\{x \\mid x^2 - 3x - 4 \\le 0\\}$，$B = \\{x \\mid \\ln x < 1\\}$，则 $A \\cap B =$（　）',
      options: ['A. $[-1, e)$', 'B. $(0, e)$', 'C. $(0, 4]$', 'D. $[-1, 4]$'],
      answerText: 'B',
      originalAnswer: 'B',
      markType: 'correct',
      score: 5,
      fullScore: 5,
      difficulty: 0.8,
      ocrConfidence: 0.972,
      needsReview: false,
      isReviewed: false,
      source: 'ocr_paper_api',
      knowledgePoints: [{ kpCode: 'KP-SET-02', kpName: '集合交并补与对数不等式', chapter: '集合与常用逻辑用语', confidence: 0.96 }]
    },
    {
      id: 202,
      taskId: 101,
      pageId: 1001,
      pageNo: 1,
      qid: '2',
      bbox: { x: 0.125, y: 0.258, w: 0.39, h: 0.102 },
      stem: '函数 $f(x) = (x^2 - 2x)e^x$ 的极小值点为（　）',
      originalStem: '函数 $f(x) = (x^2 - 2x)e^x$ 的极小值点为（　）',
      options: ['A. $x = -\\sqrt{2}$', 'B. $x = 0$', 'C. $x = \\sqrt{2}$', 'D. $x = 2$'],
      answerText: "解：$f'(x) = (2x-2)e^x = 0 \\Rightarrow x=1$，选 B",
      originalAnswer: "解：$f'(x) = (2x-2)e^x = 0 \\Rightarrow x=1$，选 B",
      markType: 'wrong',
      score: 0,
      fullScore: 5,
      difficulty: 1.0,
      ocrConfidence: 0.941,
      needsReview: false,
      isReviewed: false,
      source: 'ocr_paper_api',
      knowledgePoints: [
        { kpCode: 'KP-DRV-07', kpName: '利用导数判定函数极值点', chapter: '一元函数导数及其应用', confidence: 0.95 },
        { kpCode: 'KP-DRV-03', kpName: '乘积函数的求导法则', chapter: '一元函数导数及其应用', confidence: 0.91 }
      ]
    },
    {
      id: 203,
      taskId: 101,
      pageId: 1001,
      pageNo: 1,
      qid: '3',
      bbox: { x: 0.125, y: 0.43, w: 0.39, h: 0.095 },
      stem: '已知等比数列 $\\{a_n\\}$ 的前 $n$ 项和为 $S_n$，若 $S_3 = 7$，$S_6 = 63$，则公比 $q = \\underline{\\qquad}$。',
      originalStem: '已知等比数列 $\\{a_n\\}$ 的前 $n$ 项和为 $S_n$，若 $S_3 = 7$，$S_6 = 63$，则公比 $q = \\underline{\\qquad}$。',
      answerText: '$q = 3$（草稿：$S_6 / S_3 = 1 + q^3 = 9 \\Rightarrow q^3 = 8 \\Rightarrow q = 3$）',
      originalAnswer: '$q = 3$（草稿：$S_6 / S_3 = 1 + q^3 = 9 \\Rightarrow q^3 = 8 \\Rightarrow q = 3$）',
      markType: 'wrong',
      score: 0,
      fullScore: 5,
      difficulty: 0.85,
      ocrConfidence: 0.928,
      needsReview: false,
      isReviewed: false,
      source: 'ocr_paper_api',
      knowledgePoints: [{ kpCode: 'KP-SEQ-04', kpName: '等比数列片段和性质', chapter: '数列', confidence: 0.94 }]
    },
    {
      id: 204,
      taskId: 101,
      pageId: 1001,
      pageNo: 1,
      qid: '4',
      bbox: { x: 0.125, y: 0.576, w: 0.39, h: 0.135 },
      stem: '已知 $\\sin\\left(\\alpha + \\frac{\\pi}{6}\\right) = \\frac{3}{5}$，$\\alpha \\in \\left(0, \\frac{\\pi}{2}\\right)$，求 $\\cos\\left(\\alpha - \\frac{\\pi}{3}\\right)$ 与 $\\sin 2\\alpha$ 的值。',
      originalStem: '已知 $\\sin\\left(\\alpha + \\frac{\\pi}{6}\\right) = \\frac{3}{5}$，$\\alpha \\in \\left(0, \\frac{\\pi}{2}\\right)$，求 $\\cos\\left(\\alpha - \\frac{\\pi}{3}\\right)$ 与 $\\sin 2\\alpha$ 的值。',
      answerText: '$\\cos(\\alpha-\\frac{\\pi}{3}) = \\frac{3}{5}$；$\\cos(\\alpha+\\frac{\\pi}{6})=\\frac{4}{5}$，算得 $\\sin 2\\alpha = \\frac{24}{25}$',
      originalAnswer: '$\\cos(\\alpha-\\frac{\\pi}{3}) = \\frac{3}{5}$；$\\cos(\\alpha+\\frac{\\pi}{6})=\\frac{4}{5}$，算得 $\\sin 2\\alpha = \\frac{24}{25}$',
      markType: 'half',
      score: 6,
      fullScore: 10,
      difficulty: 1.0,
      ocrConfidence: 0.896,
      needsReview: false,
      isReviewed: false,
      source: 'ocr_paper_api',
      knowledgePoints: [{ kpCode: 'KP-TRG-06', kpName: '三角函数配角与恒等变换', chapter: '三角函数', confidence: 0.93 }]
    },
    {
      id: 205,
      taskId: 101,
      pageId: 1001,
      pageNo: 1,
      qid: '5',
      bbox: { x: 0.548, y: 0.148, w: 0.398, h: 0.245 },
      stem: '（15分）已知函数 $f(x) = a\\ln x - x^2 + x$。\n(1) 当 $a = 2$ 时，求曲线 $y = f(x)$ 在 $x = 1$ 处的切线方程；\n(2) 若 $f(x)$ 在 $(0, +\\infty)$ 上有两个极值点 $x_1, x_2$，求实数 $a$ 的取值范围。',
      originalStem: '（15分）已知函数 $f(x) = a\\ln x - x^2 + x$。(1) 当 $a=2$ 时求切线；(2) 若在 $(0,+\\infty)$ 有两极值点求 $a$。',
      answerText: "(1) $y = x - 1$；(2) 令 $f'(x) = \\frac{a - 2x^2 + x}{x} = 0$，由 $\\Delta = 1 + 8a > 0$ 得 $a > -\\frac{1}{8}$。",
      originalAnswer: "(1) $y = x - 1$；(2) 令 $f'(x) = \\frac{a - 2x^2 + x}{x} = 0$，由 $\\Delta = 1 + 8a > 0$ 得 $a > -\\frac{1}{8}$。",
      markType: 'wrong',
      score: 5,
      fullScore: 15,
      difficulty: 1.2,
      ocrConfidence: 0.864,
      needsReview: false,
      isReviewed: false,
      source: 'ocr_paper_api',
      knowledgePoints: [
        { kpCode: 'KP-DRV-07', kpName: '含参导数极值点存在性', chapter: '一元函数导数及其应用', confidence: 0.96 },
        { kpCode: 'KP-ALG-09', kpName: '一元二次方程正根分布', chapter: '函数与方程基础', confidence: 0.89 }
      ]
    },
    {
      id: 206,
      taskId: 101,
      pageId: 1001,
      pageNo: 1,
      qid: '6',
      bbox: { x: 0.548, y: 0.465, w: 0.398, h: 0.155 },
      stem: '（17分）已知椭圆 $C: \\frac{x^2}{4} + \\frac{y^2}{3} = 1$，右焦点为 $F$，过 $F$ 的直线 $l$ 交 $C$ 于 $A, B$ 两点，求弦长 $|AB|$ 的最小值。',
      originalStem: '（17分）已知椭圆 $C: x^2/4 + y^2/3 = 1$，右焦点 $F$，过 $F$ 直线 $l$ 交 $C$ 于 $A,B$，求 $|AB|$ 最小值。',
      answerText: '设 $l: y = k(x-1)$，联立得 $|AB| = \\frac{12(1+k^2)}{3+4k^2}$，取 $k=0$ 得最小值为 $4$。',
      originalAnswer: '设 $l: y = k(x-1)$，联立得 $|AB| = 12(1+k^2)/(3+4k^2)$，取 $k=0$ 最小为 4。',
      markType: 'wrong',
      score: 7,
      fullScore: 17,
      difficulty: 1.2,
      ocrConfidence: 0.642,
      needsReview: true,
      isReviewed: false,
      reviewReason: 'vlm_conflict',
      vlmEditRatio: 0.58,
      vlmCandidateStem: '（17分）已知椭圆 $C: \\frac{x^2}{4} + \\frac{y^2}{3} = 1$，右焦点为 $F$，过 $F$ 的直线 $l$ 交 $C$ 于 $A, B$ 两点，求弦长 $|AB|$ 的最小值。',
      vlmCandidateAnswer: '设 $l: y = k(x-1)$，联立得 $|AB| = \\frac{12(1+k^2)}{3+4k^2}$，取 $k=0$ 得最小值为 $4$。',
      source: 'vlm_fallback',
      knowledgePoints: [{ kpCode: 'KP-CON-05', kpName: '椭圆焦点弦长与斜率讨论', chapter: '平面解析几何', confidence: 0.92 }]
    }
  ]
}

export const DEMO_ANALYSIS: Record<number, TaskAnalysisBundle> = {
  ...EXTRA_DEMO_ANALYSIS,
  101: {
    taskId: 101,
    summary:
      '本卷共 6 题（满分 57 分，实得 23 分），高危失分集中于「含参导数极值点与定义域正根约束」及「椭圆焦点弦斜率不存在边界」。沿 271 点先修图向上回溯发现，表层导数失分实质源于上游「一元二次方程正根分布（韦达约束）」与「乘积求导法则」掌握薄弱，建议优先按先修链补齐基础再攻压轴题。',
    weakPoints: [
      { kpCode: 'KP-DRV-07', kpName: '含参导数极值点存在性', chapter: '一元函数导数及其应用', mastery: 0.34, examWeight: 1.45, priorityScore: 0.957, wrongCount: 2, rootCauseName: '一元二次方程正根分布' },
      { kpCode: 'KP-CON-05', kpName: '椭圆焦点弦长与斜率讨论', chapter: '平面解析几何', mastery: 0.41, examWeight: 1.35, priorityScore: 0.796, wrongCount: 1, rootCauseName: '直线方程截距与斜率分类' },
      { kpCode: 'KP-TRG-06', kpName: '三角函数配角与恒等变换', chapter: '三角函数', mastery: 0.56, examWeight: 1.15, priorityScore: 0.506, wrongCount: 1, rootCauseName: '两角和差正余弦展开' },
      { kpCode: 'KP-SEQ-04', kpName: '等比数列片段和性质', chapter: '数列', mastery: 0.68, examWeight: 1.0, priorityScore: 0.32, wrongCount: 1, rootCauseName: '分数指数幂与立方根运算' }
    ],
    vlmTriggerRate: 0.167,
    citationViolationRate: 0.0,
    refusalRate: 0.0,
    model: 'deepseek-chat (JSON Guard v1)',
    promptVer: 'v1.2',
    questionAnalyses: [
      {
        questionId: 202,
        qid: '2',
        errorType: '概念混淆',
        minSupportSim: 0.842,
        isRefused: false,
        diagnosticAdvice: '求导时把 $(x^2-2x)e^x$ 误作仅对多项式求导。先固化 $[g(x)e^x]\'=[g\'(x)+g(x)]e^x$ 结构模板，再画导数符号表判定极小值点。',
        claims: [
          {
            claimId: 'c1',
            text: '作答中写出 $f\'(x)=(2x-2)e^x$，遗漏了乘积求导公式中的第二项 $(x^2-2x)e^x$，正确导数应为 $f\'(x)=(x^2-2)e^x$。',
            chunkCodes: ['CHK-0104'],
            supportSim: 0.876
          },
          {
            claimId: 'c2',
            text: '令 $f\'(x)=0$ 得 $x=\\pm\\sqrt{2}$；当 $x\\in(-\\sqrt{2},\\sqrt{2})$ 时 $f\'(x)<0$，当 $x>\\sqrt{2}$ 时 $f\'(x)>0$，故极小值点为 $x=\\sqrt{2}$（选 C）。',
            chunkCodes: ['CHK-0118'],
            supportSim: 0.842
          }
        ],
        rootCauseChain: [
          { code: 'KP-DRV-07', name: '导数判定极值点', chapter: '导数', depth: 0, mastery: 0.34, examWeight: 1.45, isTarget: true },
          { code: 'KP-DRV-03', name: '乘积函数求导法则', chapter: '导数', depth: 1, mastery: 0.42, examWeight: 1.2, isRootCause: true },
          { code: 'KP-FUN-05', name: '指数函数单调性与符号', chapter: '函数', depth: 2, mastery: 0.78, examWeight: 1.0 }
        ],
        rootCauseEdges: [
          { from: 'KP-FUN-05', to: 'KP-DRV-03', edgeType: 'soft' },
          { from: 'KP-DRV-03', to: 'KP-DRV-07', edgeType: 'hard' }
        ]
      },
      {
        questionId: 203,
        qid: '3',
        errorType: '计算失误',
        minSupportSim: 0.819,
        isRefused: false,
        diagnosticAdvice: '数列片段和列式完全正确，失分发生在最后一步 $q^3=8$ 误算为 $q=3$，养成代入回验习惯即可归零。',
        claims: [
          {
            claimId: 'c1',
            text: '利用片段和比例 $\\frac{S_6}{S_3}=1+q^3=\\frac{63}{7}=9$ 推导无误，但由 $q^3=8$ 错算出 $q=3$，正确公比应为 $q=2$。',
            chunkCodes: ['CHK-0209'],
            supportSim: 0.819
          }
        ],
        rootCauseChain: [
          { code: 'KP-SEQ-04', name: '等比数列片段和', chapter: '数列', depth: 0, mastery: 0.68, examWeight: 1.0, isTarget: true },
          { code: 'KP-ALG-02', name: '指数与立方根运算', chapter: '代数基础', depth: 1, mastery: 0.74, examWeight: 0.8, isRootCause: true }
        ],
        rootCauseEdges: [{ from: 'KP-ALG-02', to: 'KP-SEQ-04', edgeType: 'hard' }]
      },
      {
        questionId: 204,
        qid: '4',
        errorType: '方法缺失',
        minSupportSim: 0.858,
        isRefused: false,
        diagnosticAdvice: '第一问巧妙利用互余关系得分，但第二问误将 $\\sin(2\\alpha+\\frac{\\pi}{3})$ 当作 $\\sin 2\\alpha$，须补齐「目标角用已知角表达」的配角规范。',
        claims: [
          {
            claimId: 'c1',
            text: '令 $\\theta=\\alpha+\\frac{\\pi}{6}$，则 $\\sin 2\\theta=2\\sin\\theta\\cos\\theta=\\frac{24}{25}$ 是 $2\\alpha+\\frac{\\pi}{3}$ 的正弦值而非 $\\sin 2\\alpha$；正确应由 $2\\alpha=2\\theta-\\frac{\\pi}{3}$ 展开得 $\\sin 2\\alpha=\\frac{24-7\\sqrt{3}}{50}$。',
            chunkCodes: ['CHK-0315'],
            supportSim: 0.858
          }
        ],
        rootCauseChain: [
          { code: 'KP-TRG-06', name: '三角配角与恒等变换', chapter: '三角函数', depth: 0, mastery: 0.56, examWeight: 1.15, isTarget: true },
          { code: 'KP-TRG-03', name: '两角和差正余弦公式', chapter: '三角函数', depth: 1, mastery: 0.51, examWeight: 1.1, isRootCause: true },
          { code: 'KP-TRG-01', name: '诱导公式与象限符号', chapter: '三角函数', depth: 2, mastery: 0.83, examWeight: 0.9 }
        ],
        rootCauseEdges: [
          { from: 'KP-TRG-01', to: 'KP-TRG-03', edgeType: 'hard' },
          { from: 'KP-TRG-03', to: 'KP-TRG-06', edgeType: 'hard' }
        ]
      },
      {
        questionId: 205,
        qid: '5',
        errorType: '审题偏差',
        minSupportSim: 0.884,
        isRefused: false,
        diagnosticAdvice: '核心失分是忽略了 $\\ln x$ 的隐含定义域 $(0, +\\infty)$。导数方程 $2x^2-x-a=0$ 必须同时满足 $\\Delta>0$、$x_1+x_2>0$ 且 $x_1 x_2 = -\\frac{a}{2} > 0$，故 $-\\frac{1}{8} < a < 0$。',
        claims: [
          {
            claimId: 'c1',
            text: '极值点须落在对数函数定义域 $(0,+\\infty)$ 内且导数在其两侧变号，因此分子二次方程 $2x^2-x-a=0$ 须有两个不等**正实根**。',
            chunkCodes: ['CHK-0118'],
            supportSim: 0.884
          },
          {
            claimId: 'c2',
            text: '作答只列了 $\\Delta=1+8a>0$，漏掉韦达定理两根之积 $x_1 x_2 = -\\frac{a}{2} > 0$（即 $a<0$），导致范围右侧无界错误；正确范围为 $\\left(-\\frac{1}{8}, 0\\right)$。',
            chunkCodes: ['CHK-0412'],
            supportSim: 0.912
          }
        ],
        rootCauseChain: [
          { code: 'KP-DRV-07', name: '含参导数极值点存在性', chapter: '导数', depth: 0, mastery: 0.34, examWeight: 1.45, isTarget: true },
          { code: 'KP-ALG-09', name: '一元二次方程正根分布', chapter: '函数与方程', depth: 1, mastery: 0.38, examWeight: 1.25, isRootCause: true },
          { code: 'KP-FUN-02', name: '对数函数定义域边界', chapter: '函数', depth: 2, mastery: 0.62, examWeight: 1.0 },
          { code: 'KP-ALG-04', name: '韦达定理与判别式', chapter: '代数基础', depth: 2, mastery: 0.79, examWeight: 0.9 }
        ],
        rootCauseEdges: [
          { from: 'KP-FUN-02', to: 'KP-ALG-09', edgeType: 'soft' },
          { from: 'KP-ALG-04', to: 'KP-ALG-09', edgeType: 'hard' },
          { from: 'KP-ALG-09', to: 'KP-DRV-07', edgeType: 'hard' }
        ]
      },
      {
        questionId: 206,
        qid: '6',
        errorType: '方法缺失',
        minSupportSim: 0.867,
        isRefused: false,
        diagnosticAdvice: '本题触发了 VLM 低置信复核（原始置信度 0.642）。核心漏洞是设斜截式遗漏斜率不存在的通径直线，改设 $x=my+1$ 可一次求出最小值 $3$。',
        claims: [
          {
            claimId: 'c1',
            text: '设 $l: y=k(x-1)$ 时未讨论直线垂直于 $x$ 轴（斜率不存在）的情形；实际上 $|AB|=\\frac{12(1+k^2)}{3+4k^2}=3+\\frac{3}{3+4k^2}$ 随 $|k|$ 增大而递减，在 $k=0$ 处取到的是**最大值 4** 而非最小值。',
            chunkCodes: ['CHK-0507'],
            supportSim: 0.867
          },
          {
            claimId: 'c2',
            text: '当直线 $l$ 为 $x=1$（通径）时，弦长取到真正最小值 $\\frac{2b^2}{a}=\\frac{2\\times 3}{2}=3$。',
            chunkCodes: ['CHK-0507'],
            supportSim: 0.893
          }
        ],
        rootCauseChain: [
          { code: 'KP-CON-05', name: '椭圆焦点弦长最值', chapter: '解析几何', depth: 0, mastery: 0.41, examWeight: 1.35, isTarget: true },
          { code: 'KP-CON-02', name: '直线斜率存在性分类', chapter: '解析几何', depth: 1, mastery: 0.45, examWeight: 1.15, isRootCause: true },
          { code: 'KP-FUN-08', name: '分式函数单调性判断', chapter: '函数', depth: 2, mastery: 0.69, examWeight: 1.0 }
        ],
        rootCauseEdges: [
          { from: 'KP-FUN-08', to: 'KP-CON-02', edgeType: 'soft' },
          { from: 'KP-CON-02', to: 'KP-CON-05', edgeType: 'hard' }
        ]
      }
    ]
  }
}

export const DEMO_VARIANTS: Record<number, VariantQuestionItem[]> = {
  ...EXTRA_DEMO_VARIANTS,
  101: [
    {
      id: 301,
      questionId: 205,
      qid: '5',
      kpCode: 'KP-DRV-07',
      kpName: '含参导数极值点与正根约束',
      difficulty: 0.9,
      stem: '【变式 1 · 巩固】若函数 $g(x) = a\\ln x + x^2 - 3x$ 在 $(0, +\\infty)$ 上有两个极值点，求实数 $a$ 的取值范围。',
      answer: '$0 < a < \\frac{9}{8}$',
      explanation: "求导 $g'(x)=\\frac{2x^2-3x+a}{x}$，须方程 $2x^2-3x+a=0$ 有两不等正根：$\\Delta=9-8a>0$，且 $x_1+x_2=\\frac{3}{2}>0$，$x_1 x_2=\\frac{a}{2}>0$，联立得 $0<a<\\frac{9}{8}$。"
    },
    {
      id: 302,
      questionId: 205,
      qid: '5',
      kpCode: 'KP-DRV-07',
      kpName: '含参导数极值点与区间约束',
      difficulty: 1.1,
      stem: '【变式 2 · 进阶】已知 $h(x) = \\ln x - ax^2 + (a+1)x$ 在区间 $(1, 3)$ 内存在唯一极值点，求实数 $a$ 的取值范围。',
      answer: '$a \\in \\left(\\frac{2}{5}, 1\\right)$',
      explanation: "化简 $h'(x)=\\frac{-2ax^2+(a+1)x+1}{x}=\\frac{-(2ax-1)(x-1)}{x}$（校验端点变号条件），结合根在 $(1,3)$ 内的充要不等式即可求解。"
    },
    {
      id: 303,
      questionId: 205,
      qid: '5',
      kpCode: 'KP-ALG-09',
      kpName: '二次方程正根分布专项',
      difficulty: 1.0,
      stem: '【变式 3 · 溯源根因】关于 $x$ 的方程 $x^2 - (m+1)x + m + 4 = 0$ 有两个不相等的正实数根，求实数 $m$ 的取值范围。',
      answer: '$m > 5$',
      explanation: '由三联正根条件：$\\Delta=(m+1)^2-4(m+4)=m^2-2m-15>0$（$m>5$ 或 $m<-3$），且 $x_1+x_2=m+1>0$、$x_1 x_2=m+4>0$，联立解得 $m > 5$。'
    },
    {
      id: 304,
      questionId: 202,
      qid: '2',
      kpCode: 'KP-DRV-03',
      kpName: '乘积函数的求导与极值',
      difficulty: 0.9,
      stem: '【变式 1 · 巩固】求函数 $f(x) = (x^2 - 4x + 2)e^x$ 的极大值点与极小值点。',
      answer: '极大值点 $x = 1 - \\sqrt{3}$，极小值点 $x = 1 + \\sqrt{3}$',
      explanation: "利用 $[g(x)e^x]'=[g'(x)+g(x)]e^x$ 得 $f'(x)=[(2x-4)+(x^2-4x+2)]e^x=(x^2-2x-2)e^x$，两根为 $1\\pm\\sqrt{3}$，左正右负为极大值点 $1-\\sqrt{3}$，左负右正为极小值点 $1+\\sqrt{3}$。"
    },
    {
      id: 305,
      questionId: 202,
      qid: '2',
      kpCode: 'KP-DRV-03',
      kpName: '含指数乘积函数单调性',
      difficulty: 1.0,
      stem: '【变式 2 · 进阶】已知 $f(x) = (x - a)e^x$ 在 $x = 2$ 处取得极值，求实数 $a$ 的值及 $f(x)$ 的最小值。',
      answer: '$a = 3$，最小值为 $-e^2$',
      explanation: "$f'(x)=(x-a+1)e^x$，由 $f'(2)=0$ 得 $3-a=0 \\Rightarrow a=3$；此时 $x=2$ 为唯一极小值点，故 $f_{\\min}=f(2)=-e^2$。"
    },
    {
      id: 306,
      questionId: 202,
      qid: '2',
      kpCode: 'KP-DRV-07',
      kpName: '导数变号判定极值',
      difficulty: 1.0,
      stem: '【变式 3 · 辨析】判断 $f(x) = (x-1)^3 e^x$ 在 $x = 1$ 处是否为极值点，并说明理由。',
      answer: '不是极值点',
      explanation: "$f'(x)=(x-1)^2(x+2)e^x$，在 $x=1$ 左右两侧 $(x-1)^2 \\ge 0$ 恒不变号，故 $x=1$ 仅为驻点而非极值点。"
    },
    {
      id: 307,
      questionId: 206,
      qid: '6',
      kpCode: 'KP-CON-05',
      kpName: '反设直线方程求焦点弦最值',
      difficulty: 1.1,
      stem: '【变式 1 · 巩固】过椭圆 $\\frac{x^2}{9} + \\frac{y^2}{5} = 1$ 的左焦点作直线交椭圆于 $P, Q$ 两点，求 $|PQ|$ 的取值范围。',
      answer: '$\\left[\\frac{10}{3}, 6\\right]$',
      explanation: '最短弦为垂直于长轴的通径 $\\frac{2b^2}{a}=\\frac{10}{3}$，最长弦为长轴 $2a=6$；设 $x=my-2$ 可避免讨论斜率不存在。'
    }
  ]
}

export const DEMO_MASTERY_OVERVIEW: MasteryOverview = {
  overallMastery: 0.674,
  analyzedTasks: 6,
  totalQuestions: 58,
  reviewedRate: 0.89,
  dueReviewCount: 4,
  chapterDistribution: [
    { chapter: '集合与逻辑', mastery: 0.91, questionCount: 7 },
    { chapter: '数列', mastery: 0.74, questionCount: 9 },
    { chapter: '立体几何', mastery: 0.79, questionCount: 8 },
    { chapter: '概率统计', mastery: 0.82, questionCount: 7 },
    { chapter: '三角函数', mastery: 0.61, questionCount: 9 },
    { chapter: '解析几何', mastery: 0.46, questionCount: 8 },
    { chapter: '导数与应用', mastery: 0.39, questionCount: 10 }
  ],
  errorTypeDistribution: [
    { type: '概念混淆', count: 6 },
    { type: '方法缺失', count: 8 },
    { type: '审题偏差', count: 5 },
    { type: '计算失误', count: 4 }
  ],
  weakTopList: [
    { kpCode: 'KP-DRV-07', kpName: '含参导数极值点存在性', chapter: '导数与应用', mastery: 0.34, examWeight: 1.45, evidenceStatus: 'sufficient', rootCauseName: '一元二次方程正根分布' },
    { kpCode: 'KP-ALG-09', kpName: '一元二次方程正根分布', chapter: '函数与方程', mastery: 0.38, examWeight: 1.25, evidenceStatus: 'sufficient', rootCauseName: '定义域与韦达联立' },
    { kpCode: 'KP-CON-05', kpName: '椭圆焦点弦长与斜率分类', chapter: '解析几何', mastery: 0.41, examWeight: 1.35, evidenceStatus: 'sufficient', rootCauseName: '直线反设法 $x=my+c$' },
    { kpCode: 'KP-DRV-03', kpName: '乘积与复合函数求导', chapter: '导数与应用', mastery: 0.42, examWeight: 1.2, evidenceStatus: 'sufficient', rootCauseName: '四则求导结构化简' },
    { kpCode: 'KP-TRG-06', kpName: '三角函数配角与恒等变换', chapter: '三角函数', mastery: 0.56, examWeight: 1.15, evidenceStatus: 'sufficient', rootCauseName: '两角和差正余弦展开' },
    { kpCode: 'KP-SEQ-06', kpName: '错位相减法求和边界', chapter: '数列', mastery: 0.59, examWeight: 1.1, evidenceStatus: 'insufficient', rootCauseName: '等比求和项数核验' }
  ]
}

export const DEMO_MASTERY_TREND: MasteryTrendPoint[] = [
  { date: '11-10', taskNo: 'TSK-0031', label: '期中诊断卷', overall: 0.52, series: { 导数与应用: 0.28, 解析几何: 0.35, 三角函数: 0.48, 数列: 0.61 } },
  { date: '11-18', taskNo: 'TSK-0044', label: '函数专题测', overall: 0.57, series: { 导数与应用: 0.31, 解析几何: 0.38, 三角函数: 0.53, 数列: 0.65 } },
  { date: '11-25', taskNo: 'TSK-0052', label: '解析几何测', overall: 0.61, series: { 导数与应用: 0.35, 解析几何: 0.44, 三角函数: 0.55, 数列: 0.69 } },
  { date: '12-01', taskNo: 'TSK-0064', label: '十一月月考', overall: 0.64, series: { 导数与应用: 0.36, 解析几何: 0.43, 三角函数: 0.58, 数列: 0.71 } },
  { date: '12-06', taskNo: 'TSK-0089', label: '第14周周测', overall: 0.69, series: { 导数与应用: 0.41, 解析几何: 0.47, 三角函数: 0.62, 数列: 0.76 } },
  { date: '12-09', taskNo: 'TSK-0101', label: '一模阶段测', overall: 0.67, series: { 导数与应用: 0.39, 解析几何: 0.46, 三角函数: 0.61, 数列: 0.74 } }
]

export const DEMO_REVIEWS: ReviewItem[] = [
  {
    id: 401,
    questionId: 205,
    taskId: 101,
    taskTitle: '2026届高三数学阶段性诊断测试（一）',
    subject: 'math_high',
    subjectName: '高中数学',
    qid: '第 5 题 (2)',
    kpCode: 'KP-DRV-07',
    kpName: '含参导数极值点与正根约束',
    stem: '已知函数 $f(x) = a\\ln x - x^2 + x$。若 $f(x)$ 在 $(0, +\\infty)$ 上有两个极值点 $x_1, x_2$，求实数 $a$ 的取值范围。',
    studentAnswer: '原错答：仅判 $\\Delta = 1+8a > 0$ 得 $a > -\\frac{1}{8}$（遗漏两根皆正的韦达约束）。',
    correctSolution: "由 $f'(x)=\\frac{-2x^2+x+a}{x}=0$，须方程 $2x^2-x-a=0$ 在 $(0,+\\infty)$ 有两不等正根：$\\Delta=1+8a>0$、$x_1+x_2=\\frac{1}{2}>0$、$x_1 x_2=-\\frac{a}{2}>0$，联立解得 $-\\frac{1}{8} < a < 0$。",
    errorType: '审题偏差',
    state: 'NEW',
    stability: 1.2,
    difficulty: 6.8,
    dueAt: '2026-12-10 08:00:00',
    reps: 0,
    lapses: 0,
    citations: ['CHK-0118', 'CHK-0412']
  },
  {
    id: 402,
    questionId: 202,
    taskId: 101,
    taskTitle: '2026届高三数学阶段性诊断测试（一）',
    subject: 'math_high',
    subjectName: '高中数学',
    qid: '第 2 题',
    kpCode: 'KP-DRV-03',
    kpName: '乘积函数的求导法则',
    stem: '函数 $f(x) = (x^2 - 2x)e^x$ 的极小值点为（　）\nA. $x = -\\sqrt{2}$　B. $x = 0$　C. $x = \\sqrt{2}$　D. $x = 2$',
    studentAnswer: "原错答：$f'(x)=(2x-2)e^x$，遗漏了 $(x^2-2x)e^x$ 项，误选 B。",
    correctSolution: "$f'(x) = (2x-2 + x^2 - 2x)e^x = (x^2 - 2)e^x$。令 $f'(x)=0$ 得 $x=\\pm\\sqrt{2}$，导数在 $x=\\sqrt{2}$ 处左负右正，故极小值点为 $x=\\sqrt{2}$（选 C）。",
    errorType: '概念混淆',
    state: 'LEARNING',
    stability: 2.6,
    difficulty: 5.4,
    dueAt: '2026-12-10 08:00:00',
    reps: 1,
    lapses: 0,
    citations: ['CHK-0104', 'CHK-0118']
  },
  {
    id: 403,
    questionId: 206,
    taskId: 101,
    taskTitle: '2026届高三数学阶段性诊断测试（一）',
    subject: 'math_high',
    subjectName: '高中数学',
    qid: '第 6 题',
    kpCode: 'KP-CON-05',
    kpName: '椭圆焦点弦长与斜率分类',
    stem: '已知椭圆 $C: \\frac{x^2}{4} + \\frac{y^2}{3} = 1$，右焦点为 $F$，过 $F$ 的直线 $l$ 交 $C$ 于 $A, B$ 两点，求 $|AB|$ 的最小值。',
    studentAnswer: '原错答：设 $y=k(x-1)$ 未考虑 $x=1$ 竖直通径，误取 $k=0$ 得最小值为 4。',
    correctSolution: '改设 $x = my + 1$ 覆盖所有过右焦点直线，联立得 $|AB| = \\frac{12(1+m^2)}{3m^2+4} = 4 - \\frac{4}{3m^2+4} \\ge 3$，当 $m=0$（即通径 $x=1$）时取得最小值 $3$。',
    errorType: '方法缺失',
    state: 'REVIEW',
    stability: 4.5,
    difficulty: 6.2,
    dueAt: '2026-12-10 08:00:00',
    reps: 2,
    lapses: 1,
    citations: ['CHK-0507']
  },
  {
    id: 404,
    questionId: 204,
    taskId: 101,
    taskTitle: '2026届高三数学阶段性诊断测试（一）',
    subject: 'math_high',
    subjectName: '高中数学',
    qid: '第 4 题',
    kpCode: 'KP-TRG-06',
    kpName: '三角函数配角与恒等变换',
    stem: '已知 $\\sin\\left(\\alpha + \\frac{\\pi}{6}\\right) = \\frac{3}{5}$，$\\alpha \\in \\left(0, \\frac{\\pi}{2}\\right)$，求 $\\sin 2\\alpha$ 的值。',
    studentAnswer: '原错答：直接用 $2\\sin(\\alpha+\\frac{\\pi}{6})\\cos(\\alpha+\\frac{\\pi}{6}) = \\frac{24}{25}$ 作为 $\\sin 2\\alpha$。',
    correctSolution: '令 $\\theta=\\alpha+\\frac{\\pi}{6}$，则 $\\sin 2\\theta=\\frac{24}{25}$，$\\cos 2\\theta=\\frac{7}{25}$，利用 $2\\alpha = 2\\theta - \\frac{\\pi}{3}$ 得 $\\sin 2\\alpha = \\frac{24}{25}\\cdot\\frac{1}{2} - \\frac{7}{25}\\cdot\\frac{\\sqrt{3}}{2} = \\frac{24 - 7\\sqrt{3}}{50}$。',
    errorType: '方法缺失',
    state: 'LEARNING',
    stability: 1.8,
    difficulty: 5.9,
    dueAt: '2026-12-10 08:00:00',
    reps: 1,
    lapses: 0,
    citations: ['CHK-0315']
  },
  ...EXTRA_DEMO_REVIEWS
]

export const DEMO_PREREQ_GRAPHS: Record<string, PrerequisiteGraph> = {
  ...EXTRA_DEMO_PREREQ_GRAPHS,
  'KP-DRV-07': {
    targetCode: 'KP-DRV-07',
    nodes: [
      { code: 'KP-DRV-07', name: '含参导数极值点存在性', chapter: '导数', depth: 0, mastery: 0.34, examWeight: 1.45, isTarget: true },
      { code: 'KP-ALG-09', name: '一元二次方程正根分布', chapter: '函数与方程', depth: 1, mastery: 0.38, examWeight: 1.25, isRootCause: true },
      { code: 'KP-DRV-03', name: '乘积与复合函数求导', chapter: '导数', depth: 1, mastery: 0.42, examWeight: 1.2 },
      { code: 'KP-FUN-02', name: '对数函数定义域边界', chapter: '函数', depth: 2, mastery: 0.62, examWeight: 1.0 },
      { code: 'KP-ALG-04', name: '韦达定理与判别式', chapter: '代数基础', depth: 2, mastery: 0.79, examWeight: 0.9 }
    ],
    edges: [
      { from: 'KP-FUN-02', to: 'KP-ALG-09', edgeType: 'soft' },
      { from: 'KP-ALG-04', to: 'KP-ALG-09', edgeType: 'hard' },
      { from: 'KP-ALG-09', to: 'KP-DRV-07', edgeType: 'hard' },
      { from: 'KP-DRV-03', to: 'KP-DRV-07', edgeType: 'hard' }
    ]
  },
  'KP-ALG-09': {
    targetCode: 'KP-ALG-09',
    nodes: [
      { code: 'KP-ALG-09', name: '一元二次方程正根分布', chapter: '函数与方程', depth: 0, mastery: 0.38, examWeight: 1.25, isTarget: true },
      { code: 'KP-FUN-02', name: '函数定义域与端点约束', chapter: '函数', depth: 1, mastery: 0.62, examWeight: 1.0, isRootCause: true },
      { code: 'KP-ALG-04', name: '韦达定理与判别式', chapter: '代数基础', depth: 1, mastery: 0.79, examWeight: 0.9 }
    ],
    edges: [
      { from: 'KP-FUN-02', to: 'KP-ALG-09', edgeType: 'hard' },
      { from: 'KP-ALG-04', to: 'KP-ALG-09', edgeType: 'hard' }
    ]
  },
  'KP-CON-05': {
    targetCode: 'KP-CON-05',
    nodes: [
      { code: 'KP-CON-05', name: '椭圆焦点弦长与斜率分类', chapter: '解析几何', depth: 0, mastery: 0.41, examWeight: 1.35, isTarget: true },
      { code: 'KP-CON-02', name: '直线反设法与斜率存在性', chapter: '解析几何', depth: 1, mastery: 0.45, examWeight: 1.15, isRootCause: true },
      { code: 'KP-FUN-08', name: '分式函数单调性判断', chapter: '函数', depth: 2, mastery: 0.69, examWeight: 1.0 }
    ],
    edges: [
      { from: 'KP-FUN-08', to: 'KP-CON-02', edgeType: 'soft' },
      { from: 'KP-CON-02', to: 'KP-CON-05', edgeType: 'hard' }
    ]
  },
  'KP-DRV-03': {
    targetCode: 'KP-DRV-03',
    nodes: [
      { code: 'KP-DRV-03', name: '乘积与复合函数求导', chapter: '导数', depth: 0, mastery: 0.42, examWeight: 1.2, isTarget: true },
      { code: 'KP-DRV-01', name: '基本初等函数导数公式', chapter: '导数', depth: 1, mastery: 0.66, examWeight: 1.0, isRootCause: true },
      { code: 'KP-FUN-05', name: '指数与对数结构化简', chapter: '函数', depth: 2, mastery: 0.78, examWeight: 0.95 }
    ],
    edges: [
      { from: 'KP-FUN-05', to: 'KP-DRV-01', edgeType: 'soft' },
      { from: 'KP-DRV-01', to: 'KP-DRV-03', edgeType: 'hard' }
    ]
  },
  'KP-TRG-06': {
    targetCode: 'KP-TRG-06',
    nodes: [
      { code: 'KP-TRG-06', name: '三角函数配角与恒等变换', chapter: '三角函数', depth: 0, mastery: 0.56, examWeight: 1.15, isTarget: true },
      { code: 'KP-TRG-03', name: '两角和差正余弦公式', chapter: '三角函数', depth: 1, mastery: 0.51, examWeight: 1.1, isRootCause: true },
      { code: 'KP-TRG-01', name: '诱导公式与象限符号', chapter: '三角函数', depth: 2, mastery: 0.83, examWeight: 0.9 }
    ],
    edges: [
      { from: 'KP-TRG-01', to: 'KP-TRG-03', edgeType: 'hard' },
      { from: 'KP-TRG-03', to: 'KP-TRG-06', edgeType: 'hard' }
    ]
  },
  'KP-SEQ-06': {
    targetCode: 'KP-SEQ-06',
    nodes: [
      { code: 'KP-SEQ-06', name: '错位相减法求和边界', chapter: '数列', depth: 0, mastery: 0.59, examWeight: 1.1, isTarget: true },
      { code: 'KP-SEQ-04', name: '等比数列求和与项数核验', chapter: '数列', depth: 1, mastery: 0.68, examWeight: 1.0, isRootCause: true }
    ],
    edges: [{ from: 'KP-SEQ-04', to: 'KP-SEQ-06', edgeType: 'hard' }]
  }
}
