import { describe, expect, it } from 'vitest'
import { compressImageForUpload } from '@/utils/imageCompress'

describe('compressImageForUpload', () => {
  it('bypasses non-image files such as PDFs untouched', async () => {
    const pdfBytes = new Uint8Array(600 * 1024)
    const pdfFile = new File([pdfBytes], 'midterm.pdf', { type: 'application/pdf' })

    const res = await compressImageForUpload(pdfFile)
    expect(res.compressed).toBe(false)
    expect(res.file).toBe(pdfFile)
    expect(res.finalBytes).toBe(pdfFile.size)
  })

  it('bypasses small images below threshold', async () => {
    const smallImg = new File([new Uint8Array(120 * 1024)], 'small.jpg', { type: 'image/jpeg' })

    const res = await compressImageForUpload(smallImg)
    expect(res.compressed).toBe(false)
    expect(res.file).toBe(smallImg)
    expect(res.finalBytes).toBe(smallImg.size)
  })
})
