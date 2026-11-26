export function encodeWav(chunks, sampleRate) {
  const length = chunks.reduce((sum, part) => sum + part.length, 0);
  const bytes = new ArrayBuffer(44 + length * 2);
  const view = new DataView(bytes);
  const tag = (offset, word) => [...word].forEach((letter, i) => view.setUint8(offset + i, letter.charCodeAt(0)));
  tag(0, "RIFF");
  view.setUint32(4, bytes.byteLength - 8, true);
  tag(8, "WAVE");
  tag(12, "fmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  tag(36, "data");
  view.setUint32(40, length * 2, true);
  let offset = 44;
  for (const chunk of chunks) {
    for (const sample of chunk) {
      const level = Math.max(-1, Math.min(1, sample));
      view.setInt16(offset, Math.round(level * (level < 0 ? 32768 : 32767)), true);
      offset += 2;
    }
  }
  return new Blob([bytes], { type: "audio/wav" });
}

export async function beginCapture(onSamples, onLimit, onFailure) {
  if (!navigator.mediaDevices?.getUserMedia || !window.AudioContext) {
    throw new Error("此浏览器缺少录音支持。可改用 WAV 导入。");
  }
  const stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1 } });
  let context;
  let node;
  let source;
  let closed = false;
  function release() {
    if (closed) return;
    closed = true;
    for (const track of stream.getTracks()) {
      track.onended = null;
      track.stop();
    }
    node?.disconnect();
    source?.disconnect();
    if (context && context.state !== "closed") context.close().catch(() => {});
  }
  try {
    context = new AudioContext();
    await context.audioWorklet.addModule("/pcm-worklet.js");
    await context.resume();
    source = context.createMediaStreamSource(stream);
    node = new AudioWorkletNode(context, "rayvoice-pcm", {
      channelCount: 1, channelCountMode: "explicit", numberOfOutputs: 1, outputChannelCount: [1],
    });
    const chunks = [];
    let total = 0;
    let acknowledge;
    const done = new Promise(resolve => { acknowledge = resolve; });
    const rate = context.sampleRate;
    const limit = Math.min(rate * 300, Math.floor((24 * 1024 * 1024 - 44) / 2));
    let requested = false;
    node.port.onmessage = ({ data }) => {
      if (closed) return;
      if (data.type === "done") {
        acknowledge();
        return;
      }
      if (data.type !== "samples" || total === limit) return;
      const part = data.samples.subarray(0, Math.min(data.samples.length, limit - total));
      chunks.push(part);
      total += part.length;
      onSamples(part, total / rate);
      if (total === limit) onLimit();
    };
    node.onprocessorerror = () => onFailure("音频处理已中断，请重新录音。");
    for (const track of stream.getAudioTracks()) track.onended = onLimit;
    source.connect(node);
    node.connect(context.destination); // Output buffer stays silent.
    return {
      cancel: release,
      async stop() {
        if (requested || closed) throw new Error("录音正在结束。");
        requested = true;
        let timeout;
        try {
          node.port.postMessage("stop");
          await Promise.race([done, new Promise((_, reject) => {
            timeout = setTimeout(() => reject(new Error("音频线程未确认尾帧，请重新录音。")), 3000);
          })]);
          if (!total) throw new Error("未采集到音频，请再试一次。");
          return encodeWav(chunks, rate);
        } finally {
          clearTimeout(timeout);
          release();
        }
      },
    };
  } catch (error) {
    release();
    throw error;
  }
}
