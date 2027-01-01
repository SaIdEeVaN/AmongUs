// Web Audio API futuristic sound synthesizer.
// Zero external audio asset failures, respects user interaction unlock, mute, and volume.

class AudioService {
  constructor() {
    this.ctx = null;
    this.unlocked = false;
    this.enabled = false;
    this.volume = 0.55;
    this.lastPlayed = {};
  }

  ensureContext() {
    if (typeof window === 'undefined') return null;
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx) return null;
    if (!this.ctx) {
      this.ctx = new AudioCtx();
    }
    if (this.ctx.state === 'suspended' && this.unlocked) {
      this.ctx.resume().catch(() => {});
    }
    return this.ctx;
  }

  unlock() {
    this.unlocked = true;
    const ctx = this.ensureContext();
    if (ctx && ctx.state === 'suspended') {
      ctx.resume().catch(() => {});
    }
  }

  setEnabled(enabled) {
    this.enabled = Boolean(enabled);
    if (this.enabled) this.unlock();
  }

  setVolume(vol) {
    this.volume = Math.max(0, Math.min(1, Number(vol)));
  }

  playTone(freq, duration, { type = 'sine', gain = 0.15, startOffset = 0, slideTo = null } = {}) {
    if (!this.enabled || !this.unlocked || this.volume <= 0.001) return;
    const ctx = this.ensureContext();
    if (!ctx) return;

    const now = ctx.currentTime + startOffset;
    const osc = ctx.createOscillator();
    const amp = ctx.createGain();

    osc.type = type;
    osc.frequency.setValueAtTime(freq, now);
    if (slideTo !== null) {
      osc.frequency.exponentialRampToValueAtTime(Math.max(20, slideTo), now + duration);
    }

    const peak = Math.max(0.0001, gain * this.volume);
    amp.gain.setValueAtTime(0.0001, now);
    amp.gain.linearRampToValueAtTime(peak, now + 0.012);
    amp.gain.exponentialRampToValueAtTime(0.0001, now + duration);

    osc.connect(amp);
    amp.connect(ctx.destination);
    osc.start(now);
    osc.stop(now + duration + 0.02);
  }

  shouldThrottle(key, minGapMs = 65) {
    const now = Date.now();
    if (this.lastPlayed[key] && now - this.lastPlayed[key] < minGapMs) return true;
    this.lastPlayed[key] = now;
    return false;
  }

  play(sfxName) {
    if (!this.enabled || !this.unlocked) return;
    if (this.shouldThrottle(sfxName, sfxName === 'countdown' ? 250 : 65)) return;

    try {
      switch (sfxName) {
        case 'click':
          this.playTone(920, 0.055, { type: 'triangle', gain: 0.12, slideTo: 1320 });
          this.playTone(460, 0.04, { type: 'sine', gain: 0.07, startOffset: 0.01 });
          break;
        case 'navigate':
          this.playTone(420, 0.09, { type: 'sine', gain: 0.09, slideTo: 680 });
          this.playTone(720, 0.11, { type: 'triangle', gain: 0.06, startOffset: 0.05, slideTo: 980 });
          break;
        case 'notify':
          this.playTone(660, 0.09, { type: 'sine', gain: 0.11 });
          this.playTone(990, 0.15, { type: 'sine', gain: 0.11, startOffset: 0.08 });
          break;
        case 'alarm':
          this.playTone(540, 0.22, { type: 'sawtooth', gain: 0.12, slideTo: 310 });
          this.playTone(540, 0.22, { type: 'sawtooth', gain: 0.12, startOffset: 0.26, slideTo: 290 });
          this.playTone(180, 0.48, { type: 'square', gain: 0.07, startOffset: 0.02 });
          break;
        case 'countdown':
          this.playTone(880, 0.08, { type: 'square', gain: 0.08 });
          break;
        case 'approve':
          this.playTone(523.25, 0.09, { type: 'triangle', gain: 0.12 });
          this.playTone(659.25, 0.09, { type: 'triangle', gain: 0.12, startOffset: 0.07 });
          this.playTone(783.99, 0.18, { type: 'sine', gain: 0.13, startOffset: 0.14 });
          break;
        case 'reject':
          this.playTone(280, 0.14, { type: 'sawtooth', gain: 0.11, slideTo: 185 });
          this.playTone(195, 0.2, { type: 'sawtooth', gain: 0.11, startOffset: 0.12, slideTo: 130 });
          break;
        case 'reveal':
          this.playTone(196, 0.45, { type: 'sawtooth', gain: 0.09, slideTo: 110 });
          this.playTone(392, 0.25, { type: 'triangle', gain: 0.11, startOffset: 0.15, slideTo: 587.33 });
          this.playTone(784, 0.42, { type: 'sine', gain: 0.14, startOffset: 0.34, slideTo: 1046 });
          break;
        case 'victory': {
          const notes = [523.25, 659.25, 783.99, 1046.5];
          notes.forEach((n, idx) => {
            this.playTone(n, idx === notes.length - 1 ? 0.55 : 0.14, {
              type: 'triangle',
              gain: 0.14,
              startOffset: idx * 0.11,
            });
          });
          this.playTone(261.63, 0.65, { type: 'sine', gain: 0.09, startOffset: 0.32 });
          break;
        }
        default:
          this.playTone(760, 0.06, { type: 'sine', gain: 0.08 });
      }
    } catch {
      // Gracefully ignore audio errors on restricted devices
    }
  }
}

export const audioService = new AudioService();
