export interface ImageCompressOptions {
  maxSide?: number
  quality?: number
  minBytesToCompress?: number
}

export interface ImageCompressResult {
  file: File
  compressed: boolean
  originalBytes: number
  finalBytes: number
}

function loadImage(url: string): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const img = new Image()
    img.onload = () => resolve(img)
    img.onerror = () => reject(new Error('image_load_failed'))
    img.src = url
  })
}

function canvasToBlob(canvas: HTMLCanvasElement, quality: number): Promise<Blob | null> {
  return new Promise((resolve) => {
    canvas.toBlob((blob) => resolve(blob), 'image/jpeg', quality)
  })
}

/**
 * 手机直拍照片常见 4–12 MB，上传前按长边 ≤ 2000px 重采样为 JPEG（约 300–700 KB），
 * 与后端 OCR 限幅（2400px）对齐，既大幅提速弱网上传，又不损失手写识别精度。
 */
export async function compressImageForUpload(
  file: File,
  options: ImageCompressOptions = {}
): Promise<ImageCompressResult> {
  const originalBytes = file.size
  const maxSide = options.maxSide ?? 2000
  const quality = options.quality ?? 0.86
  const minBytesToCompress = options.minBytesToCompress ?? 400 * 1024

  if (
    !file.type.startsWith('image/') ||
    originalBytes <= minBytesToCompress ||
    typeof document === 'undefined' ||
    typeof URL === 'undefined' ||
    typeof URL.createObjectURL !== 'function'
  ) {
    return { file, compressed: false, originalBytes, finalBytes: originalBytes }
  }

  const objectUrl = URL.createObjectURL(file)
  try {
    const img = await loadImage(objectUrl)
    const srcW = img.naturalWidth || img.width
    const srcH = img.naturalHeight || img.height
    if (!srcW || !srcH) {
      return { file, compressed: false, originalBytes, finalBytes: originalBytes }
    }

    const scale = Math.min(1, maxSide / Math.max(srcW, srcH))
    const targetW = Math.max(1, Math.round(srcW * scale))
    const targetH = Math.max(1, Math.round(srcH * scale))

    const canvas = document.createElement('canvas')
    canvas.width = targetW
    canvas.height = targetH
    const ctx = canvas.getContext('2d')
    if (!ctx) {
      return { file, compressed: false, originalBytes, finalBytes: originalBytes }
    }

    ctx.fillStyle = '#ffffff'
    ctx.fillRect(0, 0, targetW, targetH)
    ctx.drawImage(img, 0, 0, targetW, targetH)

    const blob = await canvasToBlob(canvas, quality)
    if (!blob || blob.size >= originalBytes) {
      return { file, compressed: false, originalBytes, finalBytes: originalBytes }
    }

    const baseName = file.name.replace(/\.[^.]+$/, '') || 'paper'
    const compressedFile = new File([blob], `${baseName}.jpg`, {
      type: 'image/jpeg',
      lastModified: file.lastModified || Date.now()
    })
    return {
      file: compressedFile,
      compressed: true,
      originalBytes,
      finalBytes: compressedFile.size
    }
  } catch {
    return { file, compressed: false, originalBytes, finalBytes: originalBytes }
  } finally {
    URL.revokeObjectURL(objectUrl)
  }
}
