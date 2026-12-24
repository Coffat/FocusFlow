export type WorkspaceSceneId =
  | 'architectural'
  | 'lofi-night'
  | 'rain'
  | 'cafe'
  | 'library';

export type SoundChannelId = 'rain' | 'cafe' | 'brown' | 'white' | 'fireplace';

export interface SoundChannelState {
  id: SoundChannelId;
  label: string;
  active: boolean;
  volume: number; // 0..1
}
