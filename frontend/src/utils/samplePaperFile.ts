interface SampleAsset {
  url: string
  fileName: string
}

const REAL_SAMPLE_ASSETS: Record<string, SampleAsset> = {
  college_math: { url: '/samples/college-math-real.png', fileName: '高等数学期中A卷-真实手写样卷.png' },
  math_high: { url: '/samples/math-high-real.png', fileName: '高中数学解答题-真实手写样卷.png' },
  physics_high: { url: '/samples/physics-graded.png', fileName: '大学物理-手写红笔批改样卷.png' },
  college_physics: { url: '/samples/physics-graded.png', fileName: '大学物理-手写红笔批改样卷.png' },
  digital_circuit: { url: '/samples/digital-circuit-graded.png', fileName: '数字电子技术-手写红笔批改样卷.png' },
  programming: { url: '/samples/programming-graded.png', fileName: 'C语言程序设计-手写红笔批改样卷.png' }
}

interface SampleTemplate {
  fileName: string
  headerTitle: string
  studentLine: string
  leftLines: string[]
  rightLines: string[]
}

const TEMPLATES: Record<string, SampleTemplate> = {
  math_high: {
    fileName: '2026届高三数学阶段性诊断测试（一）.png',
    headerTitle: '2026届高三数学阶段性诊断测试（一）',
    studentLine: '姓名：示例同学    考号：20260718    班级：课程示例班',
    leftLines: [
      '1. 已知函数 f(x) = x ln x - ax，讨论单调性。',
      '解：f\'(x) = ln x + 1 - a，令 f\'(x) = 0...',
      '2. 设等比数列 {a_n} 满足 a_1 + a_3 = 10。',
      '解：q^2 = 4 => q = 2 (漏讨论 q = -2)'
    ],
    rightLines: [
      '3. 已知椭圆 x^2/4 + y^2/3 = 1，求焦点弦长。',
      '解：联立直线 y = kx + 1 得判别式...',
      '4. 已知三角函数 f(x) = sin(2x + pi/3)。',
      '解：最小正周期 T = pi。'
    ]
  },
  math_junior: {
    fileName: '九年级数学二次函数与圆阶段检测.png',
    headerTitle: '九年级数学 · 二次函数与圆阶段检测',
    studentLine: '姓名：林致远    学号：20260903    班级：初三(3)班',
    leftLines: [
      '1. 求抛物线 y = x^2 - 4x + 3 的顶点与对称轴。',
      '解：配方得 y = (x-2)^2 - 1，对称轴 x = 2。',
      '2. 解一元二次方程 x^2 - 5x + 6 = 0。',
      '解：因式分解 (x-2)(x-3) = 0。'
    ],
    rightLines: [
      '3. 已知圆 O 半径为 5，弦 AB 长为 8，求弦心距。',
      '解：由垂径定理 d = sqrt(5^2 - 4^2) = 3。',
      '4. 相似三角形对应边比为 2:3，求面积比。',
      '解：面积比为 4:9。'
    ]
  },
  physics_high: {
    fileName: '2026届高三物理力学与电磁学诊断卷.png',
    headerTitle: '2026届高三物理 · 力学与电磁学诊断测试',
    studentLine: '姓名：示例同学    考号：20260718    班级：课程示例班',
    leftLines: [
      '1. 带电粒子以 v 与 2v 垂直射入匀强磁场 B。',
      '解：R = mv/(qB)，误判周期 T 与速度成反比。',
      '2. 质量 2kg 滑块沿粗糙圆弧滑下求摩擦力功。',
      '解：由动能定理 mgh - W_f = 1/2 m v^2。'
    ],
    rightLines: [
      '3. 导体棒在双轨匀强磁场中切割磁感线。',
      '解：E = BLv，I = E / (R + r)。',
      '4. 水平光滑面 F = 4N，m = 1kg，求加速度。',
      '解：a = F / m = 4 m/s^2。'
    ]
  },
  chemistry_high: {
    fileName: '高三化学反应原理与电化学阶段测.png',
    headerTitle: '高中化学 · 反应原理与电化学阶段测试',
    studentLine: '姓名：示例同学    考号：20260718    班级：课程示例班',
    leftLines: [
      '1. 已知可逆反应 N2 + 3H2 <=> 2NH3，判断平衡移动。',
      '解：增大压强平衡向气体分子数减小方向移动。',
      '2. 写出碱性氢氧燃料电池负极电极反应式。',
      '解：H2 - 2e- + 2OH- = 2H2O。'
    ],
    rightLines: [
      '3. 比较等浓度 Na2CO3 与 NaHCO3 溶液 pH。',
      '解：CO3^2- 水解程度更大，pH 更高。',
      '4. 判断乙酸乙酯制备中浓硫酸的作用。',
      '解：催化剂与吸水剂。'
    ]
  },
  english_high: {
    fileName: '高中英语语法填空与阅读理解诊断卷.png',
    headerTitle: '高中英语 · 非谓语动词与长难句诊断卷',
    studentLine: 'Name: Sample Student    ID: 20260718    Class: A',
    leftLines: [
      '1. _____ (see) from the top, the city looks bright.',
      'Ans: Seeing (misused active participle -> Seen)',
      '2. It was in 2026 _____ the lab was founded.',
      'Ans: that (emphatic structure).'
    ],
    rightLines: [
      '3. Not only _____ he finish the task, but also...',
      'Ans: did (partial inversion).',
      '4. Reading Q4: Infer the author\'s attitude.',
      'Ans: Objective and analytical.'
    ]
  },
  chinese_high: {
    fileName: '高中语文文言文与现代文论证测试.png',
    headerTitle: '高中语文 · 文言虚词与论述类文本测验',
    studentLine: '姓名：示例同学    考号：20260718    班级：课程示例班',
    leftLines: [
      '1. 辨析“之”“其”在文言句中的代词与助词用法。',
      '答：混淆主谓之间取消句子独立性的“之”。',
      '2. 赏析律诗颈联的动静结合手法。',
      '答：以声衬静，意境开阔。'
    ],
    rightLines: [
      '3. 梳理论述类文本中心论点与分论点结构。',
      '答：总-分-总递进式论证。',
      '4. 默写《赤壁赋》中写江面景色的名句。',
      '答：白露横江，水光接天。'
    ]
  },
  cs_408: {
    fileName: '计算机专业基础408操作系统与数据结构模拟卷.png',
    headerTitle: '计算机专业基础 408 · 操作系统与数据结构模拟卷',
    studentLine: '姓名：示例同学    准考证号：2026040812    专业：计算机技术',
    leftLines: [
      '1. TLB 耗时 10ns，主存 100ns，命中率 90%，求 EAT。',
      '解：误算为 110ns，正确为 0.9*110+0.1*210=120ns。',
      '2. 简述外存索引优先选用 B+ 树而非红黑树原因。',
      '解：扇出大树高低降 I/O，叶链表支持范围查询。'
    ],
    rightLines: [
      '3. TCP 慢开始 cwnd=1 MSS，第 4 个 RTT 后大小？',
      '解：指数增长至 16 MSS。',
      '4. 比较快速排序与归并排序的空间复杂度。',
      '解：快排平均 O(log n)，归并 O(n)。'
    ]
  }
}

/**
 * 按当前所选学科动态生成一张合法的 1 页 PNG 合成试卷 File（含真实 \x89PNG 魔数、
 * 页眉学生信息区、双栏题干与红笔批改标记），在离线与实时后端上传全链路均可通过真实校验。
 */
export async function buildDemoMathPaperFile(subjectCode = 'math_high'): Promise<File> {
  const realAsset = REAL_SAMPLE_ASSETS[subjectCode]
  if (realAsset && typeof window !== 'undefined' && typeof fetch === 'function') {
    try {
      const resp = await fetch(realAsset.url)
      if (resp.ok) {
        const blob = await resp.blob()
        const head = new Uint8Array(await blob.slice(0, 4).arrayBuffer())
        if (head[0] === 0x89 && head[1] === 0x50 && head[2] === 0x4e && head[3] === 0x47) {
          return new File([blob], realAsset.fileName, { type: 'image/png' })
        }
      }
    } catch {
      // 单测或离线静态资源不可达时自动回落下方合成卷
    }
  }
  const tpl = TEMPLATES[subjectCode] || TEMPLATES.math_high
  if (typeof document !== 'undefined') {
    const canvas = document.createElement('canvas')
    canvas.width = 900
    canvas.height = 1200
    const ctx = canvas.getContext('2d')
    if (ctx) {
      ctx.fillStyle = '#FFFFFF'
      ctx.fillRect(0, 0, 900, 1200)

      // 顶部页眉姓名区（供后端 OpenCV PII 脱敏展示）
      ctx.fillStyle = '#17181A'
      ctx.font = 'bold 23px sans-serif'
      ctx.fillText(tpl.headerTitle, 175, 56)
      ctx.font = '15px sans-serif'
      ctx.fillStyle = '#4A4A4C'
      ctx.fillText(tpl.studentLine, 210, 90)
      ctx.strokeStyle = '#94A0B0'
      ctx.beginPath()
      ctx.moveTo(60, 112)
      ctx.lineTo(840, 112)
      ctx.stroke()

      // 中缝双栏分隔线
      ctx.strokeStyle = '#D6D5CF'
      ctx.setLineDash([6, 6])
      ctx.beginPath()
      ctx.moveTo(450, 130)
      ctx.lineTo(450, 1140)
      ctx.stroke()
      ctx.setLineDash([])

      // 左右栏题目
      ctx.fillStyle = '#17181A'
      ctx.font = '16px sans-serif'
      const yOffsets = [180, 225, 420, 465]
      tpl.leftLines.forEach((line, i) => ctx.fillText(line, 66, yOffsets[i] ?? 180 + i * 50))
      tpl.rightLines.forEach((line, i) => ctx.fillText(line, 474, yOffsets[i] ?? 180 + i * 50))

      // 模拟教师红笔批改标记（供双区 HSV 红笔检测识别）
      ctx.strokeStyle = '#D62828'
      ctx.lineWidth = 4
      ctx.beginPath()
      ctx.moveTo(355, 165)
      ctx.lineTo(400, 210)
      ctx.moveTo(400, 165)
      ctx.lineTo(355, 210)
      ctx.stroke()

      ctx.beginPath()
      ctx.moveTo(355, 415)
      ctx.lineTo(377, 442)
      ctx.lineTo(415, 395)
      ctx.moveTo(383, 418)
      ctx.lineTo(410, 430)
      ctx.stroke()

      ctx.beginPath()
      ctx.moveTo(775, 415)
      ctx.lineTo(795, 440)
      ctx.lineTo(835, 395)
      ctx.stroke()

      const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, 'image/png'))
      if (blob) {
        return new File([blob], tpl.fileName, { type: 'image/png' })
      }
    }
  }
  const minimalPng = new Uint8Array([
    0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a, 0x00, 0x00, 0x00, 0x0d, 0x49, 0x48, 0x44, 0x52,
    0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00, 0x01, 0x08, 0x02, 0x00, 0x00, 0x00, 0x90, 0x77, 0x53,
    0xde, 0x00, 0x00, 0x00, 0x0c, 0x49, 0x44, 0x41, 0x54, 0x08, 0xd7, 0x63, 0xf8, 0xff, 0xff, 0x3f,
    0x00, 0x05, 0xfe, 0x02, 0xfe, 0xdc, 0xcc, 0x59, 0xe7, 0x00, 0x00, 0x00, 0x00, 0x49, 0x45, 0x4e,
    0x44, 0xae, 0x42, 0x60, 0x82
  ])
  return new File([minimalPng], tpl.fileName, { type: 'image/png' })
}
