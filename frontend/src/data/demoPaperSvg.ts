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
    <text x="64" y="690" font-family="Microsoft YaHei, sans-serif" font-size="14" fill="#2A2620" transform="rotate(-90, 64, 690)">班级：高三(7)班　姓名：陈明远　准考证号：20260718042</text>

    <!-- 页眉标题与个人隐私信息 -->
    <text x="515" y="76" text-anchor="middle" font-family="SimSun, serif" font-size="24" font-weight="bold" fill="#22201C">2026 届高三数学阶段性诊断测试（一）</text>
    <text x="128" y="114" font-family="Microsoft YaHei, sans-serif" font-size="14" fill="#3A352C">姓名：陈明远　　学号：20250318　　考场：第04考场　　满分：150分</text>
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
  <rect x="28" y="34" width="66" height="1206" rx="4" fill="#182230"/>
  <text x="61" y="620" text-anchor="middle" font-family="Consolas, monospace" font-size="13" fill="#E8EEF6" transform="rotate(-90, 61, 620)">[PII REDACTED · 密封线姓名与准考证号已自动遮盖]</text>

  <!-- 页眉标题与姓名学号 PII 精准脱敏遮盖 -->
  <text x="515" y="74" text-anchor="middle" font-family="SimSun, serif" font-size="24" font-weight="bold" fill="#14181F">2026 届高三数学阶段性诊断测试（一）</text>
  <rect x="116" y="92" width="480" height="28" rx="4" fill="#182230"/>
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
  <path d="M 436 356 L 478 398 M 478 356 L 436 398" fill="none" stroke="#C63B2B" stroke-width="4" stroke-linecap="round"/>
  <text x="444" y="424" font-family="Consolas, monospace" font-size="15" fill="#C63B2B">0/5</text>

  <!-- 左栏 Q3 -->
  <text x="126" y="534" font-family="Microsoft YaHei, sans-serif" font-size="15" font-weight="bold" fill="#14181F">二、填空题（每题 5 分）</text>
  <text x="126" y="570" font-family="SimSun, serif" font-size="15" fill="#14181F">3. 已知等比数列 {aₙ} 的前 n 项和为 Sₙ，</text>
  <text x="144" y="596" font-family="SimSun, serif" font-size="15" fill="#14181F">若 S₃ = 7，S₆ = 63，则公比 q = ________。</text>
  <text x="352" y="594" font-family="Comic Sans MS, cursive" font-size="17" fill="#1B4D8C">3</text>
  <text x="144" y="638" font-family="Comic Sans MS, cursive" font-size="13.5" fill="#1B4D8C">草稿：S₆/S₃ = 1 + q³ = 9 =&gt; q³ = 8 =&gt; q = 3</text>
  <path d="M 438 566 L 476 604 M 476 566 L 438 604" fill="none" stroke="#C63B2B" stroke-width="3.8" stroke-linecap="round"/>

  <!-- 左栏 Q4 -->
  <text x="126" y="756" font-family="SimSun, serif" font-size="15" fill="#14181F">4. 已知 sin(α + π/6) = 3/5，α ∈ (0, π/2)，</text>
  <text x="144" y="782" font-family="SimSun, serif" font-size="15" fill="#14181F">求 cos(α - π/3) 与 sin 2α 的值。</text>
  <text x="144" y="828" font-family="Comic Sans MS, cursive" font-size="13.5" fill="#1B4D8C">解：cos(α-π/3) = sin(α+π/6) = 3/5</text>
  <text x="144" y="858" font-family="Comic Sans MS, cursive" font-size="13.5" fill="#1B4D8C">cos(α+π/6) = 4/5，直接算 sin 2α = 24/25</text>
  <path d="M 434 794 L 448 812 L 478 774 M 450 784 L 468 806" fill="none" stroke="#B26A0E" stroke-width="3.5" stroke-linecap="round"/>
  <text x="438" y="838" font-family="Consolas, monospace" font-size="15" fill="#B26A0E">6/10</text>

  <!-- 右栏 Q5 -->
  <text x="536" y="176" font-family="Microsoft YaHei, sans-serif" font-size="15" font-weight="bold" fill="#14181F">三、解答题（共 32 分）</text>
  <text x="536" y="212" font-family="SimSun, serif" font-size="15" fill="#14181F">5.（15分）已知函数 f(x) = a·ln x - x² + x。</text>
  <text x="554" y="240" font-family="SimSun, serif" font-size="14.5" fill="#14181F">(1) 当 a = 2 时，求曲线 y = f(x) 在 x = 1 处切线；</text>
  <text x="554" y="268" font-family="SimSun, serif" font-size="14.5" fill="#14181F">(2) 若 f(x) 在 (0, +∞) 上有两个极值点 x₁, x₂，</text>
  <text x="576" y="294" font-family="SimSun, serif" font-size="14.5" fill="#14181F">求实数 a 的取值范围。</text>
  <text x="554" y="346" font-family="Comic Sans MS, cursive" font-size="13.5" fill="#1B4D8C">解：(1) f'(x) = 2/x - 2x + 1，f'(1) = 1，f(1) = 0，y = x - 1</text>
  <text x="554" y="410" font-family="Comic Sans MS, cursive" font-size="13.5" fill="#1B4D8C">(2) f'(x) = (a - 2x² + x)/x = 0 =&gt; Δ = 1 + 8a &gt; 0 =&gt; a &gt; -1/8</text>
  <path d="M 848 396 L 886 434 M 886 396 L 848 434" fill="none" stroke="#C63B2B" stroke-width="4" stroke-linecap="round"/>
  <text x="844" y="464" font-family="Consolas, monospace" font-size="15" fill="#C63B2B">5/15</text>

  <!-- 右栏 Q6 -->
  <text x="536" y="616" font-family="SimSun, serif" font-size="15" fill="#14181F">6.（17分）已知椭圆 C: x²/4 + y²/3 = 1，右焦点 F，</text>
  <text x="554" y="644" font-family="SimSun, serif" font-size="14.5" fill="#14181F">过 F 的直线 l 交 C 于 A, B 两点，求 |AB| 最小值。</text>
  <text x="554" y="694" font-family="Comic Sans MS, cursive" font-size="13.5" fill="#1B4D8C">解：c = 1，F(1,0)，设 l: y = k(x-1)</text>
  <text x="554" y="724" font-family="Comic Sans MS, cursive" font-size="13.5" fill="#1B4D8C">联立得 (3+4k²)x² - 8k²x + 4k² - 12 = 0</text>
  <text x="554" y="754" font-family="Comic Sans MS, cursive" font-size="13.5" fill="#1B4D8C">|AB| = 12(1+k²)/(3+4k²)，当 k=0 时最小为 4</text>
  <path d="M 848 686 L 886 724 M 886 686 L 848 724" fill="none" stroke="#C63B2B" stroke-width="3.8" stroke-linecap="round"/>
  <text x="844" y="754" font-family="Consolas, monospace" font-size="15" fill="#C63B2B">7/17</text>
</svg>
`)
