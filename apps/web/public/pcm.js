// No playback. Transfer the first microphone channel while capture is active.
class JarvisCapture extends AudioWorkletProcessor {
  process(inputs) {
    const channel = inputs[0]?.[0];
    if (channel) this.port.postMessage(channel);
    return true;
  }
}
registerProcessor("jarvis-capture", JarvisCapture);
