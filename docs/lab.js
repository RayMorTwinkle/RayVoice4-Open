'use strict'

const player = document.querySelector('#player')
const wave = document.querySelector('#wave')
const buttons = [...document.querySelectorAll('[data-sample]')]
let active = specimens[0]

function drawWave() {
  const width = wave.clientWidth
  const height = wave.clientHeight
  const scale = window.devicePixelRatio || 1
  wave.width = Math.round(width * scale)
  wave.height = Math.round(height * scale)
  const ctx = wave.getContext('2d')
  if (!ctx) return
  ctx.scale(scale, scale)
  ctx.strokeStyle = '#324d43'
  ctx.lineWidth = 1
  ctx.beginPath()
  for (let i = 0; i <= 10; i++) {
    const x = i * width / 10
    ctx.moveTo(x, 0)
    ctx.lineTo(x, height)
  }
  ctx.moveTo(0, height / 2)
  ctx.lineTo(width, height / 2)
  ctx.stroke()
  const pos = Math.min(1, player.currentTime / active.duration)
  const spacing = width / active.peaks.length
  for (const [index, peak] of active.peaks.entries()) {
    const bar = Math.max(2, peak / 100 * (height - 6))
    ctx.fillStyle = index / active.peaks.length < pos ? '#ecbc81' : '#88e7be'
    ctx.fillRect(index * spacing, (height - bar) / 2, Math.max(1, spacing * 0.75), bar)
  }
}

function selectSample(index) {
  player.pause()
  active = specimens[index]
  player.src = active.file
  document.querySelector('#sample-title').textContent = active.title
  document.querySelector('#sample-desc').textContent = active.desc
  document.querySelector('#audio-meta').textContent = `${active.rate / 1000} kHz · ${active.duration.toFixed(2)} 秒`
  for (const version of ['old', 'new']) {
    document.getElementById(version).textContent = active[version] ? '放行' : '拦截'
  }
  for (const [i, button] of buttons.entries()) {
    button.setAttribute('aria-pressed', String(i === index))
  }
  drawWave()
}

for (const [index, button] of buttons.entries()) {
  button.addEventListener('click', () => selectSample(index))
}
new ResizeObserver(drawWave).observe(wave)
player.addEventListener('timeupdate', drawWave)
player.addEventListener('loadedmetadata', drawWave)
selectSample(0)

document.querySelector('#copy').addEventListener('click', async () => {
  const command = document.querySelector('.terminal code')
  const status = document.querySelector('#copy-status')
  try {
    await navigator.clipboard.writeText(command.textContent)
    status.textContent = '已复制启动命令。'
  } catch {
    const selection = window.getSelection()
    const range = document.createRange()
    range.selectNodeContents(command)
    selection.removeAllRanges()
    selection.addRange(range)
    status.textContent = '命令已选中，可使用系统复制快捷键。'
  }
})
