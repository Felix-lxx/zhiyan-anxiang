// Chrome test probe on a second output of the actual playback nodes. It never records microphone data.
class VoiceMeter extends AudioWorkletProcessor {
  process(inputs) {
    if (inputs[0]?.[0]?.some(value => Math.abs(value) > 400 / 32768)) this.port.postMessage(currentTime)
    return true
  }
}
registerProcessor('meter', VoiceMeter)
