export type SoundCue =
  | 'click'
  | 'taskComplete'
  | 'sabotage'
  | 'emergency'
  | 'roleCrewmate'
  | 'roleImpostor'
  | 'vote'
  | 'elimination'
  | 'victory'
  | 'clue'
  | 'ok'
  | 'err'
  | 'blip'
  | 'hush'
  | 'reveal'
  | 'alarm'
  | 'win'
  | 'eject';

class WebAudioGameSynth {
  private ctx: AudioContext | null = null;
  private ambientOsc: OscillatorNode | null = null;
  private ambientGain: GainNode | null = null;
  private volume = 0.45;
  private muted = false;

  private ensureContext(): AudioContext | null {
    if (typeof window === 'undefined') return null;
    // Browsers refuse sound before the first click or key press, and log a warning for each try.
    if (navigator.userActivation && !navigator.userActivation.hasBeenActive) return null;
    const AudioCtx =
      window.AudioContext ||
      (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
    if (!AudioCtx) return null;

    if (!this.ctx) {
      this.ctx = new AudioCtx();
    }
    if (this.ctx.state === 'suspended') {
      void this.ctx.resume();
    }
    return this.ctx;
  }

  public setMuted(muted: boolean) {
    this.muted = muted;
    if (this.ambientGain && this.ctx) {
      this.ambientGain.gain.setTargetAtTime(muted ? 0 : this.volume * 0.05, this.ctx.currentTime, 0.08);
    }
  }

  public setVolume(vol: number) {
    this.volume = Math.max(0, Math.min(1, vol));
    if (this.ambientGain && this.ctx && !this.muted) {
      this.ambientGain.gain.setTargetAtTime(this.volume * 0.05, this.ctx.currentTime, 0.08);
    }
  }

  public setAmbient(enabled: boolean) {
    if (!enabled) {
      if (this.ambientOsc) {
        try {
          this.ambientOsc.stop();
          this.ambientOsc.disconnect();
        } catch {
          // ignore
        }
        this.ambientOsc = null;
        this.ambientGain = null;
      }
      return;
    }
    const ctx = this.ensureContext();
    if (!ctx || this.ambientOsc) return;

    const osc = ctx.createOscillator();
    const filter = ctx.createBiquadFilter();
    const gain = ctx.createGain();

    osc.type = 'triangle';
    osc.frequency.value = 62;
    filter.type = 'lowpass';
    filter.frequency.value = 140;
    gain.gain.value = this.muted ? 0 : this.volume * 0.05;

    osc.connect(filter);
    filter.connect(gain);
    gain.connect(ctx.destination);
    osc.start();

    this.ambientOsc = osc;
    this.ambientGain = gain;
  }

  private playTone(
    freq: number,
    duration: number,
    type: OscillatorType = 'sine',
    delay = 0,
    gainScale = 0.2,
    endFreq?: number,
  ) {
    if (this.muted) return;
    const ctx = this.ensureContext();
    if (!ctx) return;

    const start = ctx.currentTime + delay;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();

    osc.type = type;
    osc.frequency.setValueAtTime(freq, start);
    if (endFreq) {
      osc.frequency.exponentialRampToValueAtTime(Math.max(20, endFreq), start + duration);
    }

    const peak = Math.max(0.001, this.volume * gainScale);
    gain.gain.setValueAtTime(0.0001, start);
    gain.gain.linearRampToValueAtTime(peak, start + 0.015);
    gain.gain.exponentialRampToValueAtTime(0.0001, start + duration);

    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start(start);
    osc.stop(start + duration + 0.02);
  }

  public play(cue: SoundCue) {
    if (this.muted) return;

    switch (cue) {
      case 'click':
      case 'blip':
        this.playTone(540, 0.06, 'triangle', 0, 0.14, 320);
        break;
      case 'ok':
      case 'taskComplete':
        this.playTone(523.25, 0.12, 'triangle', 0, 0.2);
        this.playTone(659.25, 0.12, 'triangle', 0.09, 0.22);
        this.playTone(783.99, 0.22, 'sine', 0.18, 0.25);
        break;
      case 'err':
        this.playTone(210, 0.14, 'sawtooth', 0, 0.14, 150);
        break;
      case 'sabotage':
      case 'alarm':
        this.playTone(195, 0.24, 'sawtooth', 0, 0.14, 155);
        this.playTone(170, 0.28, 'sawtooth', 0.28, 0.14, 130);
        break;
      case 'emergency':
        this.playTone(620, 0.16, 'square', 0, 0.12);
        this.playTone(440, 0.24, 'square', 0.18, 0.12);
        break;
      case 'hush':
        this.playTone(260, 0.3, 'sine', 0, 0.15, 190);
        break;
      case 'reveal':
      case 'roleCrewmate':
        this.playTone(392, 0.28, 'sine', 0, 0.18);
        this.playTone(523.25, 0.35, 'triangle', 0.1, 0.18);
        this.playTone(783.99, 0.45, 'sine', 0.2, 0.18);
        break;
      case 'roleImpostor':
        this.playTone(130.8, 0.45, 'sawtooth', 0, 0.16, 98);
        this.playTone(185, 0.42, 'triangle', 0.08, 0.14, 146);
        break;
      case 'vote':
        this.playTone(460, 0.09, 'sine', 0, 0.18, 680);
        break;
      case 'eject':
      case 'elimination':
        this.playTone(320, 0.55, 'sine', 0, 0.18, 110);
        this.playTone(160, 0.55, 'triangle', 0.18, 0.12, 75);
        break;
      case 'win':
      case 'victory':
        this.playTone(523.25, 0.14, 'triangle', 0, 0.2);
        this.playTone(659.25, 0.14, 'triangle', 0.11, 0.2);
        this.playTone(783.99, 0.14, 'triangle', 0.22, 0.22);
        this.playTone(1046.5, 0.38, 'sine', 0.33, 0.24);
        break;
      case 'clue':
        this.playTone(660, 0.14, 'sine', 0, 0.16);
        this.playTone(880, 0.22, 'sine', 0.12, 0.18);
        break;
    }
  }
}

export const gameSynth = new WebAudioGameSynth();
