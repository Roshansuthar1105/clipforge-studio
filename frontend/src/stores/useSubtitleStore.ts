import { create } from 'zustand';
import type { SubtitleCue, SubtitleStyle, SubtitleWord, TextOverlayConfig } from '../types';
import { apiClient, showToast } from '../api/client';
import {
  escapeRegExp,
  extractFolderPathFromClipUrl,
  normalizeSubtitleStyle,
  normalizeWordTimings,
  syncCueWords,
} from '../utils/clipUtils';

let activeSubtitlePollTimer: ReturnType<typeof setInterval> | null = null;
function clearSubtitlePollTimer() {
  if (activeSubtitlePollTimer !== null) {
    clearInterval(activeSubtitlePollTimer);
    activeSubtitlePollTimer = null;
  }
}

const ACTIVE_SUBTITLE_JOB_KEY = 'clipforge_active_subtitle_job';
function persistActiveSubtitleJobId(jobId: string | null) {
  try {
    if (jobId) {
      localStorage.setItem(ACTIVE_SUBTITLE_JOB_KEY, jobId);
    } else {
      localStorage.removeItem(ACTIVE_SUBTITLE_JOB_KEY);
    }
  } catch {}
}

function getPersistedSubtitleJobId(): string | null {
  try {
    return localStorage.getItem(ACTIVE_SUBTITLE_JOB_KEY);
  } catch {
    return null;
  }
}

export const STYLE_PRESETS: Record<string, Partial<SubtitleStyle>> = {
  hormozi: {
    preset_name: 'hormozi',
    font_family: 'Verdana',
    font_size: 64,
    text_color: '#FFFFFF',
    primary_color: '#FFFFFF',
    highlight_color: '#4B9FF5',
    highlight_style: 'pop',
    outline_color: '#000000',
    outline_width: 0,
    shadow_depth: 1.5,
    uppercase: true,
  },
  devin: {
    preset_name: 'devin',
    font_family: 'Arial Black',
    font_size: 48,
    text_color: '#FFFFFF',
    primary_color: '#FFFFFF',
    highlight_color: '#06B6D4', // Electric Cyan
    highlight_style: 'pop',
    outline_color: '#000000',
    outline_width: 3,
    shadow_depth: 1.5,
    uppercase: true,
  },
  beast: {
    preset_name: 'beast',
    font_family: 'Arial Black',
    font_size: 50,
    text_color: '#FFFFFF',
    primary_color: '#FFFFFF',
    highlight_color: '#EF4444', // Punchy Red
    highlight_style: 'pop',
    outline_color: '#000000',
    outline_width: 3.5,
    shadow_depth: 1.5,
    uppercase: true,
  },
  neon: {
    preset_name: 'neon',
    font_family: 'Arial Black',
    font_size: 46,
    text_color: '#22C55E', // Glowing Green
    primary_color: '#22C55E',
    highlight_color: '#EC4899', // Bright Pink
    highlight_style: 'color',
    outline_color: '#052e16',
    outline_width: 3,
    shadow_depth: 1.5,
    uppercase: true,
  },
  minimal: {
    preset_name: 'minimal',
    font_family: 'Segoe UI',
    font_size: 44,
    text_color: '#FFFFFF',
    primary_color: '#FFFFFF',
    highlight_color: '#93C5FD', // Soft Blue
    highlight_style: 'color',
    outline_color: '#1E293B',
    outline_width: 2,
    shadow_depth: 1.0,
    uppercase: false,
  },
};

export const DEFAULT_STYLE: SubtitleStyle = {
  preset_name: 'hormozi',
  font_family: 'Verdana',
  font_size: 64,
  text_color: '#FFFFFF',
  primary_color: '#FFFFFF',
  highlight_color: '#4B9FF5',
  highlight_mode: 'active_word',
  highlight_style: 'pop',
  outline_color: '#000000',
  outline_width: 0,
  shadow_depth: 1.5,
  position_preset: 'safe',
  position_percent: 79,
  position_y: 1517, // 79% of 1920
  uppercase: true,
  text_transform: 'uppercase',
  words_per_screen: 3,
};

export const DEFAULT_OVERLAY: TextOverlayConfig = {
  text: '',
  start_time: 0,
  end_time: 0,
  apply_to_whole: true,
  position_preset: 'safe_top',
  position_y_pct: 16,
  alignment: 'center',
  font_family: 'Outfit',
  font_size: 64,
  text_color: '#FFFFFF',
  text_transform: 'uppercase',
  outline_color: '#000000',
  outline_width: 0,
  box_style: 'none',
  box_color: '#000000',
  box_opacity: 0.65,
};

interface SubtitleState {
  modalOpen: boolean;
  clipName: string;
  clipUrl: string;
  isGroupMode: boolean;
  folderPath: string;
  groupClipsCount: number;

  cues: SubtitleCue[];
  caption: string;
  style: SubtitleStyle;
  overlay: TextOverlayConfig;
  overlayPromptOpen: boolean;
  currentTime: number;
  duration: number;
  isPlaying: boolean;
  showSafeZones: boolean;
  activeTab: 'bulk' | 'cues' | 'overlay';

  findWord: string;
  replaceWord: string;

  isBurning: boolean;
  isPaused: boolean;
  isFailed: boolean;
  burnProgress: number;
  currentClipProgress: number;
  currentClipIndex: number;
  totalClips: number;
  currentClipName: string;
  activeSubtitleJobId: string | null;
  activeSubtitleJobName: string | null;
  burnStageMsg: string;

  // Actions
  openSubtitleStudio: (clipName: string, clipUrl: string, groupOptions?: { folderPath: string; count: number }) => Promise<void>;
  closeSubtitleStudio: () => void;
  setCurrentTime: (time: number) => void;
  setDuration: (duration: number) => void;
  setIsPlaying: (playing: boolean) => void;
  toggleSafeZones: () => void;
  setActiveTab: (tab: 'bulk' | 'cues' | 'overlay') => void;
  startSubtitleJobPolling: (jobId: string, jobLabel?: string) => void;
  cancelSubtitleJob: () => Promise<boolean>;
  pauseSubtitleJob: () => Promise<boolean>;
  resumeSubtitleJob: () => Promise<boolean>;
  retrySubtitleJob: () => Promise<boolean>;
  dismissSubtitleJob: () => void;

  setOverlayValue: (key: keyof TextOverlayConfig, val: any) => void;
  setOverlayPreset: (preset: 'top' | 'safe_top' | 'center' | 'safe_bottom' | 'bottom') => void;
  setOverlayToPlayhead: (field: 'start' | 'end') => void;
  setOverlayPromptOpen: (open: boolean) => void;
  burnTextOverlay: (scope: 'current' | 'folder') => Promise<boolean>;

  applyPreset: (presetName: string) => void;
  setStyleValue: (key: keyof SubtitleStyle, value: any) => void;
  setPositionPreset: (preset: 'top' | 'middle' | 'safe' | 'bottom') => void;
  setPositionPercent: (percent: number) => void;
  setPositionY: (y: number) => void;

  updateCueText: (index: number, text: string) => void;
  updateCueTiming: (index: number, field: 'start' | 'end', val: number) => void;
  toggleWordHighlight: (cueIndex: number, wordIndex: number) => void;
  toggleCueHighlightAll: (cueIndex: number) => void;
  addCue: () => void;
  deleteCue: (index: number) => void;
  shiftAllCues: (seconds: number) => void;
  bulkFindAndReplace: () => void;
  rechunkWordsPerScreen: (wordsCount: number) => void;

  convertToHinglish: () => Promise<void>;
  translateToEnglish: () => Promise<void>;
  autoSyncSubtitles: () => Promise<void>;
  setCaption: (caption: string) => void;
  downloadSubtitles: (format: 'srt' | 'ass') => void;
  burnSubtitlesToVideo: () => Promise<boolean>;
  burnGroupSubtitles: () => Promise<boolean>;
  saveDraft: () => Promise<void>;
}

let savedClipData: { clipName: string; clipUrl: string; folderPath?: string; groupClipsCount?: number } | null = null;
try {
  const stored = sessionStorage.getItem('clipforge_active_subtitle_clip');
  if (stored) savedClipData = JSON.parse(stored);
} catch {}

export const useSubtitleStore = create<SubtitleState>((set, get) => ({
  modalOpen: false,
  clipName: savedClipData?.clipName || '',
  clipUrl: savedClipData?.clipUrl || '',
  isGroupMode: Boolean(savedClipData?.folderPath),
  folderPath:
    savedClipData?.folderPath ||
    extractFolderPathFromClipUrl(savedClipData?.clipUrl || ''),
  groupClipsCount: savedClipData?.groupClipsCount || 0,

  cues: [],
  caption: '',
  style: { ...DEFAULT_STYLE },
  overlay: { ...DEFAULT_OVERLAY },
  overlayPromptOpen: false,
  currentTime: 0,
  duration: 0,
  isPlaying: false,
  showSafeZones: false,
  activeTab: 'bulk',

  findWord: '',
  replaceWord: '',

  isBurning: false,
  isPaused: false,
  isFailed: false,
  burnProgress: 0,
  currentClipProgress: 0,
  currentClipIndex: 1,
  totalClips: 1,
  currentClipName: '',
  activeSubtitleJobId: getPersistedSubtitleJobId(),
  activeSubtitleJobName: null,
  burnStageMsg: '',

  dismissSubtitleJob: () => {
    clearSubtitlePollTimer();
    persistActiveSubtitleJobId(null);
    set({
      activeSubtitleJobId: null,
      activeSubtitleJobName: null,
      isBurning: false,
      isPaused: false,
      isFailed: false,
      burnProgress: 0,
      currentClipProgress: 0,
      burnStageMsg: '',
    });
  },

  cancelSubtitleJob: async () => {
    const targetId = get().activeSubtitleJobId;
    if (!targetId) return false;
    try {
      await apiClient.cancelSubtitleJob(targetId);
      clearSubtitlePollTimer();
      persistActiveSubtitleJobId(null);
      set({
        isBurning: false,
        isPaused: false,
        isFailed: false,
        activeSubtitleJobId: null,
        activeSubtitleJobName: null,
        burnProgress: 0,
        currentClipProgress: 0,
        burnStageMsg: 'Subtitle burn cancelled.',
      });
      showToast('Subtitle burn cancelled.', 'warning');
      window.dispatchEvent(new CustomEvent('clipforge:refresh-jobs'));
      return true;
    } catch {
      showToast('Failed to cancel subtitle job', 'error');
      return false;
    }
  },

  pauseSubtitleJob: async () => {
    const targetId = get().activeSubtitleJobId;
    if (!targetId) return false;
    try {
      await apiClient.pauseSubtitleJob(targetId);
      clearSubtitlePollTimer();
      set({
        isBurning: false,
        isPaused: true,
        isFailed: false,
        burnStageMsg: 'Subtitle mounting paused.',
      });
      showToast('Subtitle job paused at current stage', 'info');
      window.dispatchEvent(new CustomEvent('clipforge:refresh-jobs'));
      return true;
    } catch {
      showToast('Failed to pause subtitle job', 'error');
      return false;
    }
  },

  resumeSubtitleJob: async () => {
    const targetId = get().activeSubtitleJobId;
    if (!targetId) return false;
    try {
      await apiClient.resumeSubtitleJob(targetId);
      showToast('Resuming subtitle job...', 'success');
      get().startSubtitleJobPolling(targetId, get().activeSubtitleJobName || undefined);
      window.dispatchEvent(new CustomEvent('clipforge:refresh-jobs'));
      return true;
    } catch {
      showToast('Failed to resume subtitle job', 'error');
      return false;
    }
  },

  retrySubtitleJob: async () => {
    const targetId = get().activeSubtitleJobId;
    if (!targetId) return false;
    try {
      await apiClient.retrySubtitleJob(targetId);
      showToast('Retrying subtitle job from last failed stage...', 'info');
      get().startSubtitleJobPolling(targetId, get().activeSubtitleJobName || undefined);
      window.dispatchEvent(new CustomEvent('clipforge:refresh-jobs'));
      return true;
    } catch {
      showToast('Failed to retry subtitle job', 'error');
      return false;
    }
  },

  startSubtitleJobPolling: (jobId: string, jobLabel?: string) => {
    clearSubtitlePollTimer();
    persistActiveSubtitleJobId(jobId);
    set((state) => ({
      activeSubtitleJobId: jobId,
      activeSubtitleJobName: jobLabel || state.activeSubtitleJobName || 'Subtitle Burn',
      isBurning: true,
      isPaused: false,
      isFailed: false,
    }));

    let errorStreak = 0;
    const pollOnce = async () => {
      try {
        const job = await apiClient.getSubtitleJob(jobId);
        errorStreak = 0;
        const jobTitle = job.folder_name || job.clip_name || job.current_clip || jobLabel || 'Subtitle Burn';
        const isGroup = (job.total_clips || 1) > 1;
        set({
          burnProgress: job.progress || 0,
          currentClipProgress: job.current_clip_progress ?? job.progress ?? 0,
          currentClipIndex: job.current_clip_index || 1,
          totalClips: job.total_clips || 1,
          currentClipName: job.current_clip || job.clip_name || '',
          activeSubtitleJobName: jobTitle,
          burnStageMsg: job.stage_msg || job.message || `Mounting subtitles to ${jobTitle}...`,
        });

        if (job.status === 'completed') {
          clearSubtitlePollTimer();
          persistActiveSubtitleJobId(null);
          set({ isBurning: false, isPaused: false, isFailed: false, burnProgress: 100, currentClipProgress: 100, burnStageMsg: job.stage_msg || 'Done!' });
          showToast(
            isGroup
              ? `Subtitles mounted to all reels in '${jobTitle}'!`
              : 'Subtitles & text overlay burned into video successfully!',
            'success'
          );
          if (!isGroup && get().clipUrl && (!job.clip_name || get().clipName === job.clip_name)) {
            set((state) => ({ clipUrl: `${state.clipUrl.split('?')[0]}?t=${Date.now()}` }));
          }
          window.dispatchEvent(new CustomEvent('clipforge:refresh-library'));
          window.dispatchEvent(new CustomEvent('clipforge:refresh-jobs'));
        } else if (job.status === 'paused') {
          clearSubtitlePollTimer();
          set({ isBurning: false, isPaused: true, isFailed: false });
          window.dispatchEvent(new CustomEvent('clipforge:refresh-jobs'));
        } else if (job.status === 'cancelled') {
          clearSubtitlePollTimer();
          persistActiveSubtitleJobId(null);
          set({ isBurning: false, isPaused: false, isFailed: false, activeSubtitleJobId: null, burnProgress: 0 });
          window.dispatchEvent(new CustomEvent('clipforge:refresh-jobs'));
        } else if (job.status === 'error' || job.status === 'failed' || job.status === 'partial') {
          clearSubtitlePollTimer();
          set({ isBurning: false, isPaused: false, isFailed: true });
          showToast(job.error || 'Subtitle burn failed', 'error');
          window.dispatchEvent(new CustomEvent('clipforge:refresh-jobs'));
        }
      } catch (err: any) {
        errorStreak += 1;
        if (err?.response?.status === 404 || errorStreak >= 5) {
          clearSubtitlePollTimer();
          persistActiveSubtitleJobId(null);
          set({ isBurning: false, isPaused: false, isFailed: false, activeSubtitleJobId: null });
        }
      }
    };

    void pollOnce();
    activeSubtitlePollTimer = setInterval(pollOnce, 1000);
  },

  openSubtitleStudio: async (clipName, clipUrl, groupOptions) => {
    const resolvedFolder = groupOptions?.folderPath || extractFolderPathFromClipUrl(clipUrl);
    try {
      sessionStorage.setItem(
        'clipforge_active_subtitle_clip',
        JSON.stringify({
          clipName,
          clipUrl,
          folderPath: resolvedFolder,
          groupClipsCount: groupOptions?.count || 0,
        })
      );
    } catch {}

    set({
      modalOpen: true,
      clipName,
      clipUrl,
      isGroupMode: !!groupOptions,
      folderPath: resolvedFolder,
      groupClipsCount: groupOptions?.count || 0,
      currentTime: 0,
      isPlaying: false,
      isBurning: false,
      burnProgress: 0,
      burnStageMsg: '',
      overlayPromptOpen: false,
    });

    try {
      const data = await apiClient.getClipSubtitles(clipName);
      let loadedOverlay = { ...DEFAULT_OVERLAY };
      if (data && data.overlays && data.overlays.length > 0) {
        loadedOverlay = { ...DEFAULT_OVERLAY, ...data.overlays[0] };
      }
      const loadedCues = data?.cues || [];
      const loadedCaption = data?.caption || loadedCues.map((c: any) => c.text).join(' ');
      const rawStyles: any = data?.styles || data?.style || {};
      const normalizedStyle = normalizeSubtitleStyle(rawStyles, DEFAULT_STYLE);

      set({
        cues: loadedCues,
        caption: loadedCaption,
        style: normalizedStyle,
        overlay: loadedOverlay,
        clipUrl: data?.clean_url || clipUrl,
      });
    } catch {
      showToast('Could not load existing subtitles. Creating blank session.', 'info');
      set({ cues: [], caption: '', overlay: { ...DEFAULT_OVERLAY } });
    }
  },

  closeSubtitleStudio: () => {
    try {
      sessionStorage.removeItem('clipforge_active_subtitle_clip');
    } catch {}
    set({
      modalOpen: false,
      clipName: '',
      clipUrl: '',
      cues: [],
      caption: '',
      isPlaying: false,
      overlayPromptOpen: false,
    });
  },
  setCurrentTime: (time) => set({ currentTime: time }),
  setDuration: (dur) => set((state) => ({
    duration: dur,
    overlay: state.overlay.end_time === 0 ? { ...state.overlay, end_time: dur } : state.overlay,
  })),
  setIsPlaying: (playing) => set({ isPlaying: playing }),
  toggleSafeZones: () => set((state) => ({ showSafeZones: !state.showSafeZones })),
  setActiveTab: (tab) => set({ activeTab: tab }),

  setOverlayValue: (key, val) => set((state) => ({
    overlay: { ...state.overlay, [key]: val },
  })),

  setOverlayPreset: (preset) => {
    let pct = 14;
    if (preset === 'top') pct = 10;
    else if (preset === 'safe_top') pct = 16;
    else if (preset === 'center') pct = 50;
    else if (preset === 'safe_bottom') pct = 80;
    else if (preset === 'bottom') pct = 88;

    set((state) => ({
      overlay: {
        ...state.overlay,
        position_preset: preset,
        position_y_pct: pct,
      },
    }));
  },

  setOverlayToPlayhead: (field) => {
    const cur = get().currentTime;
    set((state) => ({
      overlay: {
        ...state.overlay,
        apply_to_whole: false,
        [field === 'start' ? 'start_time' : 'end_time']: Math.round(cur * 100) / 100,
      },
    }));
  },

  setOverlayPromptOpen: (open) => set({ overlayPromptOpen: open }),

  burnTextOverlay: async (scope) => {
    const { overlay, burnGroupSubtitles, burnSubtitlesToVideo } = get();
    if (!overlay.text.trim()) {
      showToast('Please enter text for the overlay', 'warning');
      return false;
    }
    set({ overlayPromptOpen: false });
    if (scope === 'folder') {
      return burnGroupSubtitles();
    } else {
      return burnSubtitlesToVideo();
    }
  },

  applyPreset: (presetName) => {
    const preset = STYLE_PRESETS[presetName];
    if (!preset) return;
    set((state) => {
      const nextUppercase = preset.uppercase !== undefined ? preset.uppercase : state.style.uppercase;
      const nextTextColor = preset.text_color || state.style.text_color;
      return {
        style: {
          ...state.style,
          ...preset,
          preset_name: presetName,
          primary_color: preset.primary_color || nextTextColor,
          uppercase: nextUppercase,
          text_transform: nextUppercase ? 'uppercase' : 'none',
        },
      };
    });
    showToast(`Applied "${presetName.toUpperCase()}" caption style`, 'info');
  },

  setStyleValue: (key, value) => {
    set((state) => {
      const updates: Partial<SubtitleStyle> = { [key]: value } as Partial<SubtitleStyle>;
      if (key === 'uppercase') {
        updates.text_transform = value ? 'uppercase' : 'none';
      } else if (key === 'text_color') {
        updates.primary_color = String(value);
      } else if (key === 'primary_color') {
        updates.text_color = String(value);
      }
      return { style: { ...state.style, ...updates } };
    });
  },

  setPositionPreset: (preset) => {
    let pct = 83;
    if (preset === 'top') pct = 20;
    else if (preset === 'middle') pct = 50;
    else if (preset === 'safe') pct = 83;
    else if (preset === 'bottom') pct = 88;

    const y = Math.round((pct / 100) * 1920);
    set((state) => ({
      style: {
        ...state.style,
        position_preset: preset,
        position_percent: pct,
        position_y: y,
      },
    }));
  },

  setPositionPercent: (percent) => {
    const y = Math.round((percent / 100) * 1920);
    set((state) => ({
      style: {
        ...state.style,
        position_percent: percent,
        position_y: y,
      },
    }));
  },

  setPositionY: (y) => {
    const pct = Math.round((y / 1920) * 100);
    set((state) => ({
      style: {
        ...state.style,
        position_y: y,
        position_percent: pct,
      },
    }));
  },

  updateCueText: (index, text) => {
    set((state) => {
      const next = [...state.cues];
      const target = next[index];
      if (target) {
        next[index] = {
          ...target,
          text,
          words: syncCueWords(text, target.start, target.end, target.words),
        };
      }
      return { cues: next };
    });
  },

  updateCueTiming: (index, field, val) => {
    set((state) => {
      const next = [...state.cues];
      const target = next[index];
      if (target) {
        const clamped = Math.max(0, val);
        const newStart = field === 'start' ? clamped : target.start;
        const newEnd = field === 'end' ? Math.max(newStart + 0.1, clamped) : Math.max(newStart + 0.1, target.end);
        next[index] = {
          ...target,
          start: newStart,
          end: newEnd,
          words: syncCueWords(target.text, newStart, newEnd, target.words),
        };
      }
      return { cues: next };
    });
  },

  toggleWordHighlight: (cueIndex, wordIndex) => {
    set((state) => ({
      cues: state.cues.map((cue, idx) => {
        if (idx !== cueIndex) return cue;
        const words = cue.words && cue.words.length > 0 ? cue.words : syncCueWords(cue.text, cue.start, cue.end);
        if (!words[wordIndex]) return cue;
        return {
          ...cue,
          words: words.map((w, wIdx) =>
            wIdx === wordIndex ? { ...w, is_highlighted: !w.is_highlighted } : w
          ),
        };
      }),
    }));
  },

  toggleCueHighlightAll: (cueIndex) => {
    set((state) => ({
      cues: state.cues.map((cue, idx) => {
        if (idx !== cueIndex) return cue;
        const words = cue.words && cue.words.length > 0 ? cue.words : syncCueWords(cue.text, cue.start, cue.end);
        const anyOn = words.some((w) => w.is_highlighted);
        return {
          ...cue,
          words: words.map((w) => ({ ...w, is_highlighted: !anyOn })),
        };
      }),
    }));
  },

  addCue: () => {
    set((state) => {
      const last = state.cues[state.cues.length - 1];
      const start = last ? last.end + 0.1 : 0;
      const end = start + 2.5;
      const text = 'New subtitle caption';
      const newCue: SubtitleCue = {
        index: state.cues.length + 1,
        start,
        end,
        text,
        words: syncCueWords(text, start, end),
      };
      return { cues: [...state.cues, newCue] };
    });
  },

  deleteCue: (index) => {
    set((state) => ({
      cues: state.cues.filter((_, i) => i !== index),
    }));
  },

  shiftAllCues: (seconds) => {
    set((state) => ({
      cues: state.cues.map((c) => {
        const nextStart = Math.max(0, +(c.start + seconds).toFixed(3));
        const nextEnd = Math.max(nextStart + 0.1, +(c.end + seconds).toFixed(3));
        const nextWords = c.words
          ? c.words.map((w) => {
              const ws = Math.max(0, +(w.start + seconds).toFixed(3));
              return {
                ...w,
                start: ws,
                end: Math.max(ws + 0.05, +(w.end + seconds).toFixed(3)),
              };
            })
          : undefined;
        return {
          ...c,
          start: nextStart,
          end: nextEnd,
          words: nextWords,
        };
      }),
    }));
    showToast(`Shifted all subtitles by ${seconds > 0 ? '+' : ''}${seconds}s`, 'info');
  },

  bulkFindAndReplace: () => {
    const { findWord, replaceWord, cues } = get();
    if (!findWord) return;
    const regex = new RegExp(escapeRegExp(findWord), 'gi');
    let count = 0;
    const next = cues.map((cue) => {
      const newText = cue.text.replace(regex, () => {
        count++;
        return replaceWord;
      });
      if (newText === cue.text) return cue;
      return {
        ...cue,
        text: newText,
        words: syncCueWords(newText, cue.start, cue.end, cue.words),
      };
    });
    set({ cues: next, findWord: '', replaceWord: '' });
    showToast(`Replaced ${count} occurrences`, 'success');
  },

  rechunkWordsPerScreen: (wordsCount) => {
    set((state) => {
      const rawWords: SubtitleWord[] = [];
      state.cues.forEach((cue) => {
        if (cue.words && cue.words.length > 0) {
          rawWords.push(...cue.words);
        } else {
          rawWords.push(...syncCueWords(cue.text, cue.start, cue.end));
        }
      });

      const allWords = normalizeWordTimings(rawWords);
      const newCues: SubtitleCue[] = [];
      let current: SubtitleWord[] = [];

      const endsPhrase = (w: SubtitleWord, next?: SubtitleWord) =>
        /[.!?:—]$/.test(w.word.trim()) || (next !== undefined && next.start - w.end >= 0.4);

      for (let i = 0; i < allWords.length; i++) {
        const w = allWords[i];
        current.push(w);
        const nextW = allWords[i + 1];
        const afterNext = allWords[i + 2];
        const afterTwo = allWords[i + 3];

        let shouldBreak = false;
        if (current.length >= wordsCount) {
          shouldBreak = true;
        } else if (endsPhrase(w, nextW)) {
          shouldBreak = true;
        } else if (
          wordsCount >= 3 &&
          current.length === wordsCount - 1 &&
          nextW &&
          afterNext &&
          !endsPhrase(nextW, afterNext) &&
          (!afterTwo || endsPhrase(afterNext, afterTwo))
        ) {
          shouldBreak = true;
        }

        if (shouldBreak) {
          const st = current[0].start;
          let en = current[current.length - 1].end;
          if (nextW && nextW.start - en >= 0 && nextW.start - en < 0.3) {
            en = nextW.start;
          }
          newCues.push({
            index: newCues.length + 1,
            start: st,
            end: Math.max(st + 0.08, en),
            text: current.map((cw) => cw.word).join(' '),
            words: [...current],
          });
          current = [];
        }
      }

      if (current.length > 0) {
        const st = current[0].start;
        newCues.push({
          index: newCues.length + 1,
          start: st,
          end: Math.max(st + 0.08, current[current.length - 1].end),
          text: current.map((cw) => cw.word).join(' '),
          words: [...current],
        });
      }

      return {
        cues: newCues.length > 0 ? newCues : state.cues,
        style: { ...state.style, words_per_screen: wordsCount },
      };
    });
  },

  setCaption: (caption: string) => set({ caption }),

  downloadSubtitles: (format: 'srt' | 'ass') => {
    const { clipName } = get();
    if (!clipName) {
      showToast('No active clip selected', 'warning');
      return;
    }
    apiClient.downloadSubtitlesFile(clipName, format);
    showToast(`Downloading ${format.toUpperCase()} subtitles in Hinglish...`, 'info');
  },

  convertToHinglish: async () => {
    const { clipName, cues } = get();
    try {
      showToast('Converting speech transcript & captions to Hinglish via AI...', 'info');
      const res = await apiClient.hinglishSubtitles(clipName, { cues });
      if (res && res.cues) {
        const newCaption = res.caption || res.cues.map((c) => c.text).join(' ');
        set({
          cues: res.cues,
          caption: newCaption,
        });
        showToast('Converted Hindi text, transcript & captions into Hinglish!', 'success');
      }
    } catch (err: any) {
      showToast(err.response?.data?.detail || 'Failed to convert to Hinglish', 'error');
    }
  },

  translateToEnglish: async () => {
    const { clipName } = get();
    try {
      showToast('Translating subtitles to English via Whisper...', 'info');
      const res = await apiClient.translateSubtitles(clipName);
      if (res && res.cues) {
        const newCaption = res.caption || res.cues.map((c) => c.text).join(' ');
        set({
          cues: res.cues,
          caption: newCaption,
        });
        showToast('Translated subtitles & captions to English!', 'success');
      }
    } catch (err: any) {
      showToast(err.response?.data?.detail || 'Translation failed', 'error');
    }
  },

  autoSyncSubtitles: async () => {
    const { clipName } = get();
    if (!clipName) return;
    try {
      showToast('Auto-syncing subtitle timings with Whisper audio...', 'info');
      const res = await apiClient.autoSyncSubtitles(clipName);
      if (res && res.cues) {
        const newCaption = res.cues.map((c) => c.text).join(' ');
        set({
          cues: res.cues,
          caption: newCaption,
        });
        showToast('Subtitles synced with clip voice audio!', 'success');
      }
    } catch (err: any) {
      showToast(err.response?.data?.detail || 'Auto-sync failed', 'error');
    }
  },

  saveDraft: async () => {
    const { clipName, cues, style, overlay } = get();
    try {
      const overlays = overlay.text.trim() ? [overlay] : [];
      await apiClient.saveClipSubtitles(clipName, { cues, style, styles: style, overlays });
      showToast('Saved subtitle & overlay draft', 'success');
    } catch {
      showToast('Failed to save subtitles draft', 'error');
    }
  },

  burnSubtitlesToVideo: async () => {
    const { clipName, cues, style, overlay, startSubtitleJobPolling } = get();
    set({
      isBurning: true,
      burnProgress: 5,
      currentClipProgress: 5,
      currentClipIndex: 1,
      totalClips: 1,
      currentClipName: clipName,
      activeSubtitleJobName: clipName,
      burnStageMsg: `Starting background subtitle burn for ${clipName}...`,
    });
    try {
      const overlays = overlay.text.trim() ? [overlay] : [];
      const res = await apiClient.burnSubtitles(clipName, { cues, style, styles: style, overlays });
      if (!res?.job_id || res?.status === 'completed') {
        set({ isBurning: false, burnProgress: 100, currentClipProgress: 100, burnStageMsg: 'Done!' });
        showToast('Subtitles & text overlay burned into video successfully!', 'success');
        set((state) => ({ clipUrl: `${state.clipUrl.split('?')[0]}?t=${Date.now()}` }));
        window.dispatchEvent(new CustomEvent('clipforge:refresh-library'));
        window.dispatchEvent(new CustomEvent('clipforge:refresh-jobs'));
        return true;
      }

      showToast('Burning subtitles in background — you can continue browsing freely.', 'info');
      startSubtitleJobPolling(res.job_id, clipName);
      window.dispatchEvent(new CustomEvent('clipforge:refresh-jobs'));
      return true;
    } catch (err: any) {
      persistActiveSubtitleJobId(null);
      set({ isBurning: false, activeSubtitleJobId: null });
      showToast(err.response?.data?.detail || 'Failed to start burn process', 'error');
      return false;
    }
  },

  burnGroupSubtitles: async () => {
    const { folderPath, clipUrl, style, overlay, startSubtitleJobPolling } = get();
    const resolvedFolder = (folderPath || extractFolderPathFromClipUrl(clipUrl)).trim();
    if (!resolvedFolder) {
      showToast('Could not determine the clip folder path for batch mounting.', 'error');
      return false;
    }

    set({
      isBurning: true,
      burnProgress: 5,
      currentClipProgress: 0,
      activeSubtitleJobName: resolvedFolder,
      burnStageMsg: `Starting background subtitle mount for '${resolvedFolder}'...`,
    });
    try {
      const overlays = overlay.text.trim() ? [overlay] : [];
      const res = await apiClient.burnGroupSubtitles(resolvedFolder, { style, styles: style, overlays });
      showToast(`Mounting subtitles to ${res.total_clips || 'all'} reels in background!`, 'info');
      startSubtitleJobPolling(res.job_id, resolvedFolder);
      window.dispatchEvent(new CustomEvent('clipforge:refresh-jobs'));
      return true;
    } catch {
      persistActiveSubtitleJobId(null);
      set({ isBurning: false, activeSubtitleJobId: null });
      showToast('Failed to mount group subtitles & overlays', 'error');
      return false;
    }
  },
}));
