// The browser's AudioContext resamples the microphone to 16 kHz.
class Capture extends AudioWorkletProcessor {
  constructor() {
    super();
    this.silence = new Float32Array(128);
    this.samples = new Int16Array(1600);
    this.used = 0;
    this.energy = 0;
    this.lastSignal = null;
  }

  process(inputs) {
    // Keep sending silence past the file end so the recognizer finalizes.
    const channel = inputs[0][0] || this.silence;
    if (channel) {
      for (let i = 0; i < channel.length; i++) {
        const value = channel[i];
        this.energy += value * value;
        this.samples[this.used++] = Math.max(-32768, Math.min(32767, value * 32768));
        // Time 20 ms windows above -35 dBFS. This never gates transcription.
        if (this.used % 320 === 0) {
          if (this.energy / 320 > 10 ** (-35 / 10)) this.lastSignal = this.used / 16;
          this.energy = 0;
        }
        if (this.used === this.samples.length) {
          const start = (currentFrame + i + 1) * 1000 / sampleRate - 100;
          const pcm = this.samples.buffer;
          this.port.postMessage({pcm, start, signal: this.lastSignal}, [pcm]);
          this.lastSignal = null;
          this.samples = new Int16Array(1600);
          this.used = 0;
        }
      }
    }
    return true;
  }
}
registerProcessor("capture", Capture);
