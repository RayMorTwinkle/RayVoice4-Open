// Worklet messages on a single port are ordered. The final acknowledgement
// always follows the last non-empty chunk, including an incomplete block.
class PcmCapture extends AudioWorkletProcessor {
  constructor() {
    super();
    this.block = new Float32Array(2048);
    this.used = 0;
    this.stopped = false;
    this.port.onmessage = ({ data }) => {
      if (data !== "stop" || this.stopped) return;
      this.stopped = true;
      this.emit();
      this.port.postMessage({ type: "done" });
    };
  }

  emit() {
    if (!this.used) return;
    const samples = this.block.slice(0, this.used);
    this.port.postMessage({ type: "samples", samples }, [samples.buffer]);
    this.used = 0;
  }

  process(inputs) {
    if (this.stopped) return false;
    const input = inputs[0]?.[0];
    if (!input) return true;
    let index = 0;
    while (index < input.length) {
      const take = Math.min(input.length - index, this.block.length - this.used);
      this.block.set(input.subarray(index, index + take), this.used);
      this.used += take;
      index += take;
      if (this.used === this.block.length) this.emit();
    }
    return true;
  }
}

registerProcessor("rayvoice-pcm", PcmCapture);
