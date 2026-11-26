import { beginCapture } from "./capture.mjs";

const $ = id => document.getElementById(id);
let phase = "idle";
let config;
let capture;
let currentAudio;
let objectUrl;
let pending = 0;
let demoTimer;
let samples;
const labels = { idle: "待机", starting: "请求权限", recording: "录制中", stopping: "收尾中",
  loading: "检查音频", demo: "预置示例", sending: "等待转录" };
const sampleText = "今天的会议记录里，有一句值得留下来。把想法说完整，再慢慢找到最贴切的词。";
const maxBytes = 24 * 1024 * 1024;

function setPhase(next) {
  phase = next;
  $("phase").textContent = labels[next];
  $("record").textContent = next === "recording" ? "■ 结束录音" : next === "starting" ? "取消授权请求" : "● 开始录音";
  $("record").disabled = !["idle", "recording", "starting"].includes(next);
  $("demo").textContent = next === "demo" ? "结束示例" : "播放示例";
  $("demo").disabled = !["idle", "demo"].includes(next);
  $("file").disabled = next !== "idle";
  $("send").disabled = next !== "idle" || !config?.service || !currentAudio;
  $("transcript").readOnly = next === "demo";
}
function notice(message) { $("notice").textContent = message; }
function duration(seconds) {
  const tenths = Math.floor(seconds * 10);
  return [Math.floor(tenths / 600), Math.floor(tenths / 10) % 60]
    .map(value => String(value).padStart(2, "0")).join(":") + "." + tenths % 10;
}
function countText() {
  const value = $("transcript").value;
  $("count").textContent = [...value].length + " 字";
  $("copy").disabled = !value;
}
function appendText(content) {
  const text = $("transcript");
  text.value += (text.value && !text.value.endsWith("\n") ? "\n" : "") + content;
  countText();
}
function draw() {
  const canvas = $("wave");
  const width = canvas.clientWidth;
  const height = canvas.clientHeight;
  const scale = window.devicePixelRatio || 1;
  canvas.width = Math.round(width * scale);
  canvas.height = Math.round(height * scale);
  const pen = canvas.getContext("2d");
  pen.scale(scale, scale);
  pen.strokeStyle = "#b8edc0";
  pen.lineWidth = 1.7;
  pen.beginPath();
  const y = height * .57;
  if (!samples?.length) {
    pen.moveTo(0, y);
    pen.lineTo(width, y);
  } else {
    for (let x = 0; x < width; x++) {
      const amplitude = samples[Math.floor(x * samples.length / width)];
      const position = y - amplitude * height * .42;
      if (x) pen.lineTo(x, position);
      else pen.moveTo(x, position);
    }
  }
  pen.stroke();
}
function attachAudio(blob, name) {
  currentAudio = blob;
  if (objectUrl) URL.revokeObjectURL(objectUrl);
  objectUrl = URL.createObjectURL(blob);
  $("audio").src = objectUrl;
  $("download").href = objectUrl;
  $("preview").hidden = false;
  $("source").textContent = name;
  $("energy").textContent = "";
}
async function analyze(blob, name) {
  const response = await fetch("/api/analyze", {
    method: "POST", headers: { "Content-Type": "audio/wav" }, body: blob,
  });
  const result = await response.json();
  if (!response.ok) throw new Error(result.error);
  attachAudio(blob, name);
  $("time").textContent = duration(result.seconds);
  $("energy").textContent = result.active ? "本机检测到连续能量" : "连续能量较弱，仍可发送";
  notice("音频已就绪，可回听或下载。点击「发送转录」才会交给配置的服务。");
}
async function stop() {
  if (phase !== "recording") return;
  setPhase("stopping");
  try {
    const recording = await capture.stop();
    await analyze(recording, "本次麦克风录音");
  } catch (error) {
    notice(error.message);
  } finally {
    capture = undefined;
    setPhase("idle");
  }
}
$("record").addEventListener("click", async () => {
  if (phase === "recording") return stop();
  if (phase === "starting") {
    pending++;
    setPhase("idle");
    notice("已取消这次录音。浏览器权限提示可手动关闭。");
    return;
  }
  const token = ++pending;
  setPhase("starting");
  notice("请在浏览器中允许使用麦克风。");
  try {
    const session = await beginCapture((chunk, seconds) => {
      if (pending !== token) return;
      samples = chunk;
      $("time").textContent = duration(seconds);
      draw();
    }, () => { if (pending === token) stop(); }, message => {
      if (pending !== token) return;
      capture?.cancel();
      setPhase("idle");
      notice(message);
    });
    if (pending !== token) return session.cancel();
    capture = session;
    setPhase("recording");
    $("source").textContent = "麦克风输入";
    $("time").textContent = duration(0);
    notice("正在本机录音，结束后可回听。");
  } catch (error) {
    if (pending !== token) return;
    setPhase("idle");
    notice(error.name === "NotAllowedError" ? "浏览器未获得麦克风权限。也可以导入 WAV 或播放示例。" :
      error.name === "NotFoundError" ? "未找到麦克风。也可以导入 WAV 或播放示例。" : error.message);
  }
});
$("file").addEventListener("change", async event => {
  const file = event.target.files[0];
  event.target.value = "";
  if (!file || phase !== "idle") return;
  if (file.size > maxBytes) return notice("文件超过 24 MiB，请剪短后重试。");
  setPhase("loading");
  notice("正在本机检查录音。");
  try {
    await analyze(file, "已导入的 WAV");
    samples = undefined;
    draw();
  } catch (error) {
    notice(error.message);
  } finally {
    setPhase("idle");
  }
});
$("send").addEventListener("click", async () => {
  if (!currentAudio || !config?.service || phase !== "idle") return;
  setPhase("sending");
  notice("录音正在交给选定的语音服务。");
  try {
    const response = await fetch("/api/transcribe", {
      method: "POST", headers: { "Content-Type": "audio/wav" }, body: currentAudio,
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error);
    if (result.text.trim()) {
      appendText(result.text);
      $("kind").textContent = "语音转录 · 可编辑";
      notice("转录结果已追加到听写稿。");
    } else {
      notice("服务返回了空文本。可回听录音后重试。");
    }
  } catch (error) {
    notice(error.message);
  } finally {
    setPhase("idle");
  }
});
$("demo").addEventListener("click", () => {
  if (phase === "demo") {
    clearInterval(demoTimer);
    setPhase("idle");
    notice("示例已结束，可继续编辑听写稿。");
    return;
  }
  if (phase !== "idle") return;
  setPhase("demo");
  notice("正在回放预置逐字稿。此模式不使用麦克风和模型。");
  $("kind").textContent = "预置示例 · 可编辑";
  const text = $("transcript");
  const prefix = text.value + (text.value && !text.value.endsWith("\n") ? "\n" : "");
  let index = 0;
  demoTimer = setInterval(() => {
    text.value = prefix + sampleText.slice(0, ++index);
    countText();
    if (index === sampleText.length) {
      clearInterval(demoTimer);
      setPhase("idle");
      notice("示例播放完毕。可以修改听写稿，然后复制到其他应用。");
    }
  }, window.matchMedia("(prefers-reduced-motion: reduce)").matches ? 12 : 76);
});
$("copy").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText($("transcript").value);
    notice("听写稿已复制。");
  } catch {
    $("transcript").select();
    notice("已选中文字，请使用系统复制快捷键。");
  }
});
$("transcript").addEventListener("input", countText);
window.addEventListener("resize", draw);
window.addEventListener("pagehide", () => { pending++; capture?.cancel(); clearInterval(demoTimer); });
draw();
try {
  const reply = await fetch("/api/config");
  if (!reply.ok) throw new Error();
  config = await reply.json();
  $("route").textContent = config.service ? config.service + " · " + config.model :
    "当前为离线模式。启动时可用 --asr-base-url 接入自己的语音服务。";
} catch {
  $("route").textContent = "无法连接本机工作台，请确认 app.py 正在运行。";
}
setPhase("idle");
