/**
 * 生成高还原度高中数学试卷扫描图（原图 vs OpenCV 透视矫正 + 页眉 PII 脱敏图）
 * 用于离线演示与前后对比帘（Before / After Curtain）直观展示 F4 / F6 / F7 能力。
 */

function toSvgDataUrl(svg: string): string {
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg.trim())}`
}

export const DEMO_PAPER_RAW_SVG = toSvgDataUrl(`
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 1280" width="960" height="1280">
  <defs>
    <linearGradient id="paperBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#ECE7DA"/>
      <stop offset="55%" stop-color="#E5DEC9"/>
      <stop offset="100%" stop-color="#DCD4BE"/>
    </linearGradient>
    <linearGradient id="shadowShade" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="rgba(45,38,26,0.16)"/>
      <stop offset="16%" stop-color="rgba(45,38,26,0)"/>
      <stop offset="88%" stop-color="rgba(45,38,26,0)"/>
      <stop offset="100%" stop-color="rgba(45,38,26,0.12)"/>
    </linearGradient>
  </defs>
  <rect width="960" height="1280" fill="#B9B2A2"/>
  <g transform="translate(18, 12) rotate(-1.35, 480, 640)">
    <rect x="24" y="20" width="912" height="1240" rx="4" fill="url(#paperBg)" stroke="#ABA28E" stroke-width="2"/>
    <rect x="24" y="20" width="912" height="1240" fill="url(#shadowShade)"/>

    <!-- 左侧密封线（含考生隐私信息） -->
    <line x1="94" y1="30" x2="94" y2="1245" stroke="#5A5346" stroke-width="1.4" stroke-dasharray="8 6"/>
    <text x="58" y="340" font-family="SimSun, serif" font-size="16" fill="#3B352A" transform="rotate(-90, 58, 340)">密　封　线　内　不　要　答　题</text>
    <text x="64" y="690" font-family="Microsoft YaHei, sans-serif" font-size="14" fill="#2A2620" transform="rotate(-90, 64, 690)">班级：课程示例班　姓名：示例同学　准考证号：20260718042</text>

    <!-- 页眉标题与个人隐私信息 -->
    <text x="515" y="76" text-anchor="middle" font-family="SimSun, serif" font-size="24" font-weight="bold" fill="#22201C">2026 届高三数学阶段性诊断测试（一）</text>
    <text x="128" y="114" font-family="Microsoft YaHei, sans-serif" font-size="14" fill="#3A352C">姓名：示例同学　　学号：20250318　　考场：第04考场　　满分：150分</text>
    <line x1="118" y1="130" x2="906" y2="130" stroke="#3B352A" stroke-width="1.8"/>

    <!-- 红色公章（测试红笔检测印章过滤） -->
    <g transform="translate(822, 84)" opacity="0.72">
      <circle cx="0" cy="0" r="34" fill="none" stroke="#C83428" stroke-width="2.6"/>
      <circle cx="0" cy="0" r="28" fill="none" stroke="#C83428" stroke-width="0.9"/>
      <text x="0" y="5" text-anchor="middle" font-family="SimSun, serif" font-size="11" fill="#C83428" font-weight="bold">教务处印</text>
    </g>

    <!-- 中缝双栏分割线 -->
    <line x1="514" y1="146" x2="514" y2="1220" stroke="#9B9382" stroke-width="1" stroke-dasharray="4 4"/>

    <!-- 左栏 Q1（选择题 · 正确） -->
    <text x="126" y="176" font-family="Microsoft YaHei, sans-serif" font-size="15" font-weight="bold" fill="#1F1D19">一、选择题（每题 5 分）</text>
    <text x="126" y="210" font-family="SimSun, serif" font-size="15" fill="#22201C">1. 已知集合 A = {x | x² - 3x - 4 ≤ 0}，B = {x | ln x &lt; 1}，</text>
    <text x="144" y="236" font-family="SimSun, serif" font-size="15" fill="#22201C">则 A ∩ B = (　　)</text>
    <text x="144" y="268" font-family="SimSun, serif" font-size="14" fill="#2D2A24">A. [-1, e)　　B. (0, e)　　C. (0, 4]　　D. [-1, 4]</text>
    <text x="275" y="236" font-family="Comic Sans MS, cursive" font-size="18" fill="#1E4B8F" font-weight="bold">B</text>
    <!-- 红笔对勾 -->
    <path d="M 432 214 L 448 234 L 484 192" fill="none" stroke="#CC2B22" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>
    <text x="454" y="256" font-family="Comic Sans MS, cursive" font-size="17" fill="#CC2B22">+5</text>

    <!-- 左栏 Q2（选择题 · 错误） -->
    <text x="126" y="346" font-family="SimSun, serif" font-size="15" fill="#22201C">2. 函数 f(x) = (x² - 2x)eˣ 的极小值点为 (　　)</text>
    <text x="144" y="382" font-family="SimSun, serif" font-size="14" fill="#2D2A24">A. x = -√2　　B. x = 0　　C. x = √2　　D. x = 2</text>
    <text x="144" y="424" font-family="Comic Sans MS, cursive" font-size="14" fill="#254C8A">解：f'(x) = (2x-2)eˣ = 0 =&gt; x = 1 ? 选 B</text>
    <!-- 红笔大叉 -->
    <path d="M 436 356 L 478 398 M 478 356 L 436 398" fill="none" stroke="#CC2B22" stroke-width="4" stroke-linecap="round"/>
    <text x="444" y="424" font-family="Comic Sans MS, cursive" font-size="17" fill="#CC2B22">0分</text>

    <!-- 左栏 Q3（填空题 · 错误） -->
    <text x="126" y="534" font-family="Microsoft YaHei, sans-serif" font-size="15" font-weight="bold" fill="#1F1D19">二、填空题（每题 5 分）</text>
    <text x="126" y="570" font-family="SimSun, serif" font-size="15" fill="#22201C">3. 已知等比数列 {aₙ} 的前 n 项和为 Sₙ，</text>
    <text x="144" y="596" font-family="SimSun, serif" font-size="15" fill="#22201C">若 S₃ = 7，S₆ = 63，则公比 q = ________。</text>
    <text x="352" y="594" font-family="Comic Sans MS, cursive" font-size="17" fill="#254C8A">3</text>
    <text x="144" y="638" font-family="Comic Sans MS, cursive" font-size="13.5" fill="#254C8A">草稿：S₆/S₃ = 1 + q³ = 9 =&gt; q³ = 8 =&gt; q = 3 (写错)</text>
    <!-- 红笔叉与圈改 -->
    <path d="M 438 566 L 476 604 M 476 566 L 438 604" fill="none" stroke="#CC2B22" stroke-width="3.8" stroke-linecap="round"/>
    <circle cx="358" cy="588" r="14" fill="none" stroke="#CC2B22" stroke-width="2.2"/>

    <!-- 左栏 Q4（三角函数 · 半对） -->
    <text x="126" y="756" font-family="SimSun, serif" font-size="15" fill="#22201C">4. 已知 sin(α + π/6) = 3/5，α ∈ (0, π/2)，</text>
    <text x="144" y="782" font-family="SimSun, serif" font-size="15" fill="#22201C">求 cos(α - π/3) 与 sin 2α 的值。</text>
    <text x="144" y="828" font-family="Comic Sans MS, cursive" font-size="13.5" fill="#254C8A">解：cos(α-π/3) = sin(α+π/6) = 3/5 ✓</text>
    <text x="144" y="858" font-family="Comic Sans MS, cursive" font-size="13.5" fill="#254C8A">cos(α+π/6) = 4/5，直接算 sin 2α = 24/25</text>
    <text x="144" y="888" font-family="Comic Sans MS, cursive" font-size="13.5" fill="#254C8A">（未扣除 π/3 偏移角）</text>
    <!-- 红笔半对符号 -->
    <path d="M 434 794 L 448 812 L 478 774 M 450 784 L 468 806" fill="none" stroke="#CC2B22" stroke-width="3.5" stroke-linecap="round"/>
    <text x="438" y="838" font-family="Comic Sans MS, cursive" font-size="16" fill="#CC2B22">6/10</text>

    <!-- 右栏 Q5（导数压轴大题 · 错误） -->
    <text x="536" y="176" font-family="Microsoft YaHei, sans-serif" font-size="15" font-weight="bold" fill="#1F1D19">三、解答题（共 32 分）</text>
    <text x="536" y="212" font-family="SimSun, serif" font-size="15" fill="#22201C">5.（15分）已知函数 f(x) = a·ln x - x² + x。</text>
    <text x="554" y="240" font-family="SimSun, serif" font-size="14.5" fill="#22201C">(1) 当 a = 2 时，求曲线 y = f(x) 在 x = 1 处切线；</text>
    <text x="554" y="268" font-family="SimSun, serif" font-size="14.5" fill="#22201C">(2) 若 f(x) 在 (0, +∞) 上有两个极值点 x₁, x₂，</text>
    <text x="576" y="294" font-family="SimSun, serif" font-size="14.5" fill="#22201C">求实数 a 的取值范围。</text>
    <text x="554" y="346" font-family="Comic Sans MS, cursive" font-size="13.5" fill="#254C8A">解：(1) f'(x) = 2/x - 2x + 1，f'(1) = 1，f(1) = 0</text>
    <text x="554" y="374" font-family="Comic Sans MS, cursive" font-size="13.5" fill="#254C8A">切线方程：y = x - 1。</text>
    <text x="554" y="410" font-family="Comic Sans MS, cursive" font-size="13.5" fill="#254C8A">(2) f'(x) = (a - 2x² + x)/x = 0</text>
    <text x="554" y="438" font-family="Comic Sans MS, cursive" font-size="13.5" fill="#254C8A">令 Δ = 1 + 8a &gt; 0，解得 a &gt; -1/8。</text>
    <text x="554" y="470" font-family="Comic Sans MS, cursive" font-size="13" fill="#CC2B22">漏检验两根均在定义域 (0,+∞) 内！</text>
    <path d="M 848 396 L 886 434 M 886 396 L 848 434" fill="none" stroke="#CC2B22" stroke-width="4" stroke-linecap="round"/>
    <text x="844" y="464" font-family="Comic Sans MS, cursive" font-size="17" fill="#CC2B22">5/15</text>

    <!-- 右栏 Q6（解析几何 · 低置信手写待校对） -->
    <text x="536" y="616" font-family="SimSun, serif" font-size="15" fill="#22201C">6.（17分）已知椭圆 C: x²/4 + y²/3 = 1，右焦点 F，</text>
    <text x="554" y="644" font-family="SimSun, serif" font-size="14.5" fill="#22201C">过 F 的直线 l 交 C 于 A, B 两点，求 |AB| 最小值。</text>
    <text x="554" y="694" font-family="Comic Sans MS, cursive" font-size="13.5" fill="#254C8A">解：c = 1，F(1,0)，设 l: y = k(x-1)</text>
    <text x="554" y="724" font-family="Comic Sans MS, cursive" font-size="13.5" fill="#254C8A">联立得 (3+4k²)x² - 8k²x + 4k² - 12 = 0</text>
    <text x="554" y="754" font-family="Comic Sans MS, cursive" font-size="13.5" fill="#254C8A">|AB| = 12(1+k²)/(3+4k²)，当 k=0 时最小为 4（误）</text>
    <path d="M 848 686 L 886 724 M 886 686 L 848 724" fill="none" stroke="#CC2B22" stroke-width="3.8" stroke-linecap="round"/>
    <text x="844" y="754" font-family="Comic Sans MS, cursive" font-size="17" fill="#CC2B22">7/17</text>
  </g>
</svg>
`)

export const DEMO_PAPER_PROCESSED_SVG = toSvgDataUrl(`
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 1280" width="960" height="1280">
  <rect width="960" height="1280" fill="#FFFFFF"/>
  <rect x="16" y="16" width="928" height="1248" fill="#FCFBF8" stroke="#E2DDD2" stroke-width="1.5"/>

  <!-- 左侧密封线 PII 自动遮盖脱敏 -->
  <rect x="28" y="34" width="66" height="1206" rx="4" fill="#17181A"/>
  <text x="61" y="620" text-anchor="middle" font-family="Consolas, monospace" font-size="13" fill="#E8EEF6" transform="rotate(-90, 61, 620)">[PII REDACTED · 密封线姓名与准考证号已自动遮盖]</text>

  <!-- 页眉标题与姓名学号 PII 精准脱敏遮盖 -->
  <text x="515" y="74" text-anchor="middle" font-family="SimSun, serif" font-size="24" font-weight="bold" fill="#14181F">2026 届高三数学阶段性诊断测试（一）</text>
  <rect x="116" y="92" width="480" height="28" rx="4" fill="#17181A"/>
  <text x="356" y="110" text-anchor="middle" font-family="Consolas, monospace" font-size="12.5" fill="#F2F5FA">[PII REDACTED · 页眉姓名 / 学号 / 考场已脱敏]</text>
  <text x="614" y="111" font-family="Microsoft YaHei, sans-serif" font-size="14" fill="#3B4250">满分：150分　OpenCV 光照归一已校准</text>
  <line x1="116" y1="130" x2="914" y2="130" stroke="#1F2937" stroke-width="1.8"/>

  <!-- 印章已被标注过滤 -->
  <g transform="translate(838, 84)" opacity="0.32">
    <circle cx="0" cy="0" r="32" fill="none" stroke="#94A0B0" stroke-width="1.6" stroke-dasharray="4 3"/>
    <text x="0" y="4" text-anchor="middle" font-family="Consolas, monospace" font-size="9.5" fill="#64748B">STAMP FILTERED</text>
  </g>

  <!-- X 轴投影双栏分割线标注 -->
  <line x1="514" y1="146" x2="514" y2="1220" stroke="#1D3B63" stroke-width="1.2" stroke-dasharray="6 5" opacity="0.55"/>
  <rect x="466" y="138" width="96" height="20" rx="10" fill="#EAF0F7" stroke="#B7CAE0"/>
  <text x="514" y="152" text-anchor="middle" font-family="Consolas, monospace" font-size="10.5" fill="#1D3B63">DOUBLE COLUMN</text>

  <!-- 左栏 Q1 -->
  <text x="126" y="176" font-family="Microsoft YaHei, sans-serif" font-size="15" font-weight="bold" fill="#14181F">一、选择题（每题 5 分）</text>
  <text x="126" y="210" font-family="SimSun, serif" font-size="15" fill="#14181F">1. 已知集合 A = {x | x² - 3x - 4 ≤ 0}，B = {x | ln x &lt; 1}，</text>
  <text x="144" y="236" font-family="SimSun, serif" font-size="15" fill="#14181F">则 A ∩ B = (　　)</text>
  <text x="144" y="268" font-family="SimSun, serif" font-size="14" fill="#232934">A. [-1, e)　　B. (0, e)　　C. (0, 4]　　D. [-1, 4]</text>
  <text x="275" y="236" font-family="Comic Sans MS, cursive" font-size="18" fill="#1B4D8C" font-weight="bold">B</text>
  <path d="M 432 214 L 448 234 L 484 192" fill="none" stroke="#1B7A58" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>
  <text x="454" y="256" font-family="Consolas, monospace" font-size="15" fill="#1B7A58">+5</text>

  <!-- 左栏 Q2 -->
  <text x="126" y="346" font-family="SimSun, serif" font-size="15" fill="#14181F">2. 函数 f(x) = (x² - 2x)eˣ 的极小值点为 (　　)</text>
  <text x="144" y="382" font-family="SimSun, serif" font-size="14" fill="#232934">A. x = -√2　　B. x = 0　　C. x = √2　　D. x = 2</text>
  <text x="144" y="424" font-family="Comic Sans MS, cursive" font-size="14" fill="#1B4D8C">解：f'(x) = (2x-2)eˣ = 0 =&gt; x = 1 ? 选 B</text>
  <path d="M 436 356 L 478 398 M 478 356 L 436 398" fill="none" stroke="#B42318" stroke-width="4" stroke-linecap="round"/>
  <text x="444" y="424" font-family="Consolas, monospace" font-size="15" fill="#B42318">0/5</text>

  <!-- 左栏 Q3 -->
  <text x="126" y="534" font-family="Microsoft YaHei, sans-serif" font-size="15" font-weight="bold" fill="#14181F">二、填空题（每题 5 分）</text>
  <text x="126" y="570" font-family="SimSun, serif" font-size="15" fill="#14181F">3. 已知等比数列 {aₙ} 的前 n 项和为 Sₙ，</text>
  <text x="144" y="596" font-family="SimSun, serif" font-size="15" fill="#14181F">若 S₃ = 7，S₆ = 63，则公比 q = ________。</text>
  <text x="352" y="594" font-family="Comic Sans MS, cursive" font-size="17" fill="#1B4D8C">3</text>
  <text x="144" y="638" font-family="Comic Sans MS, cursive" font-size="13.5" fill="#1B4D8C">草稿：S₆/S₃ = 1 + q³ = 9 =&gt; q³ = 8 =&gt; q = 3</text>
  <path d="M 438 566 L 476 604 M 476 566 L 438 604" fill="none" stroke="#B42318" stroke-width="3.8" stroke-linecap="round"/>

  <!-- 左栏 Q4 -->
  <text x="126" y="756" font-family="SimSun, serif" font-size="15" fill="#14181F">4. 已知 sin(α + π/6) = 3/5，α ∈ (0, π/2)，</text>
  <text x="144" y="782" font-family="SimSun, serif" font-size="15" fill="#14181F">求 cos(α - π/3) 与 sin 2α 的值。</text>
  <text x="144" y="828" font-family="Comic Sans MS, cursive" font-size="13.5" fill="#1B4D8C">解：cos(α-π/3) = sin(α+π/6) = 3/5</text>
  <text x="144" y="858" font-family="Comic Sans MS, cursive" font-size="13.5" fill="#1B4D8C">cos(α+π/6) = 4/5，直接算 sin 2α = 24/25</text>
  <path d="M 434 794 L 448 812 L 478 774 M 450 784 L 468 806" fill="none" stroke="#B54708" stroke-width="3.5" stroke-linecap="round"/>
  <text x="438" y="838" font-family="Consolas, monospace" font-size="15" fill="#B54708">6/10</text>

  <!-- 右栏 Q5 -->
  <text x="536" y="176" font-family="Microsoft YaHei, sans-serif" font-size="15" font-weight="bold" fill="#14181F">三、解答题（共 32 分）</text>
  <text x="536" y="212" font-family="SimSun, serif" font-size="15" fill="#14181F">5.（15分）已知函数 f(x) = a·ln x - x² + x。</text>
  <text x="554" y="240" font-family="SimSun, serif" font-size="14.5" fill="#14181F">(1) 当 a = 2 时，求曲线 y = f(x) 在 x = 1 处切线；</text>
  <text x="554" y="268" font-family="SimSun, serif" font-size="14.5" fill="#14181F">(2) 若 f(x) 在 (0, +∞) 上有两个极值点 x₁, x₂，</text>
  <text x="576" y="294" font-family="SimSun, serif" font-size="14.5" fill="#14181F">求实数 a 的取值范围。</text>
  <text x="554" y="346" font-family="Comic Sans MS, cursive" font-size="13.5" fill="#1B4D8C">解：(1) f'(x) = 2/x - 2x + 1，f'(1) = 1，f(1) = 0，y = x - 1</text>
  <text x="554" y="410" font-family="Comic Sans MS, cursive" font-size="13.5" fill="#1B4D8C">(2) f'(x) = (a - 2x² + x)/x = 0 =&gt; Δ = 1 + 8a &gt; 0 =&gt; a &gt; -1/8</text>
  <path d="M 848 396 L 886 434 M 886 396 L 848 434" fill="none" stroke="#B42318" stroke-width="4" stroke-linecap="round"/>
  <text x="844" y="464" font-family="Consolas, monospace" font-size="15" fill="#B42318">5/15</text>

  <!-- 右栏 Q6 -->
  <text x="536" y="616" font-family="SimSun, serif" font-size="15" fill="#14181F">6.（17分）已知椭圆 C: x²/4 + y²/3 = 1，右焦点 F，</text>
  <text x="554" y="644" font-family="SimSun, serif" font-size="14.5" fill="#14181F">过 F 的直线 l 交 C 于 A, B 两点，求 |AB| 最小值。</text>
  <text x="554" y="694" font-family="Comic Sans MS, cursive" font-size="13.5" fill="#1B4D8C">解：c = 1，F(1,0)，设 l: y = k(x-1)</text>
  <text x="554" y="724" font-family="Comic Sans MS, cursive" font-size="13.5" fill="#1B4D8C">联立得 (3+4k²)x² - 8k²x + 4k² - 12 = 0</text>
  <text x="554" y="754" font-family="Comic Sans MS, cursive" font-size="13.5" fill="#1B4D8C">|AB| = 12(1+k²)/(3+4k²)，当 k=0 时最小为 4</text>
  <path d="M 848 686 L 886 724 M 886 686 L 848 724" fill="none" stroke="#B42318" stroke-width="3.8" stroke-linecap="round"/>
  <text x="844" y="754" font-family="Consolas, monospace" font-size="15" fill="#B42318">7/17</text>
</svg>
`)

interface SubjectPaperSpec {
  title: string
  meta: string
  seal: string
  sectionTitle: string
  q1: { stem: string; sub: string; ans: string; score: string }
  q2: { stem: string; sub: string; ans: string; score: string }
  q3: { stem: string; sub: string; ans: string; score: string }
}

const SUBJECT_PAPER_SPECS: Record<string, SubjectPaperSpec> = {
  cs_408: {
    title: '2026 全国硕士研究生招生考试 · 计算机专业基础 (408)',
    meta: '满分：150分　科目：数据结构 / 组成原理 / 操作系统 / 计算机网络',
    seal: '学院：计算机学院　姓名：林思远　准考证号：102486408019',
    sectionTitle: '一、综合应用与核心概念诊断题（共 3 题，每题 6 分）',
    q1: {
      stem: '1. 简述请求分页虚拟内存页表项中的有效位（存在位）与访问位分别起什么作用？',
      sub: '考点：CS408-OS-011 虚拟内存 · 页表与缺页异常',
      ans: '答：有效位标识逻辑页是否映射有效，访问位用于页面置换参考。',
      score: '0/6'
    },
    q2: {
      stem: '2. 说明小根堆（最小堆）执行一次元素插入与删除堆顶操作的时间复杂度。',
      sub: '考点：CS408-DS-012 堆与优先队列 · 完全二叉树调整',
      ans: '答：插入沿父节点上滤、删除堆顶沿子节点下滤，均为 O(log n)。',
      score: '+6'
    },
    q3: {
      stem: '3. 阐述 TCP 协议通过哪些机制保障端到端字节流的可靠传输？',
      sub: '考点：CS408-NET-012 TCP 可靠传输 · 确认与重传机制',
      ans: '答：依靠三次握手建立连接与滑动窗口控制发送速率（漏答序列号与超时重传）。',
      score: '3/6'
    }
  },
  physics_high: {
    title: '2026 届高三物理力学与电磁学阶段性诊断测试',
    meta: '满分：100分　时间：75分钟　范围：牛顿运动定律 / 圆周运动 / 电磁感应',
    seal: '班级：高三(3)班　姓名：周明轩　准考证号：20260314027',
    sectionTitle: '一、力学与电磁综合诊断题（共 3 题，每题 6 分）',
    q1: {
      stem: '1. 质量为 m 的物块沿倾角 θ 的粗糙斜面匀加速下滑，求物块的加速度 a。',
      sub: '考点：PHY-H-MECH-001 牛顿第二定律 · 斜面正交分解',
      ans: '解：a = g sinθ（漏列滑动摩擦力 f = μmg cosθ，合外力漏项）。',
      score: '0/6'
    },
    q2: {
      stem: '2. 轻绳拴小球在竖直平面内做半径为 R 的圆周运动，求通过最高点的最小临界速度。',
      sub: '考点：PHY-H-MECH-002 竖直面圆周运动 · 临界条件',
      ans: '解：最高点绳拉力 T = 0 时重力提供向心力 mg = mv²/R，得 v = √(gR)。',
      score: '+6'
    },
    q3: {
      stem: '3. 导体棒以速度 v 垂直切割匀强磁场 B 中的导轨，写出感应电动势并分析安培力方向。',
      sub: '考点：PHY-H-ELEC-001 电磁感应 · 法拉第定律与楞次定律',
      ans: '解：由法拉第定律 E = BLv，安培力阻碍相对运动（漏算回路总电阻电流）。',
      score: '3/6'
    }
  },
  math_junior: {
    title: '2026 届九年级数学综合诊断测试',
    meta: '满分：120分　时间：100分钟　范围：二次函数 / 相似三角形 / 圆',
    seal: '班级：初三(2)班　姓名：许清扬　学号：2026090218',
    sectionTitle: '一、核心诊断题（共 3 题，每题 6 分）',
    q1: {
      stem: '1. 已知二次函数 y = x² - 4x + 3，求其顶点坐标与对称轴方程。',
      sub: '考点：初中数学 · 二次函数配方与图象性质',
      ans: '解：配方得 y = (x - 2)² + 1（常数项符号计算错误）。',
      score: '0/6'
    },
    q2: {
      stem: '2. 在 △ABC 中，DE ∥ BC 且 AD : DB = 1 : 2，求 △ADE 与 △ABC 的面积比。',
      sub: '考点：初中数学 · 相似三角形面积比等于相似比平方',
      ans: '解：相似比 k = 1/3，故面积比为 k² = 1 : 9。',
      score: '+6'
    },
    q3: {
      stem: '3. 如图，AB 为 ⊙O 直径，点 C 在圆上，∠BAC = 35°，求 ∠ABC 的度数。',
      sub: '考点：初中数学 · 圆周角定理推论',
      ans: '解：直径所对圆周角为 90°，故 ∠ABC = 55°（推理步骤简略）。',
      score: '4/6'
    }
  },
  chemistry_high: {
    title: '2026 届高三化学核心反应原理阶段测试',
    meta: '满分：100分　范围：化学平衡 / 氧化还原 / 电解质溶液',
    seal: '班级：高三(5)班　姓名：林知微　学号：2026051109',
    sectionTitle: '一、反应原理诊断题（共 3 题，每题 6 分）',
    q1: {
      stem: '1. 恒容密闭容器中 N₂ + 3H₂ ⇌ 2NH₃ (ΔH < 0)，升高温度平衡如何移动？',
      sub: '考点：高中化学 · 勒夏特列原理与平衡常数 K',
      ans: '答：正反应放热，升温使反应速率加快且正向移动（混淆速率与平衡方向）。',
      score: '0/6'
    },
    q2: {
      stem: '2. 写出酸性 KMnO₄ 溶液氧化 Fe²⁺ 的离子方程式并配平。',
      sub: '考点：高中化学 · 氧化还原得失电子守恒',
      ans: '答：MnO₄⁻ + 5Fe²⁺ + 8H⁺ = Mn²⁺ + 5Fe³⁺ + 4H₂O。',
      score: '+6'
    },
    q3: {
      stem: '3. 比较同浓度 Na₂CO₃ 与 NaHCO₃ 溶液的 pH 大小并解释原因。',
      sub: '考点：高中化学 · 盐类水解与多步电离常数的关系',
      ans: '答：Na₂CO₃ 碱性更强，因 CO₃²⁻ 水解程度大于 HCO₃⁻（未写电荷守恒）。',
      score: '3/6'
    }
  },
  english_high: {
    title: '2026 届高三英语语法与阅读理解诊断测试',
    meta: '满分：150分　范围：定语从句 / 非谓语动词 / 语篇逻辑推断',
    seal: '班级：高三(6)班　姓名：陈思语　学号：2026060812',
    sectionTitle: 'Section I. Grammar & Discourse Diagnosis',
    q1: {
      stem: '1. The research lab, ____ equipment was upgraded last month, won the grant.',
      sub: 'Point: Non-restrictive attributive clause (whose vs. which)',
      ans: 'Answer: which (missed possessive relation between lab and equipment).',
      score: '0/6'
    },
    q2: {
      stem: '2. ____ (compare) with traditional methods, the new index cuts latency by 90%.',
      sub: 'Point: Past participle as adverbial modifier',
      ans: 'Answer: Compared (passive voice matches subject "the new index").',
      score: '+6'
    },
    q3: {
      stem: '3. Infer the author’s attitude toward lightweight edge deployment in Para. 3.',
      sub: 'Point: Reading inference & hedging expressions',
      ans: 'Answer: Pragmatically supportive (missed counter-argument nuance).',
      score: '4/6'
    }
  },
  chinese_high: {
    title: '2026 届高三语文现代文与古诗文诊断测试',
    meta: '满分：150分　范围：论述类文本论证 / 文言实词 / 诗歌鉴赏',
    seal: '班级：高三(1)班　姓名：苏闻远　学号：2026011904',
    sectionTitle: '一、文本理解与鉴赏诊断题（共 3 题，每题 6 分）',
    q1: {
      stem: '1. 分析材料二第三段采用对比论证与举例论证的表达效果。',
      sub: '考点：高中语文 · 论证方法与行文逻辑',
      ans: '答：语言生动形象，增强说服力（未紧扣论点具体展开分析）。',
      score: '2/6'
    },
    q2: {
      stem: '2. 解释文言句「师者，所以传道受业解惑也」中「所以」的古今异义。',
      sub: '考点：高中语文 · 文言固定结构与古今异义',
      ans: '答：古义表「用来……的 / 凭借……的」，今义表因果连词。',
      score: '+6'
    },
    q3: {
      stem: '3. 赏析「落木千山天远大，澄江一道月分明」的意境营造与炼字之妙。',
      sub: '考点：高中语文 · 古典诗歌景情关系与炼字',
      ans: '答：写秋江澄澈开阔之景，抒发旷达情怀（漏析「远大」「分明」对仗）。',
      score: '4/6'
    }
  }
}

function escapeXml(text: string): string {
  return text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
}

function buildSubjectSvgs(spec: SubjectPaperSpec): { raw: string; processed: string } {
  const title = escapeXml(spec.title)
  const meta = escapeXml(spec.meta)
  const seal = escapeXml(spec.seal)
  const sec = escapeXml(spec.sectionTitle)

  const renderQuestions = (processed: boolean) => `
  <text x="128" y="180" font-family="Microsoft YaHei, sans-serif" font-size="16" font-weight="bold" fill="${processed ? '#14181F' : '#1F1D19'}">${sec}</text>

  <!-- Q1 (aligned around y=0.14..0.34 -> 195..430) -->
  <text x="128" y="230" font-family="SimSun, serif" font-size="16" font-weight="bold" fill="${processed ? '#14181F' : '#22201C'}">${escapeXml(spec.q1.stem)}</text>
  <text x="148" y="262" font-family="Microsoft YaHei, sans-serif" font-size="13.5" fill="#525B6B">${escapeXml(spec.q1.sub)}</text>
  <text x="148" y="308" font-family="Comic Sans MS, Microsoft YaHei, sans-serif" font-size="14.5" fill="${processed ? '#1B4D8C' : '#254C8A'}">${escapeXml(spec.q1.ans)}</text>
  <path d="M 832 254 L 872 294 M 872 254 L 832 294" fill="none" stroke="${processed ? '#B42318' : '#CC2B22'}" stroke-width="4" stroke-linecap="round"/>
  <text x="836" y="324" font-family="Consolas, monospace" font-size="16" fill="${processed ? '#B42318' : '#CC2B22'}">${escapeXml(spec.q1.score)}</text>
  <line x1="128" y1="368" x2="896" y2="368" stroke="#D8D2C5" stroke-width="1" stroke-dasharray="4 4"/>

  <!-- Q2 (aligned around y=0.35..0.54 -> 445..690) -->
  <text x="128" y="476" font-family="SimSun, serif" font-size="16" font-weight="bold" fill="${processed ? '#14181F' : '#22201C'}">${escapeXml(spec.q2.stem)}</text>
  <text x="148" y="508" font-family="Microsoft YaHei, sans-serif" font-size="13.5" fill="#525B6B">${escapeXml(spec.q2.sub)}</text>
  <text x="148" y="556" font-family="Comic Sans MS, Microsoft YaHei, sans-serif" font-size="14.5" fill="${processed ? '#1B4D8C' : '#254C8A'}">${escapeXml(spec.q2.ans)}</text>
  <path d="M 824 516 L 844 538 L 884 490" fill="none" stroke="${processed ? '#1B7A58' : '#CC2B22'}" stroke-width="4.2" stroke-linecap="round" stroke-linejoin="round"/>
  <text x="844" y="566" font-family="Consolas, monospace" font-size="16" fill="${processed ? '#1B7A58' : '#CC2B22'}">${escapeXml(spec.q2.score)}</text>
  <line x1="128" y1="628" x2="896" y2="628" stroke="#D8D2C5" stroke-width="1" stroke-dasharray="4 4"/>

  <!-- Q3 (aligned around y=0.56..0.76 -> 715..970) -->
  <text x="128" y="756" font-family="SimSun, serif" font-size="16" font-weight="bold" fill="${processed ? '#14181F' : '#22201C'}">${escapeXml(spec.q3.stem)}</text>
  <text x="148" y="788" font-family="Microsoft YaHei, sans-serif" font-size="13.5" fill="#525B6B">${escapeXml(spec.q3.sub)}</text>
  <text x="148" y="836" font-family="Comic Sans MS, Microsoft YaHei, sans-serif" font-size="14.5" fill="${processed ? '#1B4D8C' : '#254C8A'}">${escapeXml(spec.q3.ans)}</text>
  <path d="M 826 798 L 842 818 L 878 776 M 844 788 L 866 812" fill="none" stroke="${processed ? '#B54708' : '#CC2B22'}" stroke-width="3.8" stroke-linecap="round"/>
  <text x="838" y="848" font-family="Consolas, monospace" font-size="16" fill="${processed ? '#B54708' : '#CC2B22'}">${escapeXml(spec.q3.score)}</text>
  `

  const raw = toSvgDataUrl(`
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 1280" width="960" height="1280">
  <defs>
    <linearGradient id="paperBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#ECE7DA"/>
      <stop offset="55%" stop-color="#E5DEC9"/>
      <stop offset="100%" stop-color="#DCD4BE"/>
    </linearGradient>
    <linearGradient id="shadowShade" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="rgba(45,38,26,0.16)"/>
      <stop offset="16%" stop-color="rgba(45,38,26,0)"/>
      <stop offset="88%" stop-color="rgba(45,38,26,0)"/>
      <stop offset="100%" stop-color="rgba(45,38,26,0.12)"/>
    </linearGradient>
  </defs>
  <rect width="960" height="1280" fill="#B9B2A2"/>
  <g transform="translate(18, 12) rotate(-1.35, 480, 640)">
    <rect x="24" y="20" width="912" height="1240" rx="4" fill="url(#paperBg)" stroke="#ABA28E" stroke-width="2"/>
    <rect x="24" y="20" width="912" height="1240" fill="url(#shadowShade)"/>
    <line x1="94" y1="30" x2="94" y2="1245" stroke="#5A5346" stroke-width="1.4" stroke-dasharray="8 6"/>
    <text x="58" y="340" font-family="SimSun, serif" font-size="16" fill="#3B352A" transform="rotate(-90, 58, 340)">密　封　线　内　不　要　答　题</text>
    <text x="64" y="740" font-family="Microsoft YaHei, sans-serif" font-size="14" fill="#2A2620" transform="rotate(-90, 64, 740)">${seal}</text>
    <text x="515" y="76" text-anchor="middle" font-family="SimSun, serif" font-size="22" font-weight="bold" fill="#22201C">${title}</text>
    <text x="128" y="114" font-family="Microsoft YaHei, sans-serif" font-size="13.5" fill="#3A352C">${meta}</text>
    <line x1="118" y1="130" x2="906" y2="130" stroke="#3B352A" stroke-width="1.8"/>
    <g transform="translate(838, 84)" opacity="0.72">
      <circle cx="0" cy="0" r="32" fill="none" stroke="#C83428" stroke-width="2.4"/>
      <text x="0" y="4" text-anchor="middle" font-family="SimSun, serif" font-size="10.5" fill="#C83428" font-weight="bold">教务处印</text>
    </g>
    ${renderQuestions(false)}
  </g>
</svg>
  `)

  const processed = toSvgDataUrl(`
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 1280" width="960" height="1280">
  <rect width="960" height="1280" fill="#FFFFFF"/>
  <rect x="16" y="16" width="928" height="1248" fill="#FCFBF8" stroke="#E2DDD2" stroke-width="1.5"/>
  <rect x="28" y="34" width="66" height="1206" rx="4" fill="#17181A"/>
  <text x="61" y="620" text-anchor="middle" font-family="Consolas, monospace" font-size="13" fill="#E8EEF6" transform="rotate(-90, 61, 620)">[PII REDACTED · 密封线姓名与准考证号已自动遮盖]</text>
  <text x="515" y="74" text-anchor="middle" font-family="SimSun, serif" font-size="22" font-weight="bold" fill="#14181F">${title}</text>
  <rect x="116" y="92" width="440" height="28" rx="4" fill="#17181A"/>
  <text x="336" y="110" text-anchor="middle" font-family="Consolas, monospace" font-size="12" fill="#F2F5FA">[PII REDACTED · 页眉姓名 / 学号 / 考场已脱敏]</text>
  <text x="572" y="111" font-family="Microsoft YaHei, sans-serif" font-size="13" fill="#3B4250">OpenCV 透视矫正 + 光照归一已完成</text>
  <line x1="116" y1="130" x2="914" y2="130" stroke="#1F2937" stroke-width="1.8"/>
  <g transform="translate(848, 84)" opacity="0.32">
    <circle cx="0" cy="0" r="30" fill="none" stroke="#94A0B0" stroke-width="1.6" stroke-dasharray="4 3"/>
    <text x="0" y="4" text-anchor="middle" font-family="Consolas, monospace" font-size="9" fill="#64748B">STAMP FILTERED</text>
  </g>
  ${renderQuestions(true)}
</svg>
  `)

  return { raw, processed }
}

const SUBJECT_SVG_CACHE: Record<string, { raw: string; processed: string }> = {
  math_high: { raw: DEMO_PAPER_RAW_SVG, processed: DEMO_PAPER_PROCESSED_SVG }
}

export function getDemoPaperSvgs(subject?: string): { raw: string; processed: string } {
  const key = subject && subject.trim() ? subject.trim() : 'math_high'
  if (SUBJECT_SVG_CACHE[key]) return SUBJECT_SVG_CACHE[key]
  const spec = SUBJECT_PAPER_SPECS[key]
  if (!spec) return SUBJECT_SVG_CACHE.math_high
  const generated = buildSubjectSvgs(spec)
  SUBJECT_SVG_CACHE[key] = generated
  return generated
}
