// Corre en el hilo de audio (AudioWorklet), no en la página: TypeScript no trae sus tipos.
declare abstract class AudioWorkletProcessor {
  readonly port: MessagePort
}
declare function registerProcessor(name: string, processor: new () => AudioWorkletProcessor): void

// El AudioContext ya corre a 16 kHz: cada bloque son 0,25 s de audio.
const BLOCK_SAMPLES = 4000

/** Convierte el audio a bloques PCM int16 mono y los envía a la página. */
class PcmProcessor extends AudioWorkletProcessor {
  private block = new Int16Array(BLOCK_SAMPLES)
  private filled = 0

  process(inputs: Float32Array[][]): boolean {
    const samples = inputs[0]?.[0] // la entrada ya llega en mono (channelCount: 1)
    if (!samples) return true
    for (const sample of samples) {
      const clamped = Math.max(-1, Math.min(1, sample))
      this.block[this.filled++] = clamped < 0 ? clamped * 0x8000 : clamped * 0x7fff
      if (this.filled === BLOCK_SAMPLES) {
        this.port.postMessage(this.block.buffer, [this.block.buffer])
        this.block = new Int16Array(BLOCK_SAMPLES)
        this.filled = 0
      }
    }
    return true
  }
}

registerProcessor('pcm-processor', PcmProcessor)
