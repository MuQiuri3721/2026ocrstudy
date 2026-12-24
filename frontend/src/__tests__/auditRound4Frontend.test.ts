import { describe, expect, it } from 'vitest'
import { escapeHtml } from '@/utils/mathRender'
import { buildDemoObsidianGraph } from '@/utils/obsidianVault'

describe('audit round 4 frontend regressions', () => {
  it('escapes HTML payloads in tooltip formatters', () => {
    const xss = '<img src=x onerror=alert(1)>'
    const escaped = escapeHtml(xss)
    expect(escaped).not.toContain('<img')
    expect(escaped).toContain('&lt;img')
  })

  it('classifies 05-手写笔记 files as note type in demo obsidian graph', () => {
    const graph = buildDemoObsidianGraph({
      vaultName: 'test',
      generatedAt: '2026-12-24 12:00:00',
      totalFiles: 1,
      totalWikilinks: 0,
      files: [
        {
          path: '05-手写笔记/n.md',
          folder: '05-手写笔记',
          title: '高数手写笔记',
          tags: [],
          wikilinks: [],
          content: '导数'
        }
      ]
    })
    const noteNode = graph.nodes.find((n) => n.folder === '05-手写笔记')
    expect(noteNode?.type).toBe('note')
  })
})
