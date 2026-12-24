// The browser's AudioContext resamples the microphone to 16 kHz.
class Capture extends AudioWorkletProcessor {
  constructor() {
    super();
    this.samples = new Int16Array(1600);
    this.used = 0;
  }

  process(inputs) {
    const channel = inputs[0][0];
    if (channel) {
      for (const value of channel) {
        this.samples[this.used++] = Math.max(-32768, Math.min(32767, value * 32768));
        if (this.used === this.samples.length) {
          this.port.postMessage(this.samples.buffer, [this.samples.buffer]);
          this.samples = new Int16Array(1600);
          this.used = 0;
        }
      }
    }
    return true;
  }
}
registerProcessor("capture", Capture);
