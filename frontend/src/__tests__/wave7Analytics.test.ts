import { describe, expect, it } from 'vitest'
import {
  buildDemoExamComparison,
  buildDemoPracticeSheet,
  buildDemoStudyHeatmap
} from '@/utils/wave7Demo'

describe('Wave 7 printable practice sheet, cross-exam growth, and 90-day heatmap', () => {
  it('builds structured printable A4 practice sheet with QR links and sections', () => {
    const sheet = buildDemoPracticeSheet('cs_408')
    expect(sheet.totalQuestions).toBeGreaterThan(0)
    expect(sheet.sections.length).toBeGreaterThan(0)
    expect(sheet.qrTargetUrl).toContain('http')
    const firstItem = sheet.sections[0].items[0]
    expect(firstItem.stem.length).toBeGreaterThan(5)
    expect(firstItem.qrUrl).toContain('/task/')
  })

  it('builds cross-exam comparison with conquered/recurring KPs and AI sprint coach report', () => {
    const cmp = buildDemoExamComparison('all')
    expect(cmp.examCount).toBeGreaterThanOrEqual(3)
    expect(cmp.exams).toHaveLength(cmp.examCount)
    expect(cmp.conqueredKps.length).toBeGreaterThan(0)
    expect(cmp.recurringWeakKps.length).toBeGreaterThan(0)
    expect(cmp.coachReport?.examDayChecklist.length).toBeGreaterThanOrEqual(3)
  })

  it('builds 90-day study contribution heatmap with exact cell count and valid levels', () => {
    const hm = buildDemoStudyHeatmap(90)
    expect(hm.days).toBe(90)
    expect(hm.cells).toHaveLength(90)
    expect(hm.activeDays).toBeGreaterThan(0)
    expect(hm.totalEvents).toBeGreaterThan(0)
    for (const c of hm.cells) {
      expect(c.level).toBeGreaterThanOrEqual(0)
      expect(c.level).toBeLessThanOrEqual(4)
    }
  })
})
