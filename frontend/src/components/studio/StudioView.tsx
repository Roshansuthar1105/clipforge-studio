import React, { useEffect } from 'react';
import {
  Link2,
  Sparkles,
  Play,
  Scissors,
  Eye,
  CheckCircle2,
  Flame,
  Zap,
  X,
  FolderOpen,
  RefreshCw,
  Rocket,
} from 'lucide-react';
import { useStudioStore } from '@/stores/useStudioStore';
import { useJobsStore } from '@/stores/useJobsStore';
import { CreateAndPostModal } from './CreateAndPostModal';
import { apiClient, showToast } from '@/api/client';
import { calculateMaxClipsForRange } from '@/utils/clipUtils';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Alert, AlertTitle, AlertDescription } from '@/components/ui/alert';
import { Separator } from '@/components/ui/separator';
import { cn } from '@/lib/utils';

export const StudioView: React.FC = () => {
  const {
    url,
    sourceFile,
    setUrl,
    metadata,
    cached,
    isLoadingPreview,
    downloadedVideos,
    isLoadingDownloads,
    loadDownloadedVideos,
    selectDownloadedVideo,
    fetchPreview,
    clearUrl,
    slicingMode,
    setSlicingMode,
    startTime,
    endTime,
    setTimelineRange,
    setTimelinePreset,
    clipLength,
    setClipLength,
    maxClips,
    setMaxClips,
    selectedStyle,
    setSelectedStyle,
    titleText,
    setTitleText,
    isScanningViral,
    viralScanProgress,
    viralScanStage,
    viralMoments,
    scanViralMoments,
    viralMaxClips,
    viralMinDuration,
    viralMaxDuration,
    viralForceRefresh,
    viralBurnSubtitles,
    viralIncludeTeaser,
    setViralSetting,
    savedViralScans,
    loadSavedViralScans,
    loadCachedViralScan,
    submitStudioJob,
    openCreateAndPostModal,
  } = useStudioStore();

  useEffect(() => {
    loadDownloadedVideos();
    loadSavedViralScans();
  }, [loadDownloadedVideos, loadSavedViralScans]);

  const { startJobPolling } = useJobsStore();

  const hasSource = Boolean(url.trim() || sourceFile);

  const handleUrlSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (url.trim()) fetchPreview(url);
  };

  const handleStartRender = async (isPreview = false) => {
    const jobId = await submitStudioJob(isPreview);
    if (jobId) {
      startJobPolling(jobId);
    }
  };

  const formatSeconds = (sec: number) => {
    const m = Math.floor(sec / 60);
    const s = Math.floor(sec % 60);
    return `${m}:${s < 10 ? '0' : ''}${s}`;
  };

  return (
    <div className="flex w-full flex-col gap-5 animate-in fade-in">
      {/* 1. Source Video URL Input Card */}
      <Card className="rounded-3xl p-5 sm:p-7">
        <CardHeader className="flex-col justify-between gap-2 p-0 pb-4 sm:flex-row sm:items-center">
          <div className="flex flex-col gap-1">
            <CardTitle className="flex items-center gap-2.5 font-['Outfit'] text-base font-black sm:text-lg">
              <span className="flex size-6 items-center justify-center rounded-lg border border-blue-500/35 bg-blue-500/15 text-xs font-bold text-blue-400">
                1
              </span>
              Source Video (YouTube or Downloaded)
            </CardTitle>
            <CardDescription>
              Paste a YouTube link or choose an already-downloaded video below to slice into 9:16 vertical clips.
            </CardDescription>
          </div>

          <div className="flex items-center gap-2 self-start sm:self-auto">
            {sourceFile && (
              <Badge variant="default" className="normal-case tracking-normal">
                <FolderOpen className="size-3" /> Local Video
              </Badge>
            )}
            {cached && (
              <Badge variant="success" className="normal-case tracking-normal">
                <CheckCircle2 className="size-3" /> Cached on Server
              </Badge>
            )}
          </div>
        </CardHeader>

        <CardContent className="flex flex-col gap-3 p-0">
          {/* Input & Fetch Bar */}
          <form onSubmit={handleUrlSubmit} className="flex flex-col gap-2.5 sm:flex-row">
            <div className="relative flex-1">
              <Link2 className="pointer-events-none absolute left-3.5 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
              <Input
                type="text"
                className="h-11 rounded-2xl pl-10 pr-10 text-sm"
                placeholder="https://www.youtube.com/watch?v=... or /media/downloads/..."
                value={url || sourceFile || ''}
                onChange={(e) => setUrl(e.target.value)}
                onBlur={() => {
                  if ((url || sourceFile) && !metadata) fetchPreview(url || sourceFile || '');
                }}
              />
              {(url || sourceFile) && (
                <button
                  type="button"
                  className="absolute right-3.5 top-1/2 -translate-y-1/2 cursor-pointer text-muted-foreground transition-colors hover:text-foreground"
                  onClick={clearUrl}
                  title="Clear"
                >
                  <X className="size-4" />
                </button>
              )}
            </div>

            <Button
              type="submit"
              size="lg"
              className="h-11 rounded-2xl px-6"
              disabled={isLoadingPreview || !hasSource}
            >
              {isLoadingPreview ? (
                <span>Fetching Details...</span>
              ) : (
                <>
                  <Sparkles data-icon="inline-start" />
                  Fetch Info
                </>
              )}
            </Button>

            <Button
              type="button"
              size="lg"
              className="h-11 rounded-2xl px-5 bg-gradient-to-r from-pink-600 via-purple-600 to-indigo-600 text-white shadow-lg shadow-pink-600/25 hover:from-pink-500 hover:to-indigo-500"
              disabled={!hasSource}
              onClick={openCreateAndPostModal}
              title="Configure clips, title/part layout, subtitles, accounts, tags & schedule in one workflow"
            >
              <Rocket data-icon="inline-start" />
              Create &amp; Post
            </Button>
          </form>

          {/* Downloaded Videos Quick Selector */}
          {downloadedVideos.length > 0 && (
            <div className="flex flex-col items-stretch gap-2 sm:flex-row sm:items-center">
              <div className="flex shrink-0 items-center gap-2 text-xs text-muted-foreground">
                <FolderOpen className="size-3.5 text-blue-400" />
                <span>Or pick downloaded ({downloadedVideos.length}):</span>
              </div>
              <div className="flex flex-1 items-center gap-2">
                <select
                  className="h-9 flex-1 rounded-xl border border-input bg-[#0c0e14] px-3 text-xs text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                  value={sourceFile || ''}
                  onChange={(e) => {
                    if (e.target.value) selectDownloadedVideo(e.target.value);
                  }}
                >
                  <option value="">-- Select a downloaded video --</option>
                  {downloadedVideos.map((d) => {
                    const fname = d.filename || d.name || '';
                    const label = d.title || d.clean_title || fname;
                    const metaSuffix = [
                      d.size_mb ? `${d.size_mb} MB` : '',
                      d.duration_formatted || (d.duration ? formatSeconds(d.duration) : ''),
                    ]
                      .filter(Boolean)
                      .join(' • ');
                    return (
                      <option key={fname} value={fname}>
                        {label}{metaSuffix ? ` (${metaSuffix})` : ''}
                      </option>
                    );
                  })}
                </select>
                <Button
                  variant="secondary"
                  size="icon"
                  onClick={loadDownloadedVideos}
                  title="Refresh downloaded videos"
                  disabled={isLoadingDownloads}
                >
                  <RefreshCw className={cn(isLoadingDownloads && 'animate-spin')} />
                </Button>
              </div>
            </div>
          )}

          {/* Video Preview Metadata Card */}
          {metadata && (
            <div className="mt-1 flex flex-col items-start gap-4 rounded-2xl border border-blue-500/20 bg-[#0d1018] p-4 sm:flex-row sm:items-center animate-in fade-in">
              <div className="relative aspect-video w-full shrink-0 overflow-hidden rounded-xl border border-border bg-black shadow-md sm:w-44">
                <img
                  src={metadata.thumbnail}
                  alt={metadata.title}
                  className="size-full object-cover"
                />
                <span className="absolute bottom-1.5 right-1.5 rounded bg-black/80 px-1.5 py-0.5 font-mono text-[10px] text-white">
                  {formatSeconds(metadata.duration)}
                </span>
              </div>

              <div className="flex flex-1 flex-col gap-2 min-w-0 w-full">
                <h4 className="line-clamp-2 text-sm font-bold leading-snug text-foreground">
                  {metadata.title}
                </h4>
                <div className="flex flex-wrap items-center gap-2.5 text-xs text-muted-foreground">
                  <span className="font-semibold text-blue-400">{metadata.channel}</span>
                  <span>•</span>
                  <span>Duration: {formatSeconds(metadata.duration)}</span>
                  {metadata.views && (
                    <>
                      <span>•</span>
                      <span>{metadata.views.toLocaleString()} views</span>
                    </>
                  )}
                </div>

                <Separator className="my-0.5" />

                <div className="flex flex-col gap-1">
                  <label className="text-[11px] font-bold text-slate-300">
                    Clip Title / YouTube Upload Title
                  </label>
                  <Input
                    type="text"
                    className="h-8 text-xs"
                    placeholder="Custom title prefix for clips and uploads..."
                    value={titleText}
                    onChange={(e) => setTitleText(e.target.value)}
                  />
                </div>
              </div>
            </div>
          )}
        </CardContent>
      </Card>

      {/* 2. Slicing Mode Toggle Cards */}
      <Card className="rounded-3xl p-5 sm:p-7">
        <CardHeader className="p-0 pb-4">
          <CardTitle className="flex items-center gap-2.5 font-['Outfit'] text-base font-black sm:text-lg">
            <span className="flex size-6 items-center justify-center rounded-lg border border-blue-500/35 bg-blue-500/15 text-xs font-bold text-blue-400">
              2
            </span>
            Select Slicing Mode
          </CardTitle>
          <CardDescription>
            Choose whether to slice consecutive chronological parts or auto-extract viral hooks with AI.
          </CardDescription>
        </CardHeader>

        <CardContent className="grid grid-cols-1 gap-4 p-0 md:grid-cols-2">
          <button
            type="button"
            className={cn(
              'relative cursor-pointer overflow-hidden rounded-2xl border p-5 text-left transition-all duration-150 active:scale-[0.99]',
              slicingMode === 'parts'
                ? 'border-blue-500 bg-blue-500/10 shadow-lg shadow-blue-500/10'
                : 'border-border bg-[#0c0e14] hover:border-white/20'
            )}
            onClick={() => setSlicingMode('parts')}
          >
            <div className="mb-2 flex items-center gap-2.5">
              <div className="flex size-8 items-center justify-center rounded-xl bg-blue-500/15 text-blue-400">
                <Scissors className="size-4" />
              </div>
              <span className="text-sm font-bold text-foreground">Sequential Part Slicing</span>
            </div>
            <p className="text-xs leading-relaxed text-muted-foreground">
              Splits video chronologically into Part 1, Part 2, Part 3... with custom duration, blurred 9:16 framing, and title banners.
            </p>
          </button>

          <button
            type="button"
            className={cn(
              'relative cursor-pointer overflow-hidden rounded-2xl border p-5 text-left transition-all duration-150 active:scale-[0.99]',
              slicingMode === 'viral'
                ? 'border-cyan-500 bg-cyan-500/10 shadow-lg shadow-cyan-500/10'
                : 'border-border bg-[#0c0e14] hover:border-white/20'
            )}
            onClick={() => setSlicingMode('viral')}
          >
            <div className="mb-2 flex items-center gap-2.5">
              <div className="flex size-8 items-center justify-center rounded-xl bg-cyan-500/15 text-cyan-400">
                <Flame className="size-4" />
              </div>
              <span className="text-sm font-bold text-foreground">AI Viral Moments (Opus Clip)</span>
              <Badge variant="purple">AI</Badge>
            </div>
            <p className="text-xs leading-relaxed text-muted-foreground">
              Groq Whisper + Llama 3.3 scans the transcript, scores virality (0–100), extracts opening hooks, and creates high-retention reels.
            </p>
          </button>
        </CardContent>
      </Card>

      {/* 3. Timeline Selection Card */}
      <Card className="rounded-3xl p-5 sm:p-7">
        <CardHeader className="flex-col justify-between gap-3 p-0 pb-4 sm:flex-row sm:items-center">
          <div className="flex flex-col gap-1">
            <CardTitle className="flex items-center gap-2.5 font-['Outfit'] text-base font-black sm:text-lg">
              <span className="flex size-6 items-center justify-center rounded-lg border border-blue-500/35 bg-blue-500/15 text-xs font-bold text-blue-400">
                3
              </span>
              Timeline Range
            </CardTitle>
            <CardDescription>
              Set start & end boundaries or select a quick-range preset.
            </CardDescription>
          </div>

          <div className="flex flex-wrap gap-1.5">
            {(['30s', '60s', '3m', 'full'] as const).map((p) => (
              <Button key={p} variant="outline" size="sm" onClick={() => setTimelinePreset(p)}>
                {p === 'full' ? 'Full Video' : p === '3m' ? 'First 3 Min' : `First ${p}`}
              </Button>
            ))}
          </div>
        </CardHeader>

        <CardContent className="grid grid-cols-1 gap-4 p-0 sm:grid-cols-2">
          <div className="flex flex-col gap-1.5 rounded-2xl border border-border bg-[#0c0e14] p-3.5">
            <label className="text-xs font-semibold text-muted-foreground">
              Start Offset (Seconds)
            </label>
            <Input
              type="number"
              min="0"
              className="font-mono text-sm"
              value={startTime}
              onChange={(e) => setTimelineRange(+e.target.value, endTime)}
            />
          </div>

          <div className="flex flex-col gap-1.5 rounded-2xl border border-border bg-[#0c0e14] p-3.5">
            <label className="text-xs font-semibold text-muted-foreground">
              End Offset (Seconds)
            </label>
            <Input
              type="number"
              min="1"
              className="font-mono text-sm"
              value={endTime}
              onChange={(e) => setTimelineRange(startTime, +e.target.value)}
            />
          </div>
        </CardContent>
      </Card>

      {/* 4. Mode-Specific Configurations */}
      {slicingMode === 'parts' ? (
        <Card className="flex flex-col gap-6 rounded-3xl p-5 sm:p-7">
          <CardHeader className="p-0">
            <CardTitle className="flex items-center gap-2.5 font-['Outfit'] text-base font-black sm:text-lg">
              <span className="flex size-6 items-center justify-center rounded-lg border border-blue-500/35 bg-blue-500/15 text-xs font-bold text-blue-400">
                4
              </span>
              Duration, Framing & Overlays
            </CardTitle>
          </CardHeader>

          <CardContent className="flex flex-col gap-6 p-0">
            {/* Sliders for length and count */}
            <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
              <div className="flex flex-col gap-3 rounded-2xl border border-border bg-[#0c0e14] p-4">
                <div className="flex items-center justify-between text-xs font-bold">
                  <span className="text-slate-300">Clip Duration</span>
                  <span className="font-mono text-sm text-blue-400">{clipLength}s</span>
                </div>
                <input
                  type="range"
                  min="15"
                  max="180"
                  step="5"
                  value={clipLength}
                  onChange={(e) => setClipLength(+e.target.value)}
                  className="w-full accent-blue-500"
                />
                <div className="flex gap-1.5">
                  {[30, 45, 60, 90].map((sec) => (
                    <Button
                      key={sec}
                      variant={clipLength === sec ? 'default' : 'secondary'}
                      size="sm"
                      onClick={() => setClipLength(sec)}
                    >
                      {sec}s
                    </Button>
                  ))}
                </div>
              </div>

              {(() => {
                const maxAllowedClips = calculateMaxClipsForRange(
                  startTime,
                  endTime,
                  clipLength,
                  metadata?.duration || 300
                );
                const displayedClips = Math.min(maxClips, maxAllowedClips);
                const isAtMax = displayedClips === maxAllowedClips;

                return (
                  <div className="flex flex-col gap-3 rounded-2xl border border-border bg-[#0c0e14] p-4">
                    <div className="flex items-center justify-between text-xs font-bold">
                      <span className="text-slate-300">Max Clips to Generate</span>
                      <div className="flex items-center gap-2">
                        {isAtMax && <Badge variant="default">= MAX</Badge>}
                        <span className="font-mono text-sm text-blue-400">{displayedClips}</span>
                      </div>
                    </div>
                    <input
                      type="range"
                      min="1"
                      max={maxAllowedClips}
                      step="1"
                      value={displayedClips}
                      onChange={(e) => setMaxClips(+e.target.value)}
                      className="w-full accent-blue-500"
                    />
                    <div className="flex items-center justify-between text-[11px] text-muted-foreground">
                      <span>
                        Auto max {maxAllowedClips} {maxAllowedClips === 1 ? 'clip' : 'clips'} at {clipLength}s each
                      </span>
                      {!isAtMax && (
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => setMaxClips(maxAllowedClips)}
                        >
                          = Max ({maxAllowedClips})
                        </Button>
                      )}
                    </div>
                  </div>
                );
              })()}
            </div>

            {/* Framing mode cards */}
            <div className="flex flex-col gap-2.5">
              <label className="text-xs font-bold text-muted-foreground">
                9:16 Vertical Framing Format
              </label>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                {[
                  { id: 'blur', label: 'Dynamic Blurred Background', desc: 'Center video with blurred background expansion' },
                  { id: 'crop', label: 'Center Crop', desc: 'Direct 9:16 vertical crop centered on action' },
                  { id: 'fit', label: 'Original Scale', desc: 'Standard video letterbox with black top/bottom bars' },
                ].map((m) => (
                  <button
                    key={m.id}
                    type="button"
                    className={cn(
                      'cursor-pointer rounded-2xl border p-3.5 text-left transition-all duration-150 active:scale-[0.99]',
                      selectedStyle === m.id
                        ? 'border-blue-500 bg-blue-500/12 text-foreground shadow-md'
                        : 'border-border bg-[#0c0e14] text-muted-foreground hover:border-white/20 hover:text-foreground'
                    )}
                    onClick={() => setSelectedStyle(m.id as any)}
                  >
                    <div className="text-xs font-bold text-foreground">{m.label}</div>
                    <div className="mt-1 text-[11px] text-muted-foreground">{m.desc}</div>
                  </button>
                ))}
              </div>
            </div>

            {/* Clean Video Slicing Note */}
            <Alert>
              <Sparkles />
              <div className="flex flex-col gap-0.5">
                <AlertTitle>Clean Video Slicing (No Baked-In Text)</AlertTitle>
                <AlertDescription>
                  Clips are sliced clean without permanent burned-in titles or Part numbers. You can customize, style, and preview dynamic text overlays, Part counters, and voice-synced Hinglish subtitles inside the <strong className="text-blue-300">Subtitle & Caption Studio</strong>.
                </AlertDescription>
              </div>
            </Alert>
          </CardContent>
        </Card>
      ) : (
        /* AI Viral Moments Slicing Config */
        <Card className="flex flex-col gap-4 rounded-3xl p-5 sm:p-7">
          <CardHeader className="flex-col justify-between gap-3 p-0 sm:flex-row sm:items-center">
            <div className="flex flex-col gap-1">
              <CardTitle className="flex items-center gap-2.5 font-['Outfit'] text-base font-black sm:text-lg">
                <span className="flex size-6 items-center justify-center rounded-lg border border-cyan-500/35 bg-cyan-500/15 text-xs font-bold text-cyan-400">
                  4
                </span>
                AI Viral Moments Engine
              </CardTitle>
              <CardDescription>
                Groq Whisper transcribes audio into word-level timestamps & Llama 3.3 identifies viral hooks.
              </CardDescription>
            </div>

            <Button
              size="lg"
              className="bg-cyan-600 text-white hover:bg-cyan-500"
              onClick={scanViralMoments}
              disabled={isScanningViral || !hasSource}
            >
              <Zap data-icon="inline-start" />
              {isScanningViral ? `Scanning (${viralScanProgress}%)...` : 'Scan Viral Moments'}
            </Button>
          </CardHeader>

          <CardContent className="flex flex-col gap-4 p-0">
            {isScanningViral && (
              <div className="flex flex-col gap-1.5 rounded-2xl border border-cyan-500/30 bg-cyan-500/5 p-3">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-medium text-cyan-300">{viralScanStage || 'Analyzing transcript...'}</span>
                  <span className="font-mono font-bold text-cyan-400">{viralScanProgress}%</span>
                </div>
                <div className="h-2 w-full overflow-hidden rounded-full bg-slate-800">
                  <div
                    className="h-full rounded-full bg-gradient-to-r from-cyan-500 to-blue-500 transition-all duration-300"
                    style={{ width: `${Math.max(5, viralScanProgress)}%` }}
                  />
                </div>
              </div>
            )}

            <div className="flex flex-wrap items-center gap-4 rounded-2xl border border-border bg-[#0c0e14] p-3 text-xs text-slate-300">
              <label className="flex items-center gap-2">
                <span className="text-muted-foreground">Clips:</span>
                <input
                  type="number"
                  min={1}
                  max={15}
                  value={viralMaxClips}
                  onChange={(e) => setViralSetting('viralMaxClips', Math.min(15, Math.max(1, Number(e.target.value) || 1)))}
                  className="w-14 rounded-lg border border-border bg-slate-900 px-2 py-1 text-center font-mono text-xs text-foreground"
                />
              </label>
              <label className="flex items-center gap-2">
                <span className="text-muted-foreground">Duration (s):</span>
                <input
                  type="number"
                  min={15}
                  max={90}
                  value={viralMinDuration}
                  onChange={(e) => setViralSetting('viralMinDuration', Math.min(90, Math.max(15, Number(e.target.value) || 25)))}
                  className="w-14 rounded-lg border border-border bg-slate-900 px-2 py-1 text-center font-mono text-xs text-foreground"
                />
                <span className="text-muted-foreground">-</span>
                <input
                  type="number"
                  min={30}
                  max={180}
                  value={viralMaxDuration}
                  onChange={(e) => setViralSetting('viralMaxDuration', Math.min(180, Math.max(30, Number(e.target.value) || 75)))}
                  className="w-14 rounded-lg border border-border bg-slate-900 px-2 py-1 text-center font-mono text-xs text-foreground"
                />
              </label>
              <label className="flex cursor-pointer items-center gap-2">
                <input
                  type="checkbox"
                  checked={viralForceRefresh}
                  onChange={(e) => setViralSetting('viralForceRefresh', e.target.checked)}
                  className="accent-cyan-500"
                />
                <span>Force Re-scan</span>
              </label>
              <label className="flex cursor-pointer items-center gap-2">
                <input
                  type="checkbox"
                  checked={viralIncludeTeaser}
                  onChange={(e) => setViralSetting('viralIncludeTeaser', e.target.checked)}
                  className="accent-cyan-500"
                />
                <span>Prepend 1-5s Shocking Hook Trailer</span>
              </label>
              <label className="flex cursor-pointer items-center gap-2">
                <input
                  type="checkbox"
                  checked={viralBurnSubtitles}
                  onChange={(e) => setViralSetting('viralBurnSubtitles', e.target.checked)}
                  className="accent-cyan-500"
                />
                <span>Auto-Burn Word-by-Word Subtitles</span>
              </label>
            </div>

            {savedViralScans.length > 0 && (
              <div className="flex flex-wrap items-center gap-2 rounded-2xl border border-border bg-[#0c0e14] px-3 py-2 text-xs">
                <span className="font-semibold text-muted-foreground">Load Saved Scan:</span>
                <select
                  defaultValue=""
                  onChange={(e) => {
                    if (e.target.value) loadCachedViralScan(e.target.value);
                  }}
                  className="max-w-xs rounded-lg border border-border bg-slate-900 px-2.5 py-1 text-xs text-foreground"
                >
                  <option value="" disabled>
                    Select a previously scanned video...
                  </option>
                  {savedViralScans.map((s) => (
                    <option key={s.video_id} value={s.video_id}>
                      {s.video_title} ({s.total_moments} clips · Top {s.top_score}/100)
                    </option>
                  ))}
                </select>
              </div>
            )}

            {viralMoments.length > 0 && (
              <div className="flex flex-col gap-3 pt-1">
                <h3 className="text-xs font-bold uppercase tracking-wider text-muted-foreground">
                  Ranked Viral Hooks ({viralMoments.length})
                </h3>
                {viralMoments.map((m, idx) => (
                  <div
                    key={idx}
                    className="flex flex-col justify-between gap-3 rounded-2xl border border-border bg-[#0c0e14] p-4 sm:flex-row sm:items-center"
                  >
                    <div className="flex flex-col gap-1">
                      <div className="flex items-center gap-2">
                        <span className="text-sm font-bold text-foreground">{m.headline}</span>
                        <Badge variant={m.virality_score >= 90 ? 'success' : 'purple'}>
                          {m.virality_score} / 100
                        </Badge>
                      </div>
                      <p className="text-xs italic text-slate-300">"{m.hook}"</p>
                      <p className="text-[11px] text-muted-foreground">{m.reason}</p>
                      <div className="flex items-center gap-3 font-mono text-[11px] text-blue-400">
                        <span>
                          {formatSeconds(m.start_time)} - {formatSeconds(m.end_time)}
                        </span>
                        <span>({Math.round(m.duration)}s)</span>
                      </div>
                    </div>
                    <Button
                      size="sm"
                      variant="secondary"
                      className="shrink-0"
                      onClick={async () => {
                        try {
                          const res = await apiClient.sliceViralMoments({
                            moments: [m],
                            url: sourceFile ? undefined : url.trim(),
                            source_file: sourceFile || undefined,
                            include_teaser_hook: viralIncludeTeaser,
                            burn_subtitles: viralBurnSubtitles,
                          });
                          showToast('Creating viral reel in background...', 'success');
                          startJobPolling(res.job_id);
                        } catch {
                          showToast('Failed to queue viral reel', 'error');
                        }
                      }}
                    >
                      <Play data-icon="inline-start" className="size-3.5" />
                      Create Reel
                    </Button>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {/* 5. Primary Action Buttons */}
      <div className="flex flex-col gap-3 pt-1 sm:flex-row">
        <Button
          variant="secondary"
          size="lg"
          className="h-12 flex-1 rounded-2xl font-bold"
          onClick={() => handleStartRender(true)}
          disabled={!hasSource}
        >
          <Eye data-icon="inline-start" />
          Preview First Clip (Fast Slice)
        </Button>

        <Button
          size="lg"
          className="h-12 flex-[2] rounded-2xl bg-gradient-to-r from-blue-600 to-cyan-600 text-sm font-bold text-white shadow-xl shadow-blue-600/25 hover:from-blue-500 hover:to-cyan-500"
          onClick={() => handleStartRender(false)}
          disabled={!hasSource}
        >
          <Play data-icon="inline-start" className="fill-current" />
          {slicingMode === 'viral' && viralMoments.length > 0
            ? `Slice ${viralMoments.length} Viral Moments`
            : 'Render All 9:16 Vertical Clips'}
        </Button>

        <Button
          type="button"
          size="lg"
          className="h-12 flex-1 rounded-2xl bg-gradient-to-r from-pink-600 to-purple-600 text-sm font-bold text-white shadow-xl shadow-pink-600/25 hover:from-pink-500 hover:to-purple-500"
          onClick={openCreateAndPostModal}
          disabled={!hasSource}
        >
          <Rocket data-icon="inline-start" />
          Create &amp; Post
        </Button>
      </div>

      <CreateAndPostModal />
    </div>
  );
};
