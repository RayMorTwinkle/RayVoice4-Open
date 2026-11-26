import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";
import { encodeWav } from "../client/capture.mjs";

const worklet = readFileSync(new URL("../client/pcm-worklet.js", import.meta.url), "utf8");
function processor() {
  class Worklet {
    port = { messages: [], postMessage(message) { this.messages.push(message); } };
  }
  let instance;
  vm.runInNewContext(worklet, {
    AudioWorkletProcessor: Worklet, Float32Array,
    registerProcessor: (_, Klass) => { instance = new Klass(); },
  });
  return instance;
}

for (const size of [0, 1, 127, 128, 2047, 2048, 2049, 5091]) {
  test(`停止后交付全部 ${size} 个采样且只确认一次`, () => {
    const unit = processor();
    const input = Float32Array.from({ length: size }, (_, index) => index);
    for (let start = 0; start < size; start += 128) {
      assert.equal(unit.process([[input.subarray(start, start + 128)]]), true);
    }
    unit.port.onmessage({ data: "stop" });
    unit.port.onmessage({ data: "stop" });
    assert.equal(unit.process([[Float32Array.of(-1)]]), false);
    const messages = unit.port.messages;
    assert.equal(messages.at(-1).type, "done");
    assert.equal(messages.filter(item => item.type === "done").length, 1);
    const received = messages.filter(item => item.type === "samples").flatMap(item => [...item.samples]);
    assert.deepEqual(received, [...input]);
  });
}
test("WAV 头和单声道有符号小端样本一致", async () => {
  const wav = await encodeWav([Float32Array.of(-2, -0.5), Float32Array.of(0, 0.5, 2)], 44100).arrayBuffer();
  const view = new DataView(wav);
  assert.equal(view.byteLength, 54);
  assert.equal(view.getUint32(4, true), 46);
  assert.equal(view.getUint32(24, true), 44100);
  assert.equal(view.getUint32(40, true), 10);
  assert.deepEqual(Array.from({ length: 5 }, (_, i) => view.getInt16(44 + 2 * i, true)), [-32768, -16384, 0, 16384, 32767]);
});
