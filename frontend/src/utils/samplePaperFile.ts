/**
 * 生成一张合法的 1 页 PNG 合成高中数学试卷 File（带真实 \x89PNG 魔数、页眉学生信息区、
 * 双栏题干与红笔批改标记），使「一键载入演示卷」在离线模式和实时后端 Magic-Byte / ImageIO / OpenCV
 * 全链路均可通过真实上传校验。
 */
export async function buildDemoMathPaperFile(): Promise<File> {
  const fileName = '2026届高三数学阶段性诊断测试（一）.png'
  if (typeof document !== 'undefined') {
    const canvas = document.createElement('canvas')
    canvas.width = 900
    canvas.height = 1200
    const ctx = canvas.getContext('2d')
    if (ctx) {
      ctx.fillStyle = '#FFFFFF'
      ctx.fillRect(0, 0, 900, 1200)

      // 顶部页眉姓名区（供后端 OpenCV PII 脱敏展示）
      ctx.fillStyle = '#182230'
      ctx.font = 'bold 24px sans-serif'
      ctx.fillText('2026届高三数学阶段性诊断测试（一）', 220, 56)
      ctx.font = '15px sans-serif'
      ctx.fillStyle = '#475467'
      ctx.fillText('姓名：陈明远    考号：20260718    班级：高三(7)班', 240, 90)
      ctx.strokeStyle = '#94A0B0'
      ctx.beginPath()
      ctx.moveTo(60, 112)
      ctx.lineTo(840, 112)
      ctx.stroke()

      // 中缝双栏分隔线
      ctx.strokeStyle = '#D3CCC0'
      ctx.setLineDash([6, 6])
      ctx.beginPath()
      ctx.moveTo(450, 130)
      ctx.lineTo(450, 1140)
      ctx.stroke()
      ctx.setLineDash([])

      // 左栏题目
      ctx.fillStyle = '#182230'
      ctx.font = '17px sans-serif'
      ctx.fillText('1. 已知函数 f(x) = x ln x - ax，讨论单调性。', 70, 180)
      ctx.fillText('解：f\'(x) = ln x + 1 - a，令 f\'(x) = 0...', 70, 225)
      ctx.fillText('2. 设等比数列 {a_n} 满足 a_1 + a_3 = 10。', 70, 420)
      ctx.fillText('解：q^2 = 4 => q = 2 (漏讨论 q = -2)', 70, 465)

      // 右栏题目
      ctx.fillText('3. 已知椭圆 x^2/4 + y^2/3 = 1，求弦长。', 480, 180)
      ctx.fillText('解：联立直线 y = kx + 1 得判别式...', 480, 225)
      ctx.fillText('4. 已知三角函数 f(x) = sin(2x + pi/3)。', 480, 420)
      ctx.fillText('解：最小正周期 T = pi。', 480, 465)

      // 模拟教师红笔批改标记（供双区 HSV 红笔检测识别）
      ctx.strokeStyle = '#D62828'
      ctx.lineWidth = 4
      // Q1 错号
      ctx.beginPath()
      ctx.moveTo(350, 165)
      ctx.lineTo(395, 210)
      ctx.moveTo(395, 165)
      ctx.lineTo(350, 210)
      ctx.stroke()
      // Q2 半对
      ctx.beginPath()
      ctx.moveTo(350, 415)
      ctx.lineTo(372, 442)
      ctx.lineTo(410, 395)
      ctx.moveTo(378, 418)
      ctx.lineTo(405, 430)
      ctx.stroke()
      // Q4 对号
      ctx.beginPath()
      ctx.moveTo(770, 415)
      ctx.lineTo(790, 440)
      ctx.lineTo(830, 395)
      ctx.stroke()

      const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, 'image/png'))
      if (blob) {
        return new File([blob], fileName, { type: 'image/png' })
      }
    }
  }
  // 无 Canvas 环境兜底：最小合法 1x1 PNG 魔数头
  const minimalPng = new Uint8Array([
    0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a, 0x00, 0x00, 0x00, 0x0d, 0x49, 0x48, 0x44, 0x52,
    0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00, 0x01, 0x08, 0x02, 0x00, 0x00, 0x00, 0x90, 0x77, 0x53,
    0xde, 0x00, 0x00, 0x00, 0x0c, 0x49, 0x44, 0x41, 0x54, 0x08, 0xd7, 0x63, 0xf8, 0xff, 0xff, 0x3f,
    0x00, 0x05, 0xfe, 0x02, 0xfe, 0xdc, 0xcc, 0x59, 0xe7, 0x00, 0x00, 0x00, 0x00, 0x49, 0x45, 0x4e,
    0x44, 0xae, 0x42, 0x60, 0x82
  ])
  return new File([minimalPng], fileName, { type: 'image/png' })
}
