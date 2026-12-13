import * as echarts from 'echarts/core'
import { BarChart, EffectScatterChart, GraphChart, LineChart, PieChart, RadarChart } from 'echarts/charts'
import {
  AxisPointerComponent,
  GridComponent,
  LegendComponent,
  MarkLineComponent,
  RadarComponent,
  TooltipComponent
} from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'

// 按需注册：只打包项目实际用到的图表与组件，主包从 ~1MB 降到按需体积
echarts.use([
  BarChart,
  EffectScatterChart,
  LineChart,
  PieChart,
  RadarChart,
  GraphChart,
  GridComponent,
  TooltipComponent,
  LegendComponent,
  MarkLineComponent,
  RadarComponent,
  AxisPointerComponent,
  CanvasRenderer
])

export type EChartsType = echarts.ECharts
export default echarts
