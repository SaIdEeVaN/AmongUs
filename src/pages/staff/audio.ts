import { gameSynth, SoundCue } from '@/utils/soundEngine';

export const audio = {
  play(cue: SoundCue) {
    gameSynth.play(cue);
  },
};
