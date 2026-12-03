import { create } from 'zustand';
import { apiClient, showToast } from '../api/client';
import { useAccountsStore } from './useAccountsStore';
import type { PublishTargetStatus } from '../types';
import { cleanBaseClipTitle, sortClipsByPart } from '../utils/clipUtils';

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
  isPublishing: boolean;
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
  dismissPublishJob: () => void;
  executePublish: () => Promise<boolean>;
}

export const usePublishStore = create<PublishState>((set, get) => ({
  modalOpen: false,
  clips: [],
  selectedAccountIds: new Set(),
  title: '',
  caption: '',
  isPublishing: false,
  activeBatchId: null,
  activeJobId: null,
  activeClipName: null,
  targetProgress: [],
  overallProgress: 0,
  currentClipProgress: 0,
  currentBatchIndex: 1,
  totalBatchCount: 1,
  batchStageMsg: '',

  openPublishModal: (rawClips) => {
    const clips = sortClipsByPart(rawClips);
    const first = clips[0];
    const initialTitle = first ? cleanBaseClipTitle(first.name) : '';
    set({
      modalOpen: true,
      clips,
      title: initialTitle,
      caption: initialTitle ? `${initialTitle}\n\n#shorts #reels #viral` : '#shorts #reels #viral',
      isPublishing: false,
      activeBatchId: null,
      targetProgress: [],
      overallProgress: 0,
      currentClipProgress: 0,
      currentBatchIndex: 1,
      totalBatchCount: clips.length,
      batchStageMsg: '',
    });
  },

  closePublishModal: () => set({ modalOpen: false }),

  dismissPublishJob: () => {
    clearPublishPollTimer();
    set({
      activeJobId: null,
      activeBatchId: null,
      activeClipName: null,
      isPublishing: false,
      overallProgress: 0,
      currentClipProgress: 0,
      batchStageMsg: '',
    });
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

  executePublish: async () => {
    const { clips: rawClips, selectedAccountIds, title, caption } = get();
    if (rawClips.length === 0) {
      showToast('No clips selected to publish', 'warning');
      return false;
    }
    if (selectedAccountIds.size === 0) {
      showToast('Please select at least one social media channel', 'warning');
      return false;
    }

    // Ensure clips are strictly sorted ascending by part number (Part 1 to Part N)
    const clips = sortClipsByPart(rawClips);

    set({ isPublishing: true, overallProgress: 5 });
    try {
      const accounts = useAccountsStore.getState().accounts;
      const targets = Array.from(selectedAccountIds).map((accId) => {
        const acc = accounts.find((a) => a.id === accId);
        return {
          account_id: accId,
          platform: acc?.platform || 'youtube',
        };
      });

      if (clips.length === 1) {
        // Single clip publish
        const clip = clips[0];
        const res = await apiClient.publishSingle({
          clip_path: clip.url || clip.name,
          clip_name: clip.name,
          clip_url: clip.url,
          title,
          caption,
          target_account_ids: Array.from(selectedAccountIds),
          targets,
        });

        showToast('Publishing initiated!', 'success');
        
        // Poll publish job
        const jobId = res.job_id;
        set({ activeJobId: jobId, activeClipName: clip.name });

        clearPublishPollTimer();
        activePublishPollTimer = setInterval(async () => {
          try {
            const statusData = await apiClient.getPublishJobStatus(jobId);
            if (statusData && Array.isArray(statusData.targets)) {
              set({ targetProgress: statusData.targets });
              const totalPct = statusData.targets.reduce((acc: number, t: any) => acc + (t.progress || 0), 0);
              const avg = Math.round(totalPct / Math.max(1, statusData.targets.length));
              set({ overallProgress: avg });
            }
            if (
              statusData &&
              (statusData.status === 'completed' ||
                statusData.status === 'failed' ||
                statusData.status === 'partial' ||
                statusData.all_done)
            ) {
              clearPublishPollTimer();
              set({ isPublishing: false, overallProgress: 100 });
              showToast(
                statusData.status === 'completed'
                  ? 'Clip successfully published to all targets!'
                  : statusData.status === 'partial'
                  ? 'Clip published with some errors.'
                  : 'Publish completed with some errors.',
                statusData.status === 'completed' ? 'success' : 'warning'
              );
            }
          } catch {
            // ignore
          }
        }, 1500);
      } else {
        // Batch sequential publish
        const res = await apiClient.publishBatch({
          clip_paths: clips.map((c) => c.url || c.name),
          clips: clips.map((c) => ({ clip_name: c.name, clip_url: c.url })),
          title,
          title_prefix: title,
          caption,
          target_account_ids: Array.from(selectedAccountIds),
          targets,
        });

        const batchId = res.batch_id;
        set({
          activeBatchId: batchId,
          isPublishing: true,
          currentBatchIndex: 1,
          totalBatchCount: clips.length,
          activeClipName: clips[0]?.name || '',
          overallProgress: 5,
          batchStageMsg: `Starting sequential batch publish for ${clips.length} clips...`,
        });
        showToast(`Sequential batch publish dispatched for ${clips.length} clips!`, 'success');

        clearPublishPollTimer();
        activePublishPollTimer = setInterval(async () => {
          try {
            const batch = await apiClient.getBatchPublishJobStatus(batchId);
            if (batch) {
              const curIdx = batch.current_clip_index || 0;
              const activeClip = batch.clips?.[curIdx];
              const curTargets = activeClip?.targets || [];
              set({
                overallProgress: batch.progress || 0,
                currentClipProgress: batch.current_clip_progress || 0,
                currentBatchIndex: batch.current_clip_number || (curIdx + 1),
                totalBatchCount: batch.total_clips || clips.length,
                activeClipName: batch.current_clip_name || activeClip?.clip_name || '',
                targetProgress: curTargets,
                batchStageMsg: batch.stage_msg || batch.message || `Posting files ${(batch.current_clip_number || curIdx + 1)}/${batch.total_clips}...`,
              });

              if (batch.status === 'completed' || batch.all_done) {
                clearPublishPollTimer();
                set({ isPublishing: false, overallProgress: 100 });
                showToast(`Successfully published all ${clips.length} clips!`, 'success');
                window.dispatchEvent(new CustomEvent('clipforge:refresh-library'));
              } else if (batch.status === 'paused_on_failure') {
                clearPublishPollTimer();
                set({ isPublishing: false });
                showToast(batch.error_message || 'Batch publication paused on failure', 'error');
              }
            }
          } catch {
            // ignore
          }
        }, 1500);
      }
      return true;
    } catch (err: any) {
      set({ isPublishing: false, overallProgress: 0 });
      showToast(err.response?.data?.detail || 'Publish failed', 'error');
      return false;
    }
  },
}));
