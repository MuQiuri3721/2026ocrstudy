import type {
  KnowledgeChunkDetail,
  MasteryOverview,
  ParseTaskItem,
  PrerequisiteGraph,
  QuestionItem,
  ReviewItem,
  TaskAnalysisBundle,
  VariantQuestionItem
} from '@/types/domain'
import { getDemoPaperSvgs } from './demoPaperSvg'

const PHYSICS_PAPER = getDemoPaperSvgs('physics_high')
const CS408_PAPER = getDemoPaperSvgs('cs_408')

/** 跨学科示范知识卡片（高中物理 + 大学/考研计算机 408） */
export const EXTRA_DEMO_CHUNKS: Record<string, KnowledgeChunkDetail> = {
  'CHK-PHY-01': {
    chunkCode: 'CHK-PHY-01',
    kpCode: 'PHY-MAG-04',
    kpName: '带电粒子在匀强磁场中的圆周运动',
    chapter: '磁场与电磁感应',
    chunkType: 'method',
    content:
      '带电粒子以速度 $v$ 垂直射入磁感应强度为 $B$ 的匀强磁场时，洛伦兹力提供向心力：$qvB = m\\frac{v^2}{R}$，得轨迹半径 $R = \\frac{mv}{qB}$、周期 $T = \\frac{2\\pi m}{qB}$。**周期 $T$ 与速率 $v$ 无关**，圆心角 $\\theta$ 决定运动时间 $t = \\frac{\\theta}{2\\pi}T$。',
    source: '人教版高中物理选择性必修二 · 第一章 1.2 磁场对运动电荷的作用力',
    curriculumRef: '物理课标 2.1.3：能分析带电粒子在匀强磁场中的圆周运动半径与周期'
  },
  'CHK-PHY-02': {
    chunkCode: 'CHK-PHY-02',
    kpCode: 'PHY-MEC-08',
    kpName: '动能定理与变力做功边界',
    chapter: '机械能守恒定律',
    chunkType: 'pitfall',
    content:
      '合外力做功等于物体动能变化量：$W_{\\text{合}} = \\Delta E_k = \\frac{1}{2}mv_2^2 - \\frac{1}{2}mv_1^2$。在斜面与粗糙圆弧衔接问题中，须把重力功 $mgh$ 与摩擦力功 $W_f$ 符号区分清楚，**滑动摩擦力沿曲面做功不可直接用 $\\mu mg\\cos\\theta\\cdot s$ 替代**。',
    source: '人教版高中物理必修二 · 第八章 8.3 动能和动能定理',
    curriculumRef: '物理课标 1.3.2：理解动能定理并能求解变力与多过程力学问题'
  },
  'CHK-408-01': {
    chunkCode: 'CHK-408-01',
    kpCode: 'CS-OS-07',
    kpName: '请求分页存储与 TLB 快表有效访存时间',
    chapter: '操作系统 · 内存管理',
    chunkType: 'method',
    content:
      '在单级页表加 TLB（快表）系统中，设 TLB 命中率为 $\\alpha$、访 TLB 耗时 $t_{\\text{TLB}}$、访主存耗时 $t_m$。若采用串行查找，有效访存时间 $EAT = \\alpha(t_{\\text{TLB}} + t_m) + (1-\\alpha)(t_{\\text{TLB}} + 2t_m)$；注意**未命中时先查页表再取数据，共访主存 2 次**，切忌漏算第二次访存。',
    source: '计算机专业基础 408 考纲 · 操作系统第三章 内存管理（自建原创知识卡）',
    curriculumRef: '408 考点 OS-3.2：掌握分页、多级页表、TLB 命中率与有效访存时间计算'
  },
  'CHK-408-02': {
    chunkCode: 'CHK-408-02',
    kpCode: 'CS-DS-11',
    kpName: 'B+ 树与红黑树在外存索引中的差异',
    chapter: '数据结构 · 查找与树索引',
    chunkType: 'pitfall',
    content:
      '数据库与文件系统索引优先选用 **B+ 树** 而非红黑树：B+ 树非叶结点仅存索引键不存记录指针，单磁盘块扇出度 $m$ 极大（数百级），树高 $h = O(\\log_m N)$ 仅 3–4 层，可极大减少磁盘 I/O；且叶结点构成有序链表，**天然支持高效范围查询**。',
    source: '计算机专业基础 408 考纲 · 数据结构第七章 查找（自建原创知识卡）',
    curriculumRef: '408 考点 DS-7.3：掌握 B 树、B+ 树结构特征及外存访问性能分析'
  }
}

export const EXTRA_DEMO_TASKS: ParseTaskItem[] = [
  {
    id: 104,
    taskNo: 'TSK-20261210-0104',
    traceId: 'tr-20261210-phy402',
    fileId: 504,
    fileName: '2026届高三物理力学与电磁学阶段诊断卷.pdf',
    subject: 'physics_high',
    subjectName: '高中物理',
    pageRange: '1-2',
    status: 'SUCCEEDED',
    stage: 'COMPLETED',
    progress: 100,
    retryCount: 0,
    createdAt: '2026-12-10 09:42:15',
    finishedAt: '2026-12-10 09:42:34',
    questionCount: 3,
    wrongCount: 2,
    avgMastery: 0.64,
    pages: [
      {
        id: 1041,
        pageNo: 1,
        rawImageUrl: PHYSICS_PAPER.raw,
        processedImageUrl: PHYSICS_PAPER.processed,
        layoutType: 'single_column',
        width: 960,
        height: 1280,
        avgConfidence: 0.928
      }
    ]
  },
  {
    id: 105,
    taskNo: 'TSK-20261210-0105',
    traceId: 'tr-20261210-408c19',
    fileId: 505,
    fileName: '计算机专业基础 408（操作系统与数据结构）模拟卷.pdf',
    subject: 'cs_408',
    subjectName: '计算机 408',
    pageRange: '1-2',
    status: 'SUCCEEDED',
    stage: 'COMPLETED',
    progress: 100,
    retryCount: 0,
    createdAt: '2026-12-10 09:56:04',
    finishedAt: '2026-12-10 09:56:21',
    questionCount: 3,
    wrongCount: 2,
    avgMastery: 0.58,
    pages: [
      {
        id: 1051,
        pageNo: 1,
        rawImageUrl: CS408_PAPER.raw,
        processedImageUrl: CS408_PAPER.processed,
        layoutType: 'single_column',
        width: 960,
        height: 1280,
        avgConfidence: 0.946
      }
    ]
  }
]

export const EXTRA_DEMO_QUESTIONS: Record<number, QuestionItem[]> = {
  104: [
    {
      id: 4001,
      taskId: 104,
      pageId: 1041,
      pageNo: 1,
      qid: '1',
      bbox: { x: 0.11, y: 0.17, w: 0.80, h: 0.21 },
      stem: '质量为 $m$、电荷量为 $q$ 的带电粒子，先后以速度 $v$ 和 $2v$ 垂直射入同一有界匀强磁场 $B$（均从入射边穿出），比较两次在磁场中的运动时间 $t_1, t_2$ 与轨迹半径 $R_1, R_2$。',
      originalStem: '质量为 m、电荷量为 q 的带电粒子，先后以速度 v 和 2v 垂直射入同一有界匀强磁场 B...',
      answerText: '半径 $R_2 = 2R_1$，因为速度变快一倍所以时间 $t_2 = \\frac{1}{2}t_1$',
      originalAnswer: '半径 R2=2R1，时间 t2=1/2 t1',
      markType: 'wrong',
      score: 0,
      fullScore: 6,
      difficulty: 1.2,
      ocrConfidence: 0.93,
      needsReview: false,
      isReviewed: true,
      reviewedAt: '2026-12-10 09:45:00',
      source: 'ocr_paper_api',
      knowledgePoints: [{ kpCode: 'PHY-MAG-04', kpName: '带电粒子在匀强磁场中的圆周运动', chapter: '磁场与电磁感应', confidence: 0.95 }]
    },
    {
      id: 4002,
      taskId: 104,
      pageId: 1041,
      pageNo: 1,
      qid: '2',
      bbox: { x: 0.11, y: 0.42, w: 0.80, h: 0.21 },
      stem: '质量 $m=2\\,\\text{kg}$ 的滑块从高 $h=1.8\\,\\text{m}$ 的粗糙四分之一圆弧轨道顶端静止滑下，底端速度 $v=4\\,\\text{m/s}$（$g=10\\,\\text{m/s}^2$），求下滑过程克服摩擦力做的功。',
      originalStem: '质量 m=2kg 的滑块从高 h=1.8m 的粗糙四分之一圆弧轨道顶端静止滑下...',
      answerText: '用 $W_f = \\mu mgR$ 尝试求变力功，未直接列动能定理 $mgh - W_f = \\frac{1}{2}mv^2$',
      originalAnswer: 'Wf = u*m*g*R...',
      markType: 'half',
      score: 4,
      fullScore: 8,
      difficulty: 1.15,
      ocrConfidence: 0.89,
      needsReview: true,
      isReviewed: false,
      reviewedAt: null,
      reviewReason: 'vlm_conflict',
      vlmEditRatio: 0.56,
      vlmCandidateStem: '质量 $m=2\\,\\text{kg}$ 的滑块从高 $h=1.8\\,\\text{m}$ 的粗糙四分之一圆弧轨道顶端静止滑下，底端速度 $v=4\\,\\text{m/s}$（$g=10\\,\\text{m/s}^2$），求下滑过程克服摩擦力做的功。',
      vlmCandidateAnswer: '用 $W_f = \\mu mgR$ 尝试求变力功，未直接列动能定理 $mgh - W_f = \\frac{1}{2}mv^2$',
      source: 'vlm_fallback',
      knowledgePoints: [{ kpCode: 'PHY-MEC-08', kpName: '动能定理与变力做功边界', chapter: '机械能守恒定律', confidence: 0.92 }]
    },
    {
      id: 4003,
      taskId: 104,
      pageId: 1041,
      pageNo: 1,
      qid: '3',
      bbox: { x: 0.11, y: 0.67, w: 0.80, h: 0.21 },
      stem: '水平光滑桌面上 $m=1\\,\\text{kg}$ 物体受水平恒力 $F=4\\,\\text{N}$ 作用，求加速度大小 $a$。',
      originalStem: '水平光滑桌面上 m=1kg 物体受水平恒力 F=4N 作用，求加速度大小 a。',
      answerText: '由牛顿第二定律 $a = F/m = 4\\,\\text{m/s}^2$',
      originalAnswer: 'a = F/m = 4 m/s^2',
      markType: 'correct',
      score: 4,
      fullScore: 4,
      difficulty: 0.8,
      ocrConfidence: 0.97,
      needsReview: false,
      isReviewed: true,
      reviewedAt: '2026-12-10 09:44:00',
      source: 'ocr_paper_api',
      knowledgePoints: [{ kpCode: 'PHY-MEC-02', kpName: '牛顿第二定律', chapter: '相互作用与运动定律', confidence: 0.98 }]
    }
  ],
  105: [
    {
      id: 5001,
      taskId: 105,
      pageId: 1051,
      pageNo: 1,
      qid: '1',
      bbox: { x: 0.08, y: 0.14, w: 0.82, h: 0.18 },
      stem: '某单级分页系统引入快表 TLB，访 TLB 耗时 $t_{\\text{TLB}}=10\\,\\text{ns}$，访主存耗时 $t_m=100\\,\\text{ns}$，TLB 命中率 $\\alpha=90\\%$（采用串行查找），求有效访存时间 $EAT$。',
      originalStem: '某单级分页系统引入快表 TLB，访 TLB 耗时 10ns，访主存 100ns，命中率 90%...',
      answerText: '错算为 $EAT = 0.9\\times 100 + 0.1\\times 200 = 110\\,\\text{ns}$（漏算 TLB 查找耗时与串行访存结构）',
      originalAnswer: '0.9*100 + 0.1*200 = 110ns',
      markType: 'wrong',
      score: 0,
      fullScore: 5,
      difficulty: 1.25,
      ocrConfidence: 0.95,
      needsReview: false,
      isReviewed: true,
      reviewedAt: '2026-12-10 09:58:00',
      source: 'ocr_paper_api',
      knowledgePoints: [{ kpCode: 'CS-OS-07', kpName: '请求分页存储与 TLB 快表有效访存时间', chapter: '操作系统 · 内存管理', confidence: 0.96 }]
    },
    {
      id: 5002,
      taskId: 105,
      pageId: 1051,
      pageNo: 1,
      qid: '2',
      bbox: { x: 0.08, y: 0.36, w: 0.82, h: 0.18 },
      stem: '简述关系型数据库外存索引普遍采用 B+ 树而非红黑树的两项核心原因。',
      originalStem: '简述关系型数据库外存索引普遍采用 B+ 树而非红黑树的两项核心原因。',
      answerText: '答出 B+ 树树高更低，但遗漏非叶结点不存数据指针与叶结点有序链表对范围查询的优势。',
      originalAnswer: 'B+ 树更矮，查询更快',
      markType: 'half',
      score: 3,
      fullScore: 6,
      difficulty: 1.1,
      ocrConfidence: 0.93,
      needsReview: false,
      isReviewed: true,
      reviewedAt: '2026-12-10 09:58:30',
      source: 'ocr_paper_api',
      knowledgePoints: [{ kpCode: 'CS-DS-11', kpName: 'B+ 树与红黑树在外存索引中的差异', chapter: '数据结构 · 查找与树索引', confidence: 0.94 }]
    },
    {
      id: 5003,
      taskId: 105,
      pageId: 1051,
      pageNo: 1,
      qid: '3',
      bbox: { x: 0.08, y: 0.58, w: 0.82, h: 0.15 },
      stem: 'TCP 慢开始阶段初始拥塞窗口 $\\text{cwnd}=1\\,\\text{MSS}$、阈值 $\\text{ssthresh}=16\\,\\text{MSS}$，无丢包时第 4 个 RTT 后的 $\\text{cwnd}$ 为多少？',
      originalStem: 'TCP 慢开始阶段初始 cwnd=1 MSS，ssthresh=16 MSS，第 4 个 RTT 后的 cwnd？',
      answerText: '指数翻倍：$1 \\to 2 \\to 4 \\to 8 \\to 16\\,\\text{MSS}$',
      originalAnswer: '16 MSS',
      markType: 'correct',
      score: 4,
      fullScore: 4,
      difficulty: 0.9,
      ocrConfidence: 0.96,
      needsReview: false,
      isReviewed: true,
      reviewedAt: '2026-12-10 09:59:00',
      source: 'ocr_paper_api',
      knowledgePoints: [{ kpCode: 'CS-CN-06', kpName: 'TCP 拥塞控制状态机', chapter: '计算机网络 · 传输层', confidence: 0.95 }]
    }
  ]
}

export const EXTRA_DEMO_ANALYSIS: Record<number, TaskAnalysisBundle> = {
  104: {
    taskId: 104,
    summary:
      '本卷聚焦高中物理「电磁学圆周运动」与「变力做功动能定理」。失分集中在误把圆周运动周期与线速度绑定，以及曲面变力做功未转向能量观点求解。',
    weakPoints: [
      {
        kpCode: 'PHY-MAG-04',
        kpName: '带电粒子在匀强磁场中的圆周运动',
        chapter: '磁场与电磁感应',
        mastery: 0.42,
        examWeight: 1.4,
        priorityScore: 0.81,
        wrongCount: 1,
        rootCauseName: '匀速圆周运动向心力'
      },
      {
        kpCode: 'PHY-MEC-08',
        kpName: '动能定理与变力做功边界',
        chapter: '机械能守恒定律',
        mastery: 0.56,
        examWeight: 1.3,
        priorityScore: 0.57,
        wrongCount: 1,
        rootCauseName: '功的正负与过程拆解'
      }
    ],
    vlmTriggerRate: 0.33,
    citationViolationRate: 0,
    refusalRate: 0,
    model: 'DeepSeek-V3 · Physics Shard',
    promptVer: 'v2-multi-subject',
    questionAnalyses: [
      {
        questionId: 4001,
        qid: '1',
        errorType: '概念混淆',
        minSupportSim: 0.918,
        isRefused: false,
        diagnosticAdvice: '牢记周期 $T=\\frac{2\\pi m}{qB}$ 与速率 $v$ 无关；两粒子均从同边界穿出，圆心角均为 $\\pi$，故运动时间严格相等 $t_1 = t_2 = \\frac{T}{2}$。',
        claims: [
          {
            claimId: 'phy-c1',
            text: '由 $qvB = m\\frac{v^2}{R}$ 推导周期 $T = \\frac{2\\pi R}{v} = \\frac{2\\pi m}{qB}$，可见**周期与速率 $v$ 独立**；两次均转过半周故 $t_1 = t_2$。',
            chunkCodes: ['CHK-PHY-01'],
            supportSim: 0.918
          }
        ],
        rootCauseChain: [
          { code: 'PHY-MAG-04', name: '带电粒子在磁场中的圆周运动', chapter: '磁场与电磁感应', depth: 0, mastery: 0.42, examWeight: 1.4, isTarget: true },
          { code: 'PHY-MAG-01', name: '洛伦兹力与左手定则', chapter: '磁场与电磁感应', depth: 1, mastery: 0.62, examWeight: 1.2 },
          { code: 'PHY-MEC-05', name: '匀速圆周运动向心力公式', chapter: '曲线运动', depth: 2, mastery: 0.54, examWeight: 1.15, isRootCause: true }
        ],
        rootCauseEdges: [
          { from: 'PHY-MEC-05', to: 'PHY-MAG-01', edgeType: 'hard' },
          { from: 'PHY-MAG-01', to: 'PHY-MAG-04', edgeType: 'hard' }
        ]
      },
      {
        questionId: 4002,
        qid: '2',
        errorType: '方法缺失',
        minSupportSim: 0.892,
        isRefused: false,
        diagnosticAdvice: '曲面轨道正压力随倾角实时变化，滑动摩擦力为变力，须直接应用动能定理 $mgh - W_f = \\frac{1}{2}mv^2$ 求得 $W_f = 36 - 16 = 20\\,\\text{J}$。',
        claims: [
          {
            claimId: 'phy-c2',
            text: '圆弧面上支持力 $N = mg\\cos\\theta + m\\frac{v^2}{r}$ 连续变化，不可套用恒力公式，应由动能定理 $W_{\\text{合}} = \\Delta E_k$ 一步算出 $W_f = 20\\,\\text{J}$。',
            chunkCodes: ['CHK-PHY-02'],
            supportSim: 0.892
          }
        ],
        rootCauseChain: [
          { code: 'PHY-MEC-08', name: '动能定理与变力做功边界', chapter: '机械能守恒定律', depth: 0, mastery: 0.56, examWeight: 1.3, isTarget: true },
          { code: 'PHY-MEC-05', name: '匀速圆周运动向心力公式', chapter: '曲线运动', depth: 1, mastery: 0.54, examWeight: 1.15, isRootCause: true }
        ],
        rootCauseEdges: [{ from: 'PHY-MEC-05', to: 'PHY-MEC-08', edgeType: 'soft' }]
      }
    ]
  },
  105: {
    taskId: 105,
    summary:
      '本卷对应计算机考研 408「操作系统内存管理」与「数据结构外存索引」。核心短板在于串行 TLB 有效访存模型漏算快表查询时间，以及跨科硬件局部性原理联系不够紧密。',
    weakPoints: [
      {
        kpCode: 'CS-OS-07',
        kpName: '请求分页存储与 TLB 快表有效访存时间',
        chapter: '操作系统 · 内存管理',
        mastery: 0.39,
        examWeight: 1.45,
        priorityScore: 0.88,
        wrongCount: 1,
        rootCauseName: '虚拟地址映射与主存层次'
      },
      {
        kpCode: 'CS-DS-11',
        kpName: 'B+ 树与红黑树在外存索引中的差异',
        chapter: '数据结构 · 查找与树索引',
        mastery: 0.54,
        examWeight: 1.3,
        priorityScore: 0.6,
        wrongCount: 1,
        rootCauseName: '磁盘块局部性与多路平衡树'
      }
    ],
    vlmTriggerRate: 0,
    citationViolationRate: 0,
    refusalRate: 0,
    model: 'DeepSeek-V3 · CS-408 Shard',
    promptVer: 'v2-multi-subject',
    questionAnalyses: [
      {
        questionId: 5001,
        qid: '1',
        errorType: '计算失误',
        minSupportSim: 0.934,
        isRefused: false,
        diagnosticAdvice: '串行访问模型下无论命中与否均先耗 $t_{\\text{TLB}}=10\\,\\text{ns}$：正确结果 $EAT = 0.9\\times(10+100) + 0.1\\times(10+200) = 99 + 21 = 120\\,\\text{ns}$。',
        claims: [
          {
            claimId: '408-c1',
            text: '串行查找快表公式为 $EAT = \\alpha(t_{\\text{TLB}}+t_m)+(1-\\alpha)(t_{\\text{TLB}}+2t_m) = 120\\,\\text{ns}$，原解遗漏了 $t_{\\text{TLB}}=10\\,\\text{ns}$。',
            chunkCodes: ['CHK-408-01'],
            supportSim: 0.934
          }
        ],
        rootCauseChain: [
          { code: 'CS-OS-07', name: '请求分页与 TLB 有效访存时间', chapter: '操作系统', depth: 0, mastery: 0.39, examWeight: 1.45, isTarget: true },
          { code: 'CS-CO-05', name: '虚拟地址映射与 Cache 层次', chapter: '计算机组成原理', depth: 1, mastery: 0.52, examWeight: 1.35 },
          { code: 'CS-CO-02', name: '主存编址与页框对齐', chapter: '计算机组成原理', depth: 2, mastery: 0.48, examWeight: 1.15, isRootCause: true }
        ],
        rootCauseEdges: [
          { from: 'CS-CO-02', to: 'CS-CO-05', edgeType: 'hard' },
          { from: 'CS-CO-05', to: 'CS-OS-07', edgeType: 'hard' }
        ]
      },
      {
        questionId: 5002,
        qid: '2',
        errorType: '审题偏差',
        minSupportSim: 0.905,
        isRefused: false,
        diagnosticAdvice: '回答 408 简答题须紧扣“磁盘块扇出度/树高降 I/O”与“叶结点双向有序链表支持顺序范围扫描”两条采分点。',
        claims: [
          {
            claimId: '408-c2',
            text: 'B+ 树非叶结点仅存关键字使单页扇出度大幅提升（树高仅 3–4 层减少磁盘 I/O），且叶结点有序串联高效支撑范围查询。',
            chunkCodes: ['CHK-408-02'],
            supportSim: 0.905
          }
        ],
        rootCauseChain: [
          { code: 'CS-DS-11', name: 'B+ 树与红黑树外存索引差异', chapter: '数据结构', depth: 0, mastery: 0.54, examWeight: 1.3, isTarget: true },
          { code: 'CS-CO-05', name: '外存块 I/O 与局部性原理', chapter: '计算机组成原理', depth: 1, mastery: 0.52, examWeight: 1.35, isRootCause: true }
        ],
        rootCauseEdges: [{ from: 'CS-CO-05', to: 'CS-DS-11', edgeType: 'hard' }]
      }
    ]
  }
}

export const EXTRA_DEMO_VARIANTS: Record<number, VariantQuestionItem[]> = {
  104: [
    {
      id: 9401,
      questionId: 4001,
      qid: '1',
      kpCode: 'PHY-MAG-04',
      kpName: '带电粒子在匀强磁场中的圆周运动',
      difficulty: 1.2,
      stem: '若将上述粒子换为比荷 $q/m$ 为原来 $2$ 倍的粒子，以相同速度 $v$ 垂直射入同一有界磁场，求轨迹半径与运动时间之比。',
      answer: '$R\' = \\frac{1}{2}R$，$t\' = \\frac{1}{2}t$',
      explanation: '由 $R = \\frac{mv}{qB}$ 与 $T = \\frac{2\\pi m}{qB}$，比荷加倍则 $R$ 与 $T$ 均减半，若同样转过半圆周则时间也减半。'
    }
  ],
  105: [
    {
      id: 9501,
      questionId: 5001,
      qid: '1',
      kpCode: 'CS-OS-07',
      kpName: '请求分页存储与 TLB 快表有效访存时间',
      difficulty: 1.25,
      stem: '若上述分页系统改为二级页表（快表命中仍访存 1 次，未命中须查两级页表+取数据共访存 3 次），其余参数不变，求新的 $EAT$。',
      answer: '$EAT = 130\\,\\text{ns}$',
      explanation: '$EAT = 0.9\\times(10+100) + 0.1\\times(10+3\\times 100) = 99 + 31 = 130\\,\\text{ns}$。'
    }
  ]
}

export const EXTRA_DEMO_PREREQ_GRAPHS: Record<string, PrerequisiteGraph> = {
  'PHY-MAG-04': {
    targetCode: 'PHY-MAG-04',
    nodes: [
      { code: 'PHY-MAG-04', name: '带电粒子在磁场中的圆周运动', chapter: '磁场与电磁感应', depth: 0, mastery: 0.42, examWeight: 1.4, isTarget: true },
      { code: 'PHY-MAG-01', name: '洛伦兹力与左手定则', chapter: '磁场与电磁感应', depth: 1, mastery: 0.62, examWeight: 1.2 },
      { code: 'PHY-MEC-05', name: '匀速圆周运动向心力公式', chapter: '曲线运动', depth: 2, mastery: 0.54, examWeight: 1.15, isRootCause: true }
    ],
    edges: [
      { from: 'PHY-MEC-05', to: 'PHY-MAG-01', edgeType: 'hard' },
      { from: 'PHY-MAG-01', to: 'PHY-MAG-04', edgeType: 'hard' }
    ]
  },
  'CS-OS-07': {
    targetCode: 'CS-OS-07',
    nodes: [
      { code: 'CS-OS-07', name: '请求分页与 TLB 有效访存时间', chapter: '操作系统', depth: 0, mastery: 0.39, examWeight: 1.45, isTarget: true },
      { code: 'CS-CO-05', name: '虚拟地址映射与 Cache 层次', chapter: '计算机组成原理', depth: 1, mastery: 0.52, examWeight: 1.35 },
      { code: 'CS-CO-02', name: '主存编址与页框对齐', chapter: '计算机组成原理', depth: 2, mastery: 0.48, examWeight: 1.15, isRootCause: true }
    ],
    edges: [
      { from: 'CS-CO-02', to: 'CS-CO-05', edgeType: 'hard' },
      { from: 'CS-CO-05', to: 'CS-OS-07', edgeType: 'hard' }
    ]
  }
}

export const EXTRA_DEMO_REVIEWS: ReviewItem[] = [
  {
    id: 405,
    questionId: 4001,
    taskId: 104,
    taskTitle: '2026届高三物理力学与电磁学阶段诊断卷.pdf',
    subject: 'physics_high',
    subjectName: '高中物理',
    qid: '第 1 题',
    kpCode: 'PHY-MAG-04',
    kpName: '带电粒子在匀强磁场中的圆周运动',
    stem: '带电粒子先后以速度 $v$ 与 $2v$ 垂直射入同一有界匀强磁场并从入射边穿出，比较两次运动时间 $t_1, t_2$ 与轨迹半径 $R_1, R_2$。',
    studentAnswer: '误认为速度加倍则时间减半（$t_2 = \\frac{1}{2}t_1$）。',
    correctSolution: '周期 $T = \\frac{2\\pi m}{qB}$ 与速率 $v$ 无关，两次转过圆心角均为 $\\pi$，故 $t_1 = t_2 = \\frac{\\pi m}{qB}$，$R_2 = 2R_1$。',
    errorType: '概念混淆',
    state: 'NEW',
    stability: 1.2,
    difficulty: 6.1,
    dueAt: '2026-12-10 10:00:00',
    reps: 0,
    lapses: 0,
    citations: ['CHK-PHY-01']
  },
  {
    id: 406,
    questionId: 5001,
    taskId: 105,
    taskTitle: '计算机专业基础 408（操作系统与数据结构）模拟卷.pdf',
    subject: 'cs_408',
    subjectName: '计算机 408',
    qid: '第 1 题',
    kpCode: 'CS-OS-07',
    kpName: '请求分页存储与 TLB 快表有效访存时间',
    stem: '单级分页系统串行查找快表：$t_{\\text{TLB}}=10\\,\\text{ns}$，$t_m=100\\,\\text{ns}$，命中率 $\\alpha=90\\%$，求有效访存时间 $EAT$。',
    studentAnswer: '漏加快表查找耗时，错算为 $110\\,\\text{ns}$。',
    correctSolution: '串行查找时命中耗时 $t_{\\text{TLB}}+t_m=110\\,\\text{ns}$，未命中耗时 $t_{\\text{TLB}}+2t_m=210\\,\\text{ns}$，故 $EAT = 0.9\\times 110 + 0.1\\times 210 = 120\\,\\text{ns}$。',
    errorType: '计算失误',
    state: 'LEARNING',
    stability: 1.5,
    difficulty: 6.4,
    dueAt: '2026-12-10 10:05:00',
    reps: 1,
    lapses: 0,
    citations: ['CHK-408-01']
  }
]

/** 按学科筛选生成离线演示学情看板 */
export const SUBJECT_DEMO_OVERVIEWS: Record<string, MasteryOverview> = {
  physics_high: {
    overallMastery: 0.64,
    analyzedTasks: 1,
    totalQuestions: 3,
    reviewedRate: 0.67,
    dueReviewCount: 1,
    chapterDistribution: [
      { chapter: '磁场与电磁感应', mastery: 0.42, questionCount: 1 },
      { chapter: '机械能守恒定律', mastery: 0.56, questionCount: 1 },
      { chapter: '运动定律基础', mastery: 0.94, questionCount: 1 }
    ],
    errorTypeDistribution: [
      { type: '概念混淆', count: 1 },
      { type: '方法缺失', count: 1 }
    ],
    weakTopList: [
      { kpCode: 'PHY-MAG-04', kpName: '带电粒子在匀强磁场中的圆周运动', chapter: '磁场与电磁感应', mastery: 0.42, examWeight: 1.4, evidenceStatus: 'sufficient' },
      { kpCode: 'PHY-MEC-08', kpName: '动能定理与变力做功边界', chapter: '机械能守恒定律', mastery: 0.56, examWeight: 1.3, evidenceStatus: 'sufficient' }
    ]
  },
  cs_408: {
    overallMastery: 0.58,
    analyzedTasks: 1,
    totalQuestions: 3,
    reviewedRate: 1.0,
    dueReviewCount: 1,
    chapterDistribution: [
      { chapter: '操作系统·内存', mastery: 0.39, questionCount: 1 },
      { chapter: '数据结构·索引', mastery: 0.54, questionCount: 1 },
      { chapter: '计算机网络·TCP', mastery: 0.92, questionCount: 1 }
    ],
    errorTypeDistribution: [
      { type: '计算失误', count: 1 },
      { type: '审题偏差', count: 1 }
    ],
    weakTopList: [
      { kpCode: 'CS-OS-07', kpName: '请求分页存储与 TLB 快表有效访存时间', chapter: '操作系统 · 内存管理', mastery: 0.39, examWeight: 1.45, evidenceStatus: 'sufficient' },
      { kpCode: 'CS-DS-11', kpName: 'B+ 树与红黑树在外存索引中的差异', chapter: '数据结构 · 查找与树索引', mastery: 0.54, examWeight: 1.3, evidenceStatus: 'sufficient' }
    ]
  }
}
