import { create } from 'zustand';
import type { Job, PublishRecord } from '../types';
import { apiClient, showToast } from '../api/client';
import { useSubtitleStore } from './useSubtitleStore';
import { usePublishStore } from './usePublishStore';

function restartPollingForJobKind(
  jobId: string,
  matchingJob: Job | undefined,
  startStudioPolling: (id: string) => void
) {
  if (matchingJob?.kind === 'subtitle') {
    useSubtitleStore.getState().startSubtitleJobPolling(jobId, matchingJob.current_clip_name || undefined);
  } else if (matchingJob?.kind === 'publish') {
    const publishStore = usePublishStore.getState();
    if (matchingJob.is_batch) {
      publishStore.startBatchPublishPolling(
        jobId,
        matchingJob.total_clips || 1,
        matchingJob.current_clip_name || undefined
      );
    } else {
      publishStore.startPublishPolling(jobId, matchingJob.current_clip_name || undefined);
    }
  } else {
    startStudioPolling(jobId);
  }
}

interface JobsState {
  activeJobId: string | null;
  activeJob: Job | null;
  jobsList: Job[];
  publishHistory: PublishRecord[];
  activeJobFilter: 'all' | 'running' | 'completed' | 'error';
  activePublishFilter: 'all' | 'youtube' | 'instagram' | 'facebook';

  // Actions
  setActiveJobId: (id: string | null) => void;
  loadJobsList: () => Promise<void>;
  loadPublishHistory: () => Promise<void>;
  startJobPolling: (jobId: string) => void;
  stopJobPolling: () => void;
  dismissActiveJob: () => void;
  cancelActiveJob: (jobId?: string) => Promise<boolean>;
  pauseActiveJob: (jobId?: string) => Promise<boolean>;
  resumeActiveJob: (jobId?: string) => Promise<boolean>;
  retryJob: (jobId: string) => Promise<boolean>;
  skipBatchJob: (jobId: string) => Promise<boolean>;
  deleteJob: (jobId: string) => Promise<void>;
  clearCompletedJobs: () => Promise<void>;
  deletePublishRecord: (jobId: string) => Promise<void>;
  clearPublishHistory: () => Promise<void>;
  setJobFilter: (filter: 'all' | 'running' | 'completed' | 'error') => void;
  setPublishFilter: (filter: 'all' | 'youtube' | 'instagram' | 'facebook') => void;
}

let pollInterval: any = null;

export const useJobsStore = create<JobsState>((set, get) => ({
  activeJobId: localStorage.getItem('clipforge_active_job') || null,
  activeJob: null,
  jobsList: [],
  publishHistory: [],
  activeJobFilter: 'all',
  activePublishFilter: 'all',

  setActiveJobId: (id) => {
    if (id) {
      localStorage.setItem('clipforge_active_job', id);
    } else {
      localStorage.removeItem('clipforge_active_job');
    }
    set({ activeJobId: id });
  },

  loadJobsList: async () => {
    try {
      const [videoRes, subRes, pubRes] = await Promise.all([
        apiClient.getJobs(),
        apiClient.getSubtitleJobs().catch(() => ({ jobs: [] })),
        apiClient.getActivePublishJobs().catch(() => ({ jobs: [] })),
      ]);
      const normalizedVideoJobs: Job[] = (videoRes.jobs || []).map((j: any) => ({
        ...j,
        kind: 'video' as const,
        stage_msg: j.stage_msg || j.message || '',
        last_stage: j.last_stage || j.stage,
        failed_stage: j.failed_stage || null,
      }));
      const normalizedSubJobs: Job[] = (subRes.jobs || []).map((sj) => ({
        id: sj.job_id,
        kind: 'subtitle' as const,
        status: (sj.status as Job['status']) || 'processing',
        progress: sj.progress || 0,
        stage: sj.stage || 'subtitles',
        last_stage: sj.last_stage || sj.stage || 'burning',
        failed_stage: sj.failed_stage || null,
        stage_progress: sj.current_clip_progress,
        current_clip: sj.current_clip_index,
        total_clips: sj.total_clips,
        current_clip_name: sj.current_clip || sj.clip_name,
        stage_msg: sj.stage_msg || sj.message || '',
        message: sj.message || sj.stage_msg || '',
        error: sj.error,
        title: sj.folder_name || sj.clip_name || sj.current_clip || 'Subtitle Mounting',
        created_at: sj.created_at || new Date().toISOString(),
        clips_count: sj.total_clips,
      }));
      const normalizedPublishJobs: Job[] = (pubRes.jobs || []).map((pj: any) => ({
        id: pj.id || pj.job_id || pj.batch_id,
        kind: 'publish' as const,
        is_batch: Boolean(pj.is_batch),
        batch_id: pj.batch_id,
        status: (pj.status as Job['status']) || 'uploading',
        progress: pj.progress || 0,
        stage: pj.last_stage || 'publishing',
        last_stage: pj.last_stage || 'publishing',
        failed_stage: pj.failed_stage || null,
        failed_clip_index: pj.failed_clip_index ?? null,
        stage_progress: pj.stage_progress,
        current_clip: pj.current_clip,
        total_clips: pj.total_clips,
        current_clip_name: pj.current_clip_name,
        stage_msg: pj.stage_msg || pj.message || '',
        message: pj.message || pj.stage_msg || '',
        error: pj.error,
        title: pj.title || pj.current_clip_name || 'Publish Reel',
        created_at: pj.created_at || new Date().toISOString(),
        clips_count: pj.clips_count || pj.total_clips,
      }));
      const combined = [...normalizedVideoJobs, ...normalizedSubJobs, ...normalizedPublishJobs].sort((a, b) =>
        (b.created_at || '').localeCompare(a.created_at || '')
      );
      set({ jobsList: combined });
    } catch (e) {
      console.error('Failed to load jobs:', e);
    }
  },

  loadPublishHistory: async () => {
    try {
      const data = await apiClient.getPublishHistory();
      const rawRecords: any[] = (data.history || (data as any).records || []);
      const normalized = rawRecords.map((r) => {
        const targets: any[] = Array.isArray(r.targets) ? r.targets : [];
        const firstTarget = targets[0] || {};
        const firstSuccess = targets.find((t) => t.status === 'success' && t.url);
        const postUrl = firstSuccess?.url || firstTarget.url || r.post_url;
        const targetName =
          targets.map((t) => t.account_alias || t.platform).join(', ') || r.target_name || 'Destination';
        const platform = (firstTarget.platform || r.platform || 'youtube') as any;
        const publishedAt = r.finished_at || r.started_at || r.published_at || new Date().toISOString();

        return {
          ...r,
          targets,
          post_url: postUrl,
          target_name: targetName,
          platform,
          published_at: publishedAt,
        };
      });
      set({ publishHistory: normalized });
    } catch (e) {
      console.error('Failed to load publish history:', e);
    }
  },

  startJobPolling: (jobId: string) => {
    get().stopJobPolling();
    get().setActiveJobId(jobId);
    let lastClipsCompleted = 0;

    const poll = async () => {
      try {
        const job = await apiClient.getJob(jobId);
        const normalizedJob = {
          ...job,
          stage_msg: job.stage_msg || (job as any).message || '',
        };
        set({ activeJob: normalizedJob });

        const filesCount = Array.isArray((job as any).files) ? (job as any).files.length : 0;
        const currentClipsCompleted = Number(
          job.current_clip ?? (job as any).clips_completed ?? (job as any).completed_clips ?? filesCount
        );
        if (currentClipsCompleted > lastClipsCompleted) {
          lastClipsCompleted = currentClipsCompleted;
          window.dispatchEvent(new CustomEvent('clipforge:refresh-library'));
        }

        if (job.status === 'completed') {
          get().stopJobPolling();
          showToast(`Job finished! Ready to preview and publish.`, 'success');
          get().loadJobsList();
          // Dispatch global refresh event for library
          window.dispatchEvent(new CustomEvent('clipforge:refresh-library'));
        } else if (job.status === 'paused') {
          get().stopJobPolling();
          get().loadJobsList();
        } else if (job.status === 'error' || job.status === 'failed' || job.status === 'cancelled') {
          get().stopJobPolling();
          showToast(job.error || `Job ${job.status}`, 'error');
          get().loadJobsList();
        }
      } catch (err: any) {
        console.warn('Poll error:', err);
        // If the job no longer exists on the server (404), stop polling and clear activeJobId
        if (err?.response?.status === 404 || err?.status === 404 || String(err).includes('404')) {
          get().stopJobPolling();
          get().setActiveJobId(null);
        }
      }
    };

    poll();
    pollInterval = setInterval(poll, 1500);
  },

  stopJobPolling: () => {
    if (pollInterval) {
      clearInterval(pollInterval);
      pollInterval = null;
    }
  },

  dismissActiveJob: () => {
    get().stopJobPolling();
    get().setActiveJobId(null);
    set({ activeJob: null });
  },

  cancelActiveJob: async (jobId) => {
    const targetId = jobId || get().activeJobId;
    if (!targetId) return false;

    const matchingJob = get().jobsList.find((j) => j.id === targetId);
    try {
      if (matchingJob?.kind === 'subtitle') {
        await apiClient.cancelSubtitleJob(targetId);
      } else if (matchingJob?.kind === 'publish') {
        await apiClient.cancelPublishJob(targetId, matchingJob.is_batch);
      } else {
        await apiClient.cancelJob(targetId);
      }
      showToast('Cancellation request sent', 'warning');
      if (targetId === get().activeJobId) {
        get().stopJobPolling();
        get().setActiveJobId(null);
        set({ activeJob: null });
      }
      get().loadJobsList();
      return true;
    } catch (err: any) {
      showToast(err.response?.data?.detail || 'Failed to cancel job', 'error');
      return false;
    }
  },

  pauseActiveJob: async (jobId) => {
    const targetId = jobId || get().activeJobId;
    if (!targetId) return false;
    const matchingJob = get().jobsList.find((j) => j.id === targetId);
    try {
      if (matchingJob?.kind === 'subtitle') {
        await apiClient.pauseSubtitleJob(targetId);
      } else if (matchingJob?.kind === 'publish') {
        await apiClient.pausePublishJob(targetId, matchingJob.is_batch);
      } else {
        await apiClient.pauseJob(targetId);
      }
      showToast('Job paused at current stage', 'info');
      if (targetId === get().activeJobId) {
        get().stopJobPolling();
        set((state) => ({
          activeJob: state.activeJob ? { ...state.activeJob, status: 'paused' } : state.activeJob,
        }));
      }
      get().loadJobsList();
      return true;
    } catch (err: any) {
      showToast(err.response?.data?.detail || 'Failed to pause job', 'error');
      return false;
    }
  },

  resumeActiveJob: async (jobId) => {
    const targetId = jobId || get().activeJobId;
    if (!targetId) return false;
    const matchingJob = get().jobsList.find((j) => j.id === targetId);
    try {
      if (matchingJob?.kind === 'subtitle') {
        await apiClient.resumeSubtitleJob(targetId);
      } else if (matchingJob?.kind === 'publish') {
        await apiClient.resumePublishJob(targetId, matchingJob.is_batch);
      } else {
        await apiClient.resumeJob(targetId);
      }
      restartPollingForJobKind(targetId, matchingJob, get().startJobPolling);
      showToast('Resuming job from checkpoint...', 'success');
      get().loadJobsList();
      return true;
    } catch (err: any) {
      showToast(err.response?.data?.detail || 'Failed to resume job', 'error');
      return false;
    }
  },

  retryJob: async (jobId) => {
    const matchingJob = get().jobsList.find((j) => j.id === jobId);
    try {
      if (matchingJob?.kind === 'subtitle') {
        await apiClient.retrySubtitleJob(jobId);
      } else if (matchingJob?.kind === 'publish') {
        await apiClient.retryPublishJob(jobId, matchingJob.is_batch);
      } else {
        await apiClient.retryJob(jobId);
      }
      restartPollingForJobKind(jobId, matchingJob, get().startJobPolling);
      showToast('Retrying from last failed stage...', 'info');
      get().loadJobsList();
      return true;
    } catch (err: any) {
      showToast(err.response?.data?.detail || 'Failed to retry job', 'error');
      return false;
    }
  },

  skipBatchJob: async (jobId) => {
    try {
      await apiClient.skipBatchPublishJob(jobId);
      showToast('Skipped failed clip and resuming batch...', 'info');
      get().loadJobsList();
      return true;
    } catch (err: any) {
      showToast(err.response?.data?.detail || 'Failed to skip batch clip', 'error');
      return false;
    }
  },

  deleteJob: async (jobId) => {
    const matchingJob = get().jobsList.find((j) => j.id === jobId);
    try {
      if (matchingJob?.kind === 'subtitle') {
        await apiClient.deleteSubtitleJob(jobId);
      } else if (matchingJob?.kind === 'publish') {
        await apiClient.deletePublishJob(jobId);
      } else {
        await apiClient.deleteJob(jobId);
      }
      set((state) => ({
        jobsList: state.jobsList.filter((j) => j.id !== jobId),
      }));
      showToast('Job removed', 'info');
    } catch {
      showToast('Failed to delete job', 'error');
    }
  },

  clearCompletedJobs: async () => {
    try {
      await Promise.all([
        apiClient.clearCompletedJobs(),
        apiClient.clearCompletedSubtitleJobs().catch(() => ({ success: true, removed: 0 })),
        apiClient.clearCompletedPublishJobs().catch(() => ({ success: true, removed: 0 })),
      ]);
      get().loadJobsList();
      showToast('Cleared completed jobs', 'info');
    } catch {
      showToast('Failed to clear jobs', 'error');
    }
  },

  deletePublishRecord: async (jobId) => {
    try {
      await apiClient.deletePublishRecord(jobId);
      set((state) => ({
        publishHistory: state.publishHistory.filter((p) => p.job_id !== jobId),
      }));
      showToast('Publish log removed', 'info');
    } catch {
      showToast('Failed to remove publish log', 'error');
    }
  },

  clearPublishHistory: async () => {
    try {
      await apiClient.clearAllPublishHistory();
      set({ publishHistory: [] });
      showToast('Publish history cleared', 'info');
    } catch {
      showToast('Failed to clear publish history', 'error');
    }
  },

  setJobFilter: (filter) => set({ activeJobFilter: filter }),
  setPublishFilter: (filter) => set({ activePublishFilter: filter }),
}));
