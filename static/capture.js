// Browser audio graph runs at 16 kHz. Output stays silent. Capture the two
// inputs separately so scheduled replies never enter speech recognition.
function pcm16(value) {
  return Math.max(-32768, Math.min(32767, value * 32768));
}

class Capture extends AudioWorkletProcessor {
  constructor(options) {
    super();
    this.channels = options.processorOptions.record ? 2 : 1;
    this.samples = new Int16Array(1600 * this.channels);
    this.used = 0;
    this.energy = 0;
    this.lastSignal = null;
  }

  process(inputs, outputs) {
    const user = inputs[0][0], reply = inputs[1]?.[0];
    // Continue past file end with silence to let the recognizer finalize.
    for (let i = 0; i < outputs[0][0].length; i++) {
      const value = user?.[i] ?? 0;
      this.energy += value * value;
      this.samples[this.used * this.channels] = pcm16(value);
      if (this.channels === 2) this.samples[this.used * 2 + 1] = pcm16(reply?.[i] ?? 0);
      this.used++;
      // Time 20 ms windows above -35 dBFS. This never gates transcription.
      if (this.used % 320 === 0) {
        if (this.energy / 320 > 10 ** (-35 / 10)) this.lastSignal = this.used / 16;
        this.energy = 0;
      }
      if (this.used === 1600) {
        const start = (currentFrame + i + 1) * 1000 / sampleRate - 100;
        const pcm = this.samples.buffer;
        this.port.postMessage({pcm, start, signal: this.lastSignal}, [pcm]);
        this.lastSignal = null;
        this.samples = new Int16Array(1600 * this.channels);
        this.used = 0;
      }
    }
    return true;
  }
}
registerProcessor("capture", Capture);
