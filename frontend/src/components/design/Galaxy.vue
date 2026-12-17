<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'

/**
 * Galaxy — Vue 版（移植自 React Bits，纯 WebGL2，零依赖）
 * 简化：固定单一 program（调色板常开、去掉 repel/warp 变体），
 * 作为背景层使用，不劫持指针事件。
 */
const props = withDefaults(
  defineProps<{
    starColors?: string[]
    density?: number
    glowIntensity?: number
    starSize?: number
    flareIntensity?: number
    twinkleIntensity?: number
    starSpeed?: number
    speed?: number
    rotationSpeed?: number
    layers?: number
    focal?: [number, number]
    rotation?: [number, number]
    opacity?: number
    intro?: boolean
    dpr?: number
  }>(),
  {
    starColors: () => ['#f3efe6', '#e8433b', '#7c5cff', '#e8d44d'],
    density: 1,
    glowIntensity: 0.3,
    starSize: 1,
    flareIntensity: 1,
    twinkleIntensity: 0.35,
    starSpeed: 0.5,
    speed: 1,
    rotationSpeed: 0.1,
    layers: 4,
    focal: () => [0.5, 0.5],
    rotation: () => [1, 0],
    opacity: 1,
    intro: true,
    dpr: 1.5
  }
)

const host = ref<HTMLDivElement | null>(null)
const canvas = ref<HTMLCanvasElement | null>(null)

const MAX_LAYERS = 8
const INTRO_SECONDS = 2.2

const VERTEX = `#version 300 es
in vec2 aPosition;
void main() {
  gl_Position = vec4(aPosition, 0.0, 1.0);
}`

const FRAGMENT = `#version 300 es
precision highp float;
precision highp int;
uniform float uTime;
uniform vec2 uResolution;
uniform vec2 uFocal;
uniform vec2 uRotation;
uniform float uGloss;
uniform float uDepth;
uniform float uDensity;
uniform float uSpeed;
uniform float uStarGlow;
uniform float uFlareGain;
uniform float uTwinkleIntensity;
uniform float uRotationAngle;
uniform int uLayers;
uniform vec3 uColors[4];
uniform int uColorCount;
uniform float uReveal;
uniform float uOpacity;
out vec4 outColor;

#define MAT45 mat2(0.7071, -0.7071, 0.7071, 0.7071)
#define PERIOD 3.0

float Hash21(vec2 p) {
  p = fract(p * vec2(123.34, 456.21));
  p += dot(p, p + 45.32);
  return fract(p.x * p.y);
}
float tri(float x) { return abs(fract(x) * 2.0 - 1.0); }
float tris(float x) {
  float t = fract(x);
  return 1.0 - smoothstep(0.0, 1.0, abs(2.0 * t - 1.0));
}
float trisn(float x) {
  float t = fract(x);
  return 2.0 * (1.0 - smoothstep(0.0, 1.0, abs(2.0 * t - 1.0))) - 1.0;
}
float Star(vec2 uv, float flare) {
  float d = length(uv);
  float m = uStarGlow / d;
  float rays = smoothstep(0.0, 1.0, 1.0 - abs(uv.x * uv.y * 1000.0));
  m += rays * flare * uFlareGain;
  uv *= MAT45;
  rays = smoothstep(0.0, 1.0, 1.0 - abs(uv.x * uv.y * 1000.0));
  m += rays * 0.3 * flare * uFlareGain;
  m *= smoothstep(1.0, 0.2, d);
  return m;
}
vec3 StarLayer(vec2 uv) {
  vec3 col = vec3(0.0);
  vec2 gv = fract(uv) - 0.5;
  vec2 id = floor(uv);
  for (int y = -1; y <= 1; y++) {
    for (int x = -1; x <= 1; x++) {
      vec2 offset = vec2(float(x), float(y));
      vec2 si = id + offset;
      float seed = Hash21(si);
      float size = fract(seed * 345.32);
      float glossLocal = tri(uGloss / (PERIOD * seed + 1.0));
      float flareSize = smoothstep(0.9, 1.0, size) * glossLocal;
      float pick = Hash21(si + 7.0) * float(uColorCount);
      vec3 base = uColors[int(min(floor(pick), float(uColorCount - 1)))];
      vec2 pad = vec2(tris(seed * 34.0 + uTime * uSpeed / 10.0), tris(seed * 38.0 + uTime * uSpeed / 30.0)) - 0.5;
      float star = Star(gv - offset - pad, flareSize);
      float twinkle = trisn(uTime * uSpeed + seed * 6.2831) * 0.5 + 1.0;
      twinkle = mix(1.0, twinkle, uTwinkleIntensity);
      col += star * twinkle * size * base;
    }
  }
  return col;
}
void main() {
  vec2 focalPx = uFocal * uResolution;
  vec2 uv = (gl_FragCoord.xy - focalPx) / uResolution.y;
  float angle = uRotationAngle;
  uv = mat2(cos(angle), -sin(angle), sin(angle), cos(angle)) * uv;
  uv = mat2(uRotation.x, -uRotation.y, uRotation.y, uRotation.x) * uv;
  vec3 col = vec3(0.0);
  float layers = float(uLayers);
  for (int k = 0; k < ${MAX_LAYERS}; k++) {
    if (k >= uLayers) break;
    float i = float(k) / layers;
    float depth = fract(i + uDepth);
    float scale = mix(20.0 * uDensity, 0.5 * uDensity, depth);
    float fade = depth * smoothstep(1.0, 0.9, depth);
    vec2 offset = vec2(i * 453.32);
    col += StarLayer(uv * scale + offset) * fade;
  }
  col *= uReveal;
  float alpha = min(smoothstep(0.0, 0.3, length(col)), 1.0) * uOpacity;
  outColor = vec4(col * alpha, alpha);
}`

const clamp = (v: number, a: number, b: number) => Math.min(b, Math.max(a, v))

let cleanup: (() => void) | null = null

const boot = () => {
  const el = host.value
  const cv = canvas.value
  if (!el || !cv) return
  const gl = cv.getContext('webgl2', { alpha: true, premultipliedAlpha: true, antialias: false })
  if (!gl) return

  const compile = (type: number, src: string) => {
    const sh = gl.createShader(type)
    if (!sh) return null
    gl.shaderSource(sh, src)
    gl.compileShader(sh)
    return sh
  }
  const vs = compile(gl.VERTEX_SHADER, VERTEX)
  const fs = compile(gl.FRAGMENT_SHADER, FRAGMENT)
  if (!vs || !fs) return
  const prog = gl.createProgram()
  if (!prog) return
  gl.attachShader(prog, vs)
  gl.attachShader(prog, fs)
  gl.bindAttribLocation(prog, 0, 'aPosition')
  gl.linkProgram(prog)
  if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) return

  const u: Record<string, WebGLUniformLocation | null> = {}
  const count = gl.getProgramParameter(prog, gl.ACTIVE_UNIFORMS) as number
  for (let i = 0; i < count; i++) {
    const info = gl.getActiveUniform(prog, i)
    if (info) u[info.name.replace('[0]', '')] = gl.getUniformLocation(prog, info.name)
  }

  const buf = gl.createBuffer()
  const vao = gl.createVertexArray()
  gl.bindVertexArray(vao)
  gl.bindBuffer(gl.ARRAY_BUFFER, buf)
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW)
  gl.enableVertexAttribArray(0)
  gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0)

  const probe = document.createElement('canvas').getContext('2d', { willReadFrequently: true })
  const parse = (value: string) => {
    if (!probe) return [1, 1, 1]
    probe.clearRect(0, 0, 1, 1)
    probe.fillStyle = '#000000'
    probe.fillStyle = value
    probe.fillRect(0, 0, 1, 1)
    const d = probe.getImageData(0, 0, 1, 1).data
    return [d[0] / 255, d[1] / 255, d[2] / 255]
  }

  const colors = new Float32Array(12)
  const reduce = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false
  const state = { time: 0, gloss: 0, depth: 0, angle: 0, reveal: props.intro && !reduce ? 0 : 1 }
  let raf = 0
  let last = 0
  let visible = true

  const fit = () => {
    const ratio = Math.min(props.dpr || window.devicePixelRatio || 1, 2)
    const w = Math.max(1, el.clientWidth)
    const h = Math.max(1, el.clientHeight)
    const nextW = Math.max(1, Math.round(w * ratio))
    const nextH = Math.max(1, Math.round(h * ratio))
    // 尺寸未变时跳过写入，避免 ResizeObserver 回调里反复重置画布缓冲
    if (cv.width === nextW && cv.height === nextH) return
    cv.width = nextW
    cv.height = nextH
  }

  const render = () => {
    const list = props.starColors.slice(0, 4)
    list.forEach((c, i) => colors.set(parse(c), i * 3))
    gl.viewport(0, 0, cv.width, cv.height)
    gl.useProgram(prog)
    gl.bindVertexArray(vao)
    gl.uniform1f(u.uTime, state.time)
    gl.uniform2f(u.uResolution, cv.width, cv.height)
    gl.uniform2f(u.uFocal, props.focal[0], props.focal[1])
    gl.uniform2f(u.uRotation, props.rotation[0], props.rotation[1])
    gl.uniform1f(u.uGloss, state.gloss)
    gl.uniform1f(u.uDepth, state.depth)
    gl.uniform1f(u.uDensity, Math.max(0.01, props.density))
    gl.uniform1f(u.uSpeed, props.speed)
    gl.uniform1f(u.uStarGlow, 0.05 * props.glowIntensity * props.starSize)
    gl.uniform1f(u.uFlareGain, props.glowIntensity * props.flareIntensity)
    gl.uniform1f(u.uTwinkleIntensity, clamp(props.twinkleIntensity, 0, 1))
    gl.uniform1f(u.uRotationAngle, state.angle)
    gl.uniform1i(u.uLayers, clamp(Math.round(props.layers), 2, MAX_LAYERS))
    gl.uniform3fv(u.uColors, colors)
    gl.uniform1i(u.uColorCount, Math.max(1, list.length))
    const fade = Math.min(1, state.reveal / 0.35)
    gl.uniform1f(u.uReveal, fade * fade * (3 - 2 * fade))
    gl.uniform1f(u.uOpacity, clamp(props.opacity, 0, 1))
    gl.drawArrays(gl.TRIANGLES, 0, 3)
  }

  const frame = (now: number) => {
    raf = 0
    if (!visible || document.hidden) return
    const dt = last ? clamp((now - last) / 1000, 0.0005, 0.05) : 1 / 60
    last = now
    const motion = reduce ? 0 : 1
    if (props.intro && !reduce && state.reveal < 1) {
      state.reveal = Math.min(1, state.reveal + dt / INTRO_SECONDS)
    }
    const flight = props.starSpeed / 10
    state.time += dt * motion
    state.gloss += dt * flight * motion
    state.depth += dt * flight * props.speed * motion
    state.angle += dt * props.rotationSpeed * motion
    render()
    raf = requestAnimationFrame(frame)
  }

  const wake = () => {
    if (!raf && visible && !document.hidden) raf = requestAnimationFrame(frame)
  }

  let roRaf = 0
  const ro = new ResizeObserver(() => {
    if (roRaf) return
    roRaf = requestAnimationFrame(() => {
      roRaf = 0
      fit()
      render()
      wake()
    })
  })
  ro.observe(el)
  const io = new IntersectionObserver((entries) => {
    visible = entries.some((e) => e.isIntersecting)
    if (visible) {
      last = 0
      wake()
    }
  })
  io.observe(el)

  fit()
  render()
  wake()

  cleanup = () => {
    cancelAnimationFrame(raf)
    cancelAnimationFrame(roRaf)
    ro.disconnect()
    io.disconnect()
    gl.deleteBuffer(buf)
    gl.deleteVertexArray(vao)
    gl.deleteProgram(prog)
    gl.getExtension('WEBGL_lose_context')?.loseContext()
  }
}

onMounted(boot)
onBeforeUnmount(() => cleanup?.())
watch(
  () => props.opacity,
  () => {
    cleanup?.()
    cleanup = null
    boot()
  }
)
</script>

<template>
  <div ref="host" class="galaxy">
    <canvas ref="canvas" class="galaxy__canvas" aria-hidden="true" />
  </div>
</template>

<style scoped>
.galaxy {
  position: absolute;
  inset: 0;
  overflow: hidden;
  pointer-events: none;
}

.galaxy__canvas {
  position: absolute;
  inset: 0;
  display: block;
  width: 100%;
  height: 100%;
}
</style>
