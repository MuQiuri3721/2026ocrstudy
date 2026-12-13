import echarts, { type EChartsType } from './echarts'

/**
 * 纸墨图表基准色。
 * 所有图表只允许从这里取色，避免每个图自己写一套 Hex 导致「同一个产品四种灰」。
 */
export const CHART_INK = {
  ink: '#17181A',
  inkSoft: '#4A4A4C',
  muted: '#6E6D68',
  subtle: '#A3A29C',
  hairline: '#EAE8E1',
  axis: '#DDDBD4',
  fog: '#C9C7BF',
  vermilion: '#B42318',
  amber: '#B54708',
  jade: '#067647'
} as const

const axisBase = {
  axisTick: { show: false },
  axisLabel: { color: CHART_INK.subtle, fontSize: 10, margin: 10 },
  nameTextStyle: { color: CHART_INK.muted, fontSize: 11 }
}

/**
 * 注册为 ECharts 主题，而不是在每个 setOption 里重复写样式：
 * 坐标轴、网格线、图例、tooltip 一次定好，新增图表自动继承。
 */
const paperTheme = {
  color: [
    CHART_INK.ink,
    CHART_INK.vermilion,
    '#7A7A7E',
    CHART_INK.jade,
    CHART_INK.amber,
    CHART_INK.fog
  ],
  backgroundColor: 'transparent',
  textStyle: { color: CHART_INK.inkSoft, fontFamily: 'inherit' },
  animationDuration: 700,
  animationEasing: 'cubicOut',
  animationDurationUpdate: 460,
  animationEasingUpdate: 'cubicOut',
  categoryAxis: {
    ...axisBase,
    axisLine: { show: true, lineStyle: { color: CHART_INK.axis } },
    splitLine: { show: false }
  },
  valueAxis: {
    ...axisBase,
    axisLine: { show: false },
    splitLine: { show: true, lineStyle: { color: CHART_INK.hairline, width: 1 } }
  },
  legend: {
    icon: 'roundRect',
    itemWidth: 11,
    itemHeight: 3,
    itemGap: 16,
    textStyle: { color: CHART_INK.muted, fontSize: 11 }
  },
  tooltip: {
    backgroundColor: 'rgba(23,24,26,0.96)',
    borderWidth: 0,
    padding: [8, 11],
    textStyle: { color: '#FAFAF7', fontSize: 12 },
    extraCssText:
      'border-radius:4px;box-shadow:0 10px 26px rgba(23,24,26,0.20);backdrop-filter:blur(3px);'
  },
  line: { symbol: 'circle', symbolSize: 4, lineStyle: { width: 1.6 } },
  bar: { barMaxWidth: 22, itemStyle: { borderRadius: [2, 2, 0, 0] } }
}

echarts.registerTheme('paper', paperTheme)

/** 深夜撞色版：暗底、纸白字、荧光四色 */
export const NIGHT_INK = {
  paper: '#F3EFE6',
  muted: '#8E8A83',
  faint: 'rgba(243,239,230,0.10)',
  line: 'rgba(243,239,230,0.16)',
  vermilion: '#E8433B',
  violet: '#7C5CFF',
  acid: '#E8D44D',
  teal: '#4FC3A1'
} as const

const nightTheme = {
  color: [NIGHT_INK.paper, NIGHT_INK.vermilion, NIGHT_INK.violet, NIGHT_INK.teal, NIGHT_INK.acid, NIGHT_INK.muted],
  backgroundColor: 'transparent',
  textStyle: { color: NIGHT_INK.paper, fontFamily: 'inherit' },
  animationDuration: 760,
  animationEasing: 'cubicOut',
  animationDurationUpdate: 520,
  animationEasingUpdate: 'cubicOut',
  categoryAxis: {
    axisTick: { show: false },
    axisLine: { show: true, lineStyle: { color: NIGHT_INK.line } },
    axisLabel: { color: NIGHT_INK.muted, fontSize: 10, margin: 10 },
    splitLine: { show: false }
  },
  valueAxis: {
    axisTick: { show: false },
    axisLine: { show: false },
    axisLabel: { color: NIGHT_INK.muted, fontSize: 10, margin: 10 },
    splitLine: { show: true, lineStyle: { color: NIGHT_INK.faint, width: 1 } }
  },
  legend: {
    icon: 'roundRect',
    itemWidth: 11,
    itemHeight: 3,
    itemGap: 16,
    textStyle: { color: NIGHT_INK.muted, fontSize: 11 }
  },
  tooltip: {
    backgroundColor: 'rgba(18,17,20,0.96)',
    borderWidth: 1,
    borderColor: 'rgba(243,239,230,0.14)',
    padding: [8, 11],
    textStyle: { color: NIGHT_INK.paper, fontSize: 12 },
    extraCssText:
      'border-radius:4px;box-shadow:0 14px 34px rgba(0,0,0,0.5);backdrop-filter:blur(4px);'
  },
  line: { symbol: 'circle', symbolSize: 4, lineStyle: { width: 1.6 } },
  bar: { barMaxWidth: 22, itemStyle: { borderRadius: [2, 2, 0, 0] } }
}

echarts.registerTheme('night', nightTheme)

/** 幂等初始化：容器复用已有实例，避免 HMR / 切学科时重复 init 泄漏 canvas */
export function initChart(
  el: HTMLElement,
  prev?: EChartsType | null,
  theme: 'paper' | 'night' = 'paper'
): EChartsType {
  if (prev && !prev.isDisposed() && prev.getOption?.() && (prev as unknown as { __theme?: string }).__theme === theme) {
    return prev
  }
  if (prev && !prev.isDisposed()) prev.dispose()
  const instance = echarts.init(el, theme, { renderer: 'canvas' })
  ;(instance as unknown as { __theme?: string }).__theme = theme
  return instance
}

/**
 * 用 ResizeObserver 盯容器而不是 window.resize：
 * 侧栏折叠、分屏拖拽、浏览器缩放都能正确重排，并用 rAF 合并连续触发。
 */
export function autoResize(el: HTMLElement | null, onResize: () => void): () => void {
  if (!el) return () => {}
  if (typeof ResizeObserver === 'undefined') {
    window.addEventListener('resize', onResize)
    return () => window.removeEventListener('resize', onResize)
  }
  let frame = 0
  const observer = new ResizeObserver(() => {
    cancelAnimationFrame(frame)
    frame = requestAnimationFrame(onResize)
  })
  observer.observe(el)
  return () => {
    cancelAnimationFrame(frame)
    observer.disconnect()
  }
}

/** tooltip 里的色点，保证图例色 ↔ 浮签色一一对应 */
export function tooltipDot(color: string): string {
  return `<i style="display:inline-block;width:6px;height:6px;border-radius:50%;margin-right:6px;background:${color}"></i>`
}
