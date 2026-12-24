import echarts, { type EChartsType } from './echarts'

/**
 * 深海蓝灰科技大屏统一图表色板（精准复刻参考图）
 */
export const CHART_INK = {
  ink: '#EAF3FC',
  inkSoft: '#B4C7DA',
  muted: '#7F98B2',
  subtle: '#5B748F',
  hairline: 'rgba(56, 189, 248, 0.12)',
  axis: '#2B4058',
  fog: '#395575',
  cyan: '#38BDF8',
  blue: '#2F94EA',
  amber: '#F5B731',
  violet: '#B25BF5',
  vermilion: '#F43F5E',
  jade: '#2DD4BF'
} as const

export const NIGHT_INK = {
  paper: '#EAF3FC',
  muted: '#7F98B2',
  faint: 'rgba(56, 189, 248, 0.10)',
  line: '#2B4058',
  vermilion: '#F43F5E',
  violet: '#B25BF5',
  acid: '#F5B731',
  teal: '#2DD4BF',
  cyan: '#38BDF8'
} as const

const axisBase = {
  axisTick: { show: false },
  axisLabel: { color: CHART_INK.muted, fontSize: 11, margin: 10 },
  nameTextStyle: { color: CHART_INK.muted, fontSize: 11 }
}

const commandTheme = {
  color: [
    CHART_INK.cyan,
    CHART_INK.amber,
    CHART_INK.violet,
    CHART_INK.vermilion,
    CHART_INK.jade,
    CHART_INK.blue
  ],
  backgroundColor: 'transparent',
  textStyle: { color: CHART_INK.inkSoft, fontFamily: 'inherit' },
  animationDuration: 760,
  animationEasing: 'cubicOut',
  animationDurationUpdate: 480,
  animationEasingUpdate: 'cubicOut',
  categoryAxis: {
    ...axisBase,
    axisLine: { show: true, lineStyle: { color: CHART_INK.axis } },
    splitLine: { show: false }
  },
  valueAxis: {
    ...axisBase,
    axisLine: { show: false },
    splitLine: { show: true, lineStyle: { color: CHART_INK.hairline, type: 'dashed', width: 1 } }
  },
  legend: {
    icon: 'roundRect',
    itemWidth: 10,
    itemHeight: 6,
    itemGap: 14,
    textStyle: { color: CHART_INK.inkSoft, fontSize: 11.5 }
  },
  tooltip: {
    backgroundColor: 'rgba(18, 28, 41, 0.96)',
    borderWidth: 1,
    borderColor: 'rgba(56, 189, 248, 0.32)',
    padding: [8, 12],
    textStyle: { color: '#EAF3FC', fontSize: 12 },
    extraCssText: 'border-radius:6px;box-shadow:0 10px 28px rgba(4,10,18,0.55);backdrop-filter:blur(6px);'
  },
  line: { symbol: 'circle', symbolSize: 5, lineStyle: { width: 2 } },
  bar: { barMaxWidth: 22, itemStyle: { borderRadius: [3, 3, 0, 0] } }
}

echarts.registerTheme('paper', commandTheme)
echarts.registerTheme('night', commandTheme)

export function initChart(
  el: HTMLElement,
  prev?: EChartsType | null,
  theme: 'paper' | 'night' = 'paper'
): EChartsType {
  if (
    prev &&
    !prev.isDisposed() &&
    prev.getDom?.() === el &&
    prev.getOption?.() &&
    (prev as unknown as { __theme?: string }).__theme === theme
  ) {
    return prev
  }
  if (prev && !prev.isDisposed()) prev.dispose()
  const instance = echarts.init(el, theme, { renderer: 'canvas' })
  ;(instance as unknown as { __theme?: string }).__theme = theme
  return instance
}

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

export function tooltipDot(color: string): string {
  return `<i style="display:inline-block;width:6px;height:6px;border-radius:50%;margin-right:6px;background:${color}"></i>`
}
