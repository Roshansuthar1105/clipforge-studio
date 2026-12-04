import { create } from 'zustand';
import { apiClient, showToast } from '../api/client';
import { useAccountsStore } from './useAccountsStore';
import type { PublishTargetStatus } from '../types';
import { cleanBaseClipTitle, sortClipsByPart } from '../utils/clipUtils';

const ACTIVE_PUBLISH_STORAGE_KEY = 'clipforge_active_publish_job';

interface PersistedPublishJob {
  type: 'single' | 'batch';
  id: string;
  clipName?: string;
  totalCount?: number;
}

function getPersistedPublishJob(): PersistedPublishJob | null {
  try {
    const raw = localStorage.getItem(ACTIVE_PUBLISH_STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (parsed && typeof parsed.id === 'string' && (parsed.type === 'single' || parsed.type === 'batch')) {
      return parsed;
    }
  } catch {
    // ignore storage errors
  }
  return null;
}

function persistActivePublishJob(entry: PersistedPublishJob | null) {
  try {
    if (entry) {
      localStorage.setItem(ACTIVE_PUBLISH_STORAGE_KEY, JSON.stringify(entry));
    } else {
      localStorage.removeItem(ACTIVE_PUBLISH_STORAGE_KEY);
    }
  } catch {
    // ignore storage errors
  }
}

let activePublishPollTimer: ReturnType<typeof setInterval> | null = null;
function clearPublishPollTimer() {
  if (activePublishPollTimer !== null) {
    clearInterval(activePublishPollTimer);
    activePublishPollTimer = null;
  }
}

export interface PublishItem {
  name: string;
  url: string;
  thumb?: string;
}

interface PublishState {
  modalOpen: boolean;
  clips: PublishItem[];
  selectedAccountIds: Set<string>;
  title: string;
  caption: string;
  tags: string[];
  facebookAsReel: boolean;
  instagramShareToFeed: boolean;
  staggerMinutes: number;
  isDispatching: boolean;
  isPublishing: boolean;
  isPaused: boolean;
  isFailed: boolean;
  pausedOnFailure: boolean;
  pausedErrorMessage: string | null;
  activeBatchId: string | null;
  activeJobId: string | null;
  activeClipName: string | null;
  targetProgress: PublishTargetStatus[];
  overallProgress: number;
  currentClipProgress: number;
  currentBatchIndex: number;
  totalBatchCount: number;
  batchStageMsg: string;

  // Actions
  openPublishModal: (clips: PublishItem[]) => void;
  closePublishModal: () => void;
  toggleAccountSelection: (accountId: string) => void;
  setTitle: (title: string) => void;
  setCaption: (caption: string) => void;
  appendHashtag: (tag: string) => void;
  addTag: (tag: string) => void;
  removeTag: (tag: string) => void;
  setFacebookAsReel: (val: boolean) => void;
  setInstagramShareToFeed: (val: boolean) => void;
  setStaggerMinutes: (mins: number) => void;
  restorePersistedPublishJob: () => void;
  startPublishPolling: (jobId: string, clipName?: string) => void;
  startBatchPublishPolling: (batchId: string, totalCount?: number, clipName?: string) => void;
  cancelActivePublishJob: () => Promise<boolean>;
  pauseActivePublishJob: () => Promise<boolean>;
  resumeActivePublishJob: () => Promise<boolean>;
  retryFailedPublishJob: () => Promise<boolean>;
  retryPausedBatch: () => Promise<boolean>;
  skipPausedBatch: () => Promise<boolean>;
  dismissPublishJob: () => void;
  attachBatchPublishJob: (batchId: string, totalClips?: number) => void;
  executePublish: (options?: {
    publishAtIso?: string;
    staggerMinutes?: number;
    targetsOverride?: Array<{ account_id: string; platform: string }>;
  }) => Promise<boolean>;
}

const persistedInitial = getPersistedPublishJob();

export const usePublishStore = create<PublishState>((set, get) => ({
  modalOpen: false,
  clips: [],
  selectedAccountIds: new Set(),
  title: '',
  caption: '',
  tags: ['shorts', 'reels', 'viral'],
  facebookAsReel: true,
  instagramShareToFeed: true,
  staggerMinutes: 60,
  isDispatching: false,
  isPublishing: Boolean(persistedInitial),
  isPaused: false,
  isFailed: false,
  pausedOnFailure: false,
  pausedErrorMessage: null,
  activeBatchId: persistedInitial?.type === 'batch' ? persistedInitial.id : null,
  activeJobId: persistedInitial?.type === 'single' ? persistedInitial.id : null,
  activeClipName: persistedInitial?.clipName || null,
  targetProgress: [],
  overallProgress: persistedInitial ? 5 : 0,
  currentClipProgress: 0,
  currentBatchIndex: 1,
  totalBatchCount: persistedInitial?.totalCount || 1,
  batchStageMsg: persistedInitial ? 'Reconnecting to background publish job...' : '',

  openPublishModal: (rawClips) => {
    const clips = sortClipsByPart(rawClips);
    const first = clips[0];
    const initialTitle = first ? cleanBaseClipTitle(first.name) : '';
    set({
      modalOpen: true,
      clips,
      title: initialTitle,
      caption: initialTitle ? `${initialTitle}\n\n#shorts #reels #viral` : '#shorts #reels #viral',
      tags: ['shorts', 'reels', 'viral'],
      facebookAsReel: true,
      instagramShareToFeed: true,
      staggerMinutes: 60,
      isDispatching: false,
    });
  },

  closePublishModal: () => set({ modalOpen: false }),

  dismissPublishJob: () => {
    clearPublishPollTimer();
    persistActivePublishJob(null);
    set({
      activeJobId: null,
      activeBatchId: null,
      activeClipName: null,
      isPublishing: false,
      isPaused: false,
      isFailed: false,
      pausedOnFailure: false,
      pausedErrorMessage: null,
      targetProgress: [],
      overallProgress: 0,
      currentClipProgress: 0,
      batchStageMsg: '',
    });
  },

  restorePersistedPublishJob: () => {
    const persisted = getPersistedPublishJob();
    if (!persisted) return;
    if (persisted.type === 'batch') {
      get().startBatchPublishPolling(persisted.id, persisted.totalCount || 1, persisted.clipName);
    } else {
      get().startPublishPolling(persisted.id, persisted.clipName);
    }
  },

  startPublishPolling: (jobId, clipName) => {
    clearPublishPollTimer();
    persistActivePublishJob({ type: 'single', id: jobId, clipName });
    set({
      activeJobId: jobId,
      activeBatchId: null,
      activeClipName: clipName || get().activeClipName,
      isPublishing: true,
      isPaused: false,
      isFailed: false,
      pausedOnFailure: false,
      pausedErrorMessage: null,
      totalBatchCount: 1,
      currentBatchIndex: 1,
    });

    const poll = async () => {
      try {
        const statusData = await apiClient.getPublishJobStatus(jobId);
        if (statusData && Array.isArray(statusData.targets)) {
          const totalPct = statusData.targets.reduce((acc: number, t: any) => acc + (t.progress || 0), 0);
          const avg = Math.round(totalPct / Math.max(1, statusData.targets.length));
          const activeTarget = statusData.targets.find((t: any) => t.status === 'uploading');
          set({
            targetProgress: statusData.targets,
            overallProgress: statusData.status === 'completed' ? 100 : avg,
            activeClipName: statusData.clip_name || clipName || get().activeClipName,
            batchStageMsg: activeTarget?.stage || statusData.error || '',
          });
        }
        if (statusData?.status === 'paused') {
          clearPublishPollTimer();
          set({ isPublishing: false, isPaused: true, isFailed: false });
          window.dispatchEvent(new CustomEvent('clipforge:refresh-jobs'));
        } else if (
          statusData &&
          (statusData.status === 'completed' ||
            statusData.status === 'failed' ||
            statusData.status === 'partial' ||
            statusData.status === 'cancelled' ||
            statusData.all_done)
        ) {
          clearPublishPollTimer();
          const isCancelled = statusData.status === 'cancelled';
          const hasFailure = statusData.status === 'failed' || statusData.status === 'partial';
          if (!hasFailure) {
            persistActivePublishJob(null);
          }
          set({
            isPublishing: false,
            isPaused: false,
            isFailed: hasFailure,
            overallProgress: isCancelled || hasFailure ? get().overallProgress : 100,
          });
          showToast(
            statusData.status === 'completed'
              ? 'Clip successfully published to all targets!'
              : isCancelled
              ? 'Publishing cancelled.'
              : statusData.status === 'partial'
              ? 'Clip published with some errors. You can retry failed channels.'
              : 'Publish failed. You can retry failed channels.',
            statusData.status === 'completed' ? 'success' : 'warning'
          );
          window.dispatchEvent(new CustomEvent('clipforge:refresh-library'));
          window.dispatchEvent(new CustomEvent('clipforge:refresh-jobs'));
        }
      } catch (err: any) {
        if (err?.response?.status === 404) {
          clearPublishPollTimer();
          persistActivePublishJob(null);
          set({ isPublishing: false, isPaused: false, isFailed: false, activeJobId: null, batchStageMsg: '' });
        }
      }
    };

    poll();
    activePublishPollTimer = setInterval(poll, 1500);
  },

  startBatchPublishPolling: (batchId, totalCount, clipName) => {
    clearPublishPollTimer();
    persistActivePublishJob({ type: 'batch', id: batchId, totalCount, clipName });
    set({
      activeBatchId: batchId,
      activeJobId: null,
      isPublishing: true,
      isPaused: false,
      isFailed: false,
      pausedOnFailure: false,
      pausedErrorMessage: null,
      totalBatchCount: totalCount || get().totalBatchCount || 1,
      activeClipName: clipName || get().activeClipName,
    });

    const poll = async () => {
      try {
        const batch = await apiClient.getBatchPublishJobStatus(batchId);
        if (!batch) return;
        const curIdx = batch.current_clip_index || 0;
        const activeClip = batch.clips?.[curIdx];
        const curTargets = activeClip?.targets || [];
        const resolvedTotal = batch.total_clips || totalCount || 1;
        set({
          overallProgress: batch.progress || 0,
          currentClipProgress: batch.current_clip_progress || 0,
          currentBatchIndex: batch.current_clip_number || curIdx + 1,
          totalBatchCount: resolvedTotal,
          activeClipName: batch.current_clip_name || activeClip?.clip_name || '',
          targetProgress: curTargets,
          batchStageMsg:
            batch.stage_msg ||
            batch.message ||
            `Posting files ${batch.current_clip_number || curIdx + 1}/${resolvedTotal}...`,
        });

        if (batch.status === 'completed' || (batch.all_done && batch.status !== 'cancelled')) {
          clearPublishPollTimer();
          persistActivePublishJob(null);
          set({ isPublishing: false, isPaused: false, isFailed: false, pausedOnFailure: false, pausedErrorMessage: null, overallProgress: 100 });
          showToast(`Successfully published all ${resolvedTotal} clips!`, 'success');
          window.dispatchEvent(new CustomEvent('clipforge:refresh-library'));
          window.dispatchEvent(new CustomEvent('clipforge:refresh-jobs'));
        } else if (batch.status === 'paused') {
          clearPublishPollTimer();
          set({ isPublishing: false, isPaused: true, isFailed: false, pausedOnFailure: false });
          window.dispatchEvent(new CustomEvent('clipforge:refresh-jobs'));
        } else if (batch.status === 'cancelled') {
          clearPublishPollTimer();
          persistActivePublishJob(null);
          set({ isPublishing: false, isPaused: false, isFailed: false, pausedOnFailure: false, pausedErrorMessage: null });
          showToast('Batch publishing cancelled.', 'warning');
          window.dispatchEvent(new CustomEvent('clipforge:refresh-jobs'));
        } else if (batch.status === 'paused_on_failure') {
          clearPublishPollTimer();
          set({
            isPublishing: false,
            isPaused: false,
            isFailed: true,
            pausedOnFailure: true,
            pausedErrorMessage: batch.error_message || 'Batch publication paused on failure',
          });
          showToast(batch.error_message || 'Batch publication paused on failure', 'error');
          window.dispatchEvent(new CustomEvent('clipforge:refresh-jobs'));
        }
      } catch (err: any) {
        if (err?.response?.status === 404) {
          clearPublishPollTimer();
          persistActivePublishJob(null);
          set({ isPublishing: false, isPaused: false, isFailed: false, activeBatchId: null, batchStageMsg: '' });
        }
      }
    };

    poll();
    activePublishPollTimer = setInterval(poll, 1500);
  },

  cancelActivePublishJob: async () => {
    const { activeBatchId, activeJobId } = get();
    const targetId = activeBatchId || activeJobId;
    if (!targetId) return false;
    try {
      await apiClient.cancelPublishJob(targetId, Boolean(activeBatchId));
      clearPublishPollTimer();
      persistActivePublishJob(null);
      set({
        isPublishing: false,
        isPaused: false,
        isFailed: false,
        pausedOnFailure: false,
        pausedErrorMessage: null,
        batchStageMsg: 'Publishing cancelled.',
      });
      showToast('Publishing cancelled.', 'warning');
      window.dispatchEvent(new CustomEvent('clipforge:refresh-jobs'));
      return true;
    } catch (err: any) {
      showToast(err.response?.data?.detail || 'Failed to cancel publish job', 'error');
      return false;
    }
  },

  pauseActivePublishJob: async () => {
    const { activeBatchId, activeJobId } = get();
    const targetId = activeBatchId || activeJobId;
    if (!targetId) return false;
    try {
      await apiClient.pausePublishJob(targetId, Boolean(activeBatchId));
      clearPublishPollTimer();
      set({
        isPublishing: false,
        isPaused: true,
        isFailed: false,
        batchStageMsg: 'Publishing paused at current stage.',
      });
      showToast('Publishing paused', 'info');
      window.dispatchEvent(new CustomEvent('clipforge:refresh-jobs'));
      return true;
    } catch (err: any) {
      showToast(err.response?.data?.detail || 'Failed to pause publish job', 'error');
      return false;
    }
  },

  resumeActivePublishJob: async () => {
    const { activeBatchId, activeJobId, totalBatchCount, activeClipName } = get();
    const targetId = activeBatchId || activeJobId;
    if (!targetId) return false;
    try {
      await apiClient.resumePublishJob(targetId, Boolean(activeBatchId));
      showToast('Resuming publish job...', 'success');
      if (activeBatchId) {
        get().startBatchPublishPolling(activeBatchId, totalBatchCount, activeClipName || undefined);
      } else if (activeJobId) {
        get().startPublishPolling(activeJobId, activeClipName || undefined);
      }
      window.dispatchEvent(new CustomEvent('clipforge:refresh-jobs'));
      return true;
    } catch (err: any) {
      showToast(err.response?.data?.detail || 'Failed to resume publish job', 'error');
      return false;
    }
  },

  retryFailedPublishJob: async () => {
    const { activeBatchId, activeJobId, totalBatchCount, activeClipName } = get();
    const targetId = activeBatchId || activeJobId;
    if (!targetId) return false;
    try {
      await apiClient.retryPublishJob(targetId, Boolean(activeBatchId));
      showToast('Retrying failed channels from last stage...', 'info');
      if (activeBatchId) {
        get().startBatchPublishPolling(activeBatchId, totalBatchCount, activeClipName || undefined);
      } else if (activeJobId) {
        get().startPublishPolling(activeJobId, activeClipName || undefined);
      }
      window.dispatchEvent(new CustomEvent('clipforge:refresh-jobs'));
      return true;
    } catch (err: any) {
      showToast(err.response?.data?.detail || 'Failed to retry publish job', 'error');
      return false;
    }
  },

  retryPausedBatch: async () => {
    const { activeBatchId, totalBatchCount, activeClipName } = get();
    if (!activeBatchId) return false;
    try {
      await apiClient.retryBatchPublishJob(activeBatchId);
      showToast('Retrying failed clip in background...', 'info');
      get().startBatchPublishPolling(activeBatchId, totalBatchCount, activeClipName || undefined);
      window.dispatchEvent(new CustomEvent('clipforge:refresh-jobs'));
      return true;
    } catch (err: any) {
      showToast(err.response?.data?.detail || 'Failed to retry batch clip', 'error');
      return false;
    }
  },

  skipPausedBatch: async () => {
    const { activeBatchId, totalBatchCount, activeClipName } = get();
    if (!activeBatchId) return false;
    try {
      await apiClient.skipBatchPublishJob(activeBatchId);
      showToast('Skipping failed clip and resuming batch...', 'info');
      get().startBatchPublishPolling(activeBatchId, totalBatchCount, activeClipName || undefined);
      window.dispatchEvent(new CustomEvent('clipforge:refresh-jobs'));
      return true;
    } catch (err: any) {
      showToast(err.response?.data?.detail || 'Failed to skip batch clip', 'error');
      return false;
    }
  },

  toggleAccountSelection: (accountId) => {
    set((state) => {
      const next = new Set(state.selectedAccountIds);
      if (next.has(accountId)) next.delete(accountId);
      else next.add(accountId);
      return { selectedAccountIds: next };
    });
  },

  setTitle: (title) => set({ title }),
  setCaption: (caption) => set({ caption }),
  appendHashtag: (tag) => {
    const cleanTag = tag.startsWith('#') ? tag : `#${tag}`;
    const curr = get().caption;
    if (curr.includes(cleanTag)) return;
    set({ caption: curr ? `${curr} ${cleanTag}` : cleanTag });
  },
  addTag: (tag) => {
    const clean = tag.trim().replace(/^#+/, '');
    if (!clean) return;
    const curr = get().tags;
    if (curr.some((t) => t.toLowerCase() === clean.toLowerCase())) return;
    set({ tags: [...curr, clean] });
  },
  removeTag: (tag) => set((state) => ({ tags: state.tags.filter((t) => t !== tag) })),
  setFacebookAsReel: (facebookAsReel) => set({ facebookAsReel }),
  setInstagramShareToFeed: (instagramShareToFeed) => set({ instagramShareToFeed }),
  setStaggerMinutes: (staggerMinutes) => set({ staggerMinutes }),

  attachBatchPublishJob: (batchId, totalClips = 1) => {
    if (!batchId) return;
    set({
      targetProgress: [],
      currentBatchIndex: 1,
      totalBatchCount: totalClips,
      overallProgress: 5,
      batchStageMsg: 'Auto-publish batch started...',
    });
    get().startBatchPublishPolling(batchId, totalClips, '');
  },

  executePublish: async (options) => {
    const {
      clips: rawClips,
      selectedAccountIds,
      title,
      caption,
      tags,
      facebookAsReel,
      instagramShareToFeed,
      staggerMinutes,
    } = get();
    const publishAtIso = options?.publishAtIso;
    const effectiveStagger = options?.staggerMinutes ?? staggerMinutes;
    if (rawClips.length === 0) {
      showToast('No clips selected to publish', 'warning');
      return false;
    }
    if (!options?.targetsOverride && selectedAccountIds.size === 0) {
      showToast('Please select at least one social media channel', 'warning');
      return false;
    }

    // Ensure clips are strictly sorted ascending by part number (Part 1 to Part N)
    const clips = sortClipsByPart(rawClips);

    set({ isDispatching: true });
    try {
      const accounts = useAccountsStore.getState().accounts;
      const targets =
        options?.targetsOverride && options.targetsOverride.length > 0
          ? options.targetsOverride
          : Array.from(selectedAccountIds).map((accId) => {
              const acc = accounts.find((a) => a.id === accId);
              return {
                account_id: accId,
                platform: acc?.platform || 'youtube',
              };
            });
      const effectiveAccountIds = targets.map((t) => t.account_id);

      if (clips.length === 1) {
        // Single clip publish (or native schedule)
        const clip = clips[0];
        const res = await apiClient.publishSingle({
          clip_path: clip.url || clip.name,
          clip_name: clip.name,
          clip_url: clip.url,
          title,
          caption,
          tags,
          publish_at: publishAtIso || undefined,
          facebook_as_reel: facebookAsReel,
          instagram_share_to_feed: instagramShareToFeed,
          target_account_ids: effectiveAccountIds,
          targets,
        });

        set({
          modalOpen: false,
          isDispatching: false,
          targetProgress: [],
          overallProgress: 5,
          currentClipProgress: 0,
          batchStageMsg: publishAtIso
            ? `Native scheduling "${clip.name}" across selected channels...`
            : `Publishing "${clip.name}" across selected channels...`,
        });
        get().startPublishPolling(res.job_id, clip.name);
        showToast(
          publishAtIso
            ? 'Native schedule upload running in background — view progress in top bar or Jobs.'
            : 'Publishing in background — view live progress in top bar or Jobs.',
          'success'
        );
        window.dispatchEvent(new CustomEvent('clipforge:refresh-jobs'));
      } else {
        // Batch sequential publish (or native schedule batch)
        const res = await apiClient.publishBatch({
          clip_paths: clips.map((c) => c.url || c.name),
          clips: clips.map((c) => ({ clip_name: c.name, clip_url: c.url })),
          title,
          title_prefix: title,
          caption,
          tags,
          publish_at: publishAtIso || undefined,
          stagger_minutes: effectiveStagger,
          facebook_as_reel: facebookAsReel,
          instagram_share_to_feed: instagramShareToFeed,
          target_account_ids: effectiveAccountIds,
          targets,
        });

        set({
          modalOpen: false,
          isDispatching: false,
          targetProgress: [],
          overallProgress: 5,
          currentClipProgress: 0,
          currentBatchIndex: 1,
          totalBatchCount: clips.length,
          batchStageMsg: publishAtIso
            ? `Starting native schedule upload for ${clips.length} clips...`
            : `Starting sequential batch publish for ${clips.length} clips...`,
        });
        get().startBatchPublishPolling(res.batch_id, clips.length, clips[0]?.name || '');
        showToast(
          publishAtIso
            ? `Native schedule batch for ${clips.length} clips running in background — view progress in top bar or Jobs.`
            : `Batch publishing ${clips.length} clips in background — view progress in top bar or Jobs.`,
          'success'
        );
        window.dispatchEvent(new CustomEvent('clipforge:refresh-jobs'));
      }
      return true;
    } catch (err: any) {
      set({ isDispatching: false });
      showToast(err.response?.data?.detail || 'Publish failed', 'error');
      return false;
    }
  },
}));
