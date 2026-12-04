import { create } from 'zustand';
import type { DownloadItem, VideoMetadata, ViralMoment } from '../types';
import { apiClient, showToast } from '../api/client';
import { calculateMaxClipsForRange } from '../utils/clipUtils';

let viralPollTimer: ReturnType<typeof window.setInterval> | null = null;

function clearViralPollTimer() {
  if (viralPollTimer !== null) {
    window.clearInterval(viralPollTimer);
    viralPollTimer = null;
  }
}

function extractLocalDownloadFilename(input: string): string | null {
  const trimmed = (input || '').trim();
  if (!trimmed) return null;

  const mediaMatch = trimmed.match(/^(?:https?:\/\/[^/]+)?\/media\/downloads\/(.+)$/i);
  if (mediaMatch && mediaMatch[1]) {
    try {
      return decodeURIComponent(mediaMatch[1].split('?')[0]);
    } catch {
      return mediaMatch[1].split('?')[0];
    }
  }

  if (!trimmed.includes('://') && !/youtube\.com|youtu\.be/i.test(trimmed)) {
    return trimmed;
  }

  return null;
}

function cleanVideoTitle(rawTitle: string): string {
  return (rawTitle || '')
    .replace(/[\s]*[|:][\s]*/g, ' - ')
    .replace(/_/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

interface StudioState {
  url: string;
  sourceFile: string | null;
  metadata: VideoMetadata | null;
  cached: boolean;
  isLoadingPreview: boolean;
  downloadedVideos: DownloadItem[];
  isLoadingDownloads: boolean;
  slicingMode: 'parts' | 'viral';

  // Timeline Scrubber & Sequential Options
  startTime: number;
  endTime: number;
  clipLength: number;
  maxClips: number;
  selectedStyle: 'blur' | 'crop' | 'fit';
  titleText: string;

  // AI Viral Moments Options (Opus Clip)
  isScanningViral: boolean;
  viralScanJobId: string | null;
  viralScanProgress: number;
  viralScanStage: string;
  viralForceRefresh: boolean;
  savedViralScans: Array<{
    video_id: string;
    video_title: string;
    source_file?: string;
    duration: number;
    total_moments: number;
    top_score: number;
    updated_at: number;
  }>;
  loadSavedViralScans: () => Promise<void>;
  loadCachedViralScan: (videoId: string) => Promise<void>;
  viralMoments: ViralMoment[];
  viralMaxClips: number;
  viralMinDuration: number;
  viralMaxDuration: number;
  viralBurnSubtitles: boolean;
  viralIncludeTeaser: boolean;

  // Actions
  setUrl: (url: string) => void;
  fetchPreview: (url: string) => Promise<void>;
  loadDownloadedVideos: () => Promise<void>;
  selectDownloadedVideo: (filename: string) => Promise<void>;
  clearUrl: () => void;
  setSlicingMode: (mode: 'parts' | 'viral') => void;
  setTimelineRange: (start: number, end: number) => void;
  setTimelinePreset: (preset: '30s' | '60s' | '3m' | 'full') => void;
  setClipLength: (seconds: number) => void;
  setMaxClips: (count: number) => void;
  setSelectedStyle: (style: 'blur' | 'crop' | 'fit') => void;
  setTitleText: (title: string) => void;

  scanViralMoments: () => Promise<void>;
  setViralSetting: (key: string, val: any) => void;
  submitStudioJob: (isPreview?: boolean) => Promise<string | null>;
}

export const useStudioStore = create<StudioState>((set, get) => ({
  url: '',
  sourceFile: null,
  metadata: null,
  cached: false,
  isLoadingPreview: false,
  downloadedVideos: [],
  isLoadingDownloads: false,
  slicingMode: 'parts',

  startTime: 0,
  endTime: 0,
  clipLength: 60,
  maxClips: 5,
  selectedStyle: 'blur',
  titleText: '',

  isScanningViral: false,
  viralScanJobId: null,
  viralScanProgress: 0,
  viralScanStage: '',
  viralForceRefresh: false,
  savedViralScans: [],
  viralMoments: (() => {
    try {
      const raw = localStorage.getItem('clipforge_viral_moments');
      return raw ? JSON.parse(raw) : [];
    } catch {
      return [];
    }
  })(),
  viralMaxClips: 5,
  viralMinDuration: 30,
  viralMaxDuration: 65,
  viralBurnSubtitles: true,
  viralIncludeTeaser: true,

  setUrl: (url) => set((state) => {
    const nextSource = extractLocalDownloadFilename(url);
    const changed = url.trim() !== state.url.trim();
    return {
      url,
      sourceFile: nextSource,
      ...(changed ? { metadata: null, cached: false } : {}),
    };
  }),

  clearUrl: () => {
    clearViralPollTimer();
    set((state) => ({
      url: '',
      sourceFile: null,
      metadata: null,
      cached: false,
      titleText: '',
      startTime: 0,
      endTime: 0,
      maxClips: calculateMaxClipsForRange(0, 0, state.clipLength, 300),
      isScanningViral: false,
      viralScanProgress: 0,
      viralScanStage: '',
      viralScanJobId: null,
      viralMoments: []
    }));
  },

  loadDownloadedVideos: async () => {
    set({ isLoadingDownloads: true });
    try {
      const res = await apiClient.getDownloads();
      set({ downloadedVideos: res.downloads || [], isLoadingDownloads: false });
    } catch {
      set({ isLoadingDownloads: false });
    }
  },

  selectDownloadedVideo: async (filename: string) => {
    const cleanName = (filename || '').trim();
    if (!cleanName) return;
    set({ isLoadingPreview: true, sourceFile: cleanName });
    try {
      const meta = await apiClient.getDownloadInfo(cleanName);
      const cleanTitle = cleanVideoTitle(meta.title || cleanName);
      const nextDuration = meta.duration || 300;
      set({
        url: meta.url || '',
        sourceFile: meta.source_file || cleanName,
        metadata: meta,
        cached: true,
        titleText: cleanTitle,
        startTime: 0,
        endTime: nextDuration,
        maxClips: calculateMaxClipsForRange(0, nextDuration, get().clipLength),
        viralMoments: [],
        isLoadingPreview: false,
      });
      showToast(`Selected local video "${meta.title?.slice(0, 40) || cleanName}"`, 'info');
    } catch (err: any) {
      set({ isLoadingPreview: false });
      showToast(err.response?.data?.detail || 'Failed to load downloaded video details', 'error');
    }
  },

  fetchPreview: async (url: string) => {
    const trimmed = (url || '').trim();
    if (!trimmed) return;

    const localFilename = extractLocalDownloadFilename(trimmed);
    if (localFilename) {
      await get().selectDownloadedVideo(localFilename);
      return;
    }

    const normalizedUrl = !/^https?:\/\//i.test(trimmed) && /^(?:www\.|m\.|music\.)?(?:youtube\.com|youtu\.be|youtube-nocookie\.com)\//i.test(trimmed)
      ? `https://${trimmed}`
      : trimmed;

    set({ isLoadingPreview: true, sourceFile: null });
    try {
      const meta = await apiClient.getVideoPreview(normalizedUrl);
      const cacheCheck = meta.cached !== undefined
        ? { cached: meta.cached }
        : await apiClient.checkCache(normalizedUrl).catch(() => ({ cached: false }));
      const cleanTitle = cleanVideoTitle(meta.title || '');

      const nextDuration = meta.duration || 300;
      set({
        url: normalizedUrl,
        sourceFile: null,
        metadata: meta,
        cached: Boolean(meta.cached || cacheCheck.cached),
        titleText: cleanTitle,
        startTime: 0,
        endTime: nextDuration,
        maxClips: calculateMaxClipsForRange(0, nextDuration, get().clipLength),
        viralMoments: [],
        isLoadingPreview: false,
      });

      showToast(`Loaded "${meta.title?.slice(0, 40)}..."`, 'info');
    } catch (err: any) {
      set({ isLoadingPreview: false, metadata: null, cached: false });
      const detail = err.response?.data?.detail || err.message || 'Failed to fetch video details';
      if (/bot|sign in|cookies/i.test(detail)) {
        showToast('YouTube bot check triggered. Open Accounts → Cookies (Bot Bypass) to save your YouTube cookies.', 'warning');
      } else {
        showToast(detail, 'error');
      }
    }
  },

  setSlicingMode: (mode) => set({ slicingMode: mode }),
  setTimelineRange: (start, end) => {
    const { clipLength, metadata } = get();
    set({
      startTime: start,
      endTime: end,
      maxClips: calculateMaxClipsForRange(start, end, clipLength, metadata?.duration || 300),
    });
  },

  setTimelinePreset: (preset) => {
    const { metadata, clipLength } = get();
    const total = metadata?.duration || 300;
    let nextEnd = total;
    if (preset === '30s') nextEnd = Math.min(30, total);
    else if (preset === '60s') nextEnd = Math.min(60, total);
    else if (preset === '3m') nextEnd = Math.min(180, total);
    set({
      startTime: 0,
      endTime: nextEnd,
      maxClips: calculateMaxClipsForRange(0, nextEnd, clipLength, total),
    });
  },

  setClipLength: (seconds) => {
    const { startTime, endTime, metadata } = get();
    set({
      clipLength: seconds,
      maxClips: calculateMaxClipsForRange(startTime, endTime, seconds, metadata?.duration || 300),
    });
  },
  setMaxClips: (count) => set({ maxClips: count }),
  setSelectedStyle: (style) => set({ selectedStyle: style }),
  setTitleText: (titleText) => set({ titleText }),

  scanViralMoments: async () => {
    clearViralPollTimer();
    const { url, sourceFile, viralMaxClips, viralMinDuration, viralMaxDuration, viralForceRefresh } = get();
    if (!url.trim() && !sourceFile) {
      showToast('Please enter a YouTube URL or select a downloaded video first', 'warning');
      return;
    }
    set({
      isScanningViral: true,
      viralScanProgress: 5,
      viralScanStage: 'Starting viral moment scan...',
    });
    try {
      const { job_id } = await apiClient.startViralScan({
        url: sourceFile ? undefined : url.trim(),
        source_file: sourceFile || undefined,
        max_moments: viralMaxClips,
        min_duration: viralMinDuration,
        max_duration: viralMaxDuration,
        force_refresh: viralForceRefresh,
      });
      set({ viralScanJobId: job_id });

      viralPollTimer = window.setInterval(async () => {
        try {
          const status = await apiClient.getViralScanStatus(job_id);
          set({
            viralScanProgress: status.progress ?? 0,
            viralScanStage: status.message || 'Analyzing...',
          });

          if (status.status === 'completed' && status.result) {
            clearViralPollTimer();
            const moments = status.result.moments || [];
            try {
              localStorage.setItem('clipforge_viral_moments', JSON.stringify(moments));
            } catch {}
            set({
              viralMoments: moments,
              isScanningViral: false,
              viralScanJobId: null,
              viralScanProgress: 100,
              viralScanStage: 'Scan complete',
            });
            get().loadSavedViralScans();
            showToast(`Detected ${moments.length} viral moments!`, 'success');
          } else if (status.status === 'failed') {
            clearViralPollTimer();
            set({
              isScanningViral: false,
              viralScanJobId: null,
              viralScanProgress: 0,
              viralScanStage: '',
            });
            const errDetail = status.error || status.message || 'Viral moment detection failed';
            if (/bot|sign in|cookies/i.test(errDetail)) {
              showToast('YouTube bot check triggered. Update your cookies in Accounts → Cookies (Bot Bypass).', 'warning');
            } else {
              showToast(errDetail, 'error');
            }
          }
        } catch (pollErr: any) {
          clearViralPollTimer();
          set({
            isScanningViral: false,
            viralScanJobId: null,
            viralScanProgress: 0,
            viralScanStage: '',
          });
          showToast(pollErr.response?.data?.detail || 'Lost connection to viral scan job', 'error');
        }
      }, 800);
    } catch (err: any) {
      set({
        isScanningViral: false,
        viralScanJobId: null,
        viralScanProgress: 0,
        viralScanStage: '',
      });
      showToast(err.response?.data?.detail || 'Viral moment detection failed', 'error');
    }
  },

  setViralSetting: (key, val) => set({ [key]: val } as any),

  loadSavedViralScans: async () => {
    try {
      const res = await apiClient.listSavedViralScans();
      set({ savedViralScans: res.scans || [] });
    } catch {
      // ignore
    }
  },

  loadCachedViralScan: async (videoId: string) => {
    try {
      const data = await apiClient.getCachedViralMoments(videoId);
      const moments = data.moments || [];
      try {
        localStorage.setItem('clipforge_viral_moments', JSON.stringify(moments));
      } catch {}
      set({
        viralMoments: moments,
        ...(data.source_file ? { sourceFile: data.source_file } : {}),
      });
      showToast(`Loaded ${moments.length} saved viral moments!`, 'success');
    } catch {
      showToast('Failed to load saved viral scan', 'error');
    }
  },

  submitStudioJob: async (isPreview = false) => {
    const s = get();
    if (!s.url.trim() && !s.sourceFile) {
      showToast('Please provide a video URL or select a downloaded video', 'warning');
      return null;
    }

    try {
      const payload: any = {
        url: s.sourceFile ? '' : s.url.trim(),
        source_file: s.sourceFile || undefined,
        style: s.selectedStyle,
        background_style: s.selectedStyle === 'fit' ? 'black' : s.selectedStyle,
        clip_length: isPreview ? Math.min(30, s.clipLength) : s.clipLength,
        max_clips: isPreview ? 1 : s.maxClips,
        start_time: s.startTime,
        ...(isPreview
          ? { end_time: s.startTime + Math.min(30, s.clipLength) }
          : s.endTime > s.startTime
            ? { end_time: s.endTime }
            : {}),
        is_preview: isPreview,
        video_title: s.titleText.trim() || s.metadata?.title || undefined,
        title: s.titleText.trim(),
        show_title: true,
        show_parts: s.slicingMode === 'parts',
        part_format: 'Part {part}/{total}',
      };

      if (s.slicingMode === 'viral' && s.viralMoments.length > 0) {
        payload.slicing_mode = 'ai_viral';
        payload.moments = s.viralMoments;
        payload.prepend_hook = s.viralIncludeTeaser;
        payload.burn_subtitles = s.viralBurnSubtitles;
      }

      const res = await apiClient.createJob(payload);
      showToast(isPreview ? 'Starting fast preview slice...' : 'Job dispatched to background queue!', 'success');
      return res.job_id;
    } catch (err: any) {
      showToast(err.response?.data?.detail || 'Failed to submit job', 'error');
      return null;
    }
  },
}));
