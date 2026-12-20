import React, { useEffect, useMemo } from 'react';
import {
  Film,
  Folder,
  FolderOpen,
  ChevronDown,
  ChevronRight,
  Play,
  Share2,
  Trash2,
  Subtitles,
  Download,
  HardDrive,
  Sparkles,
  Scissors,
  CheckSquare,
  Square,
  Search,
  Clock,
  Check,
  Calendar,
} from 'lucide-react';
import { useLibraryStore } from '@/stores/useLibraryStore';
import { sortClipsByPart } from '@/utils/clipUtils';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Card } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Separator } from '@/components/ui/separator';
import { Tabs, TabsList, TabsTrigger } from '@/components/ui/tabs';
import {
  Empty,
  EmptyHeader,
  EmptyMedia,
  EmptyTitle,
  EmptyDescription,
} from '@/components/ui/empty';
import { cn } from '@/lib/utils';

interface LibraryViewProps {
  onOpenPhonePlayer: (url: string, name: string) => void;
  onOpenSubtitleStudio: (name: string, url: string, groupOptions?: { folderPath: string; count: number }) => void;
  onOpenPublishModal: (clips: { name: string; url: string; thumb?: string }[], initialMode?: 'now' | 'schedule') => void;
  onOpenViralModal: (sourceFile: string) => void;
  onSliceInStudio: (downloadUrl: string) => void;
}

export const LibraryView: React.FC<LibraryViewProps> = ({
  onOpenPhonePlayer,
  onOpenSubtitleStudio,
  onOpenPublishModal,
  onOpenViralModal,
  onSliceInStudio,
}) => {
  const {
    activeTab,
    setActiveTab,
    clips,
    groupedClips,
    downloads,
    collapsedFolders,
    selectedClips,
    storageMetrics,
    searchQuery,
    loadLibraryData,
    toggleFolder,
    expandAllFolders,
    toggleClipSelection,
    toggleFolderSelection,
    clearSelection,
    deleteClip,
    deleteFolder,
    deleteDownload,
    cleanMediaStorage,
    setSearchQuery,
  } = useLibraryStore();

  useEffect(() => {
    loadLibraryData();

    const handleRefresh = () => loadLibraryData();
    window.addEventListener('clipforge:refresh-library', handleRefresh);
    return () => window.removeEventListener('clipforge:refresh-library', handleRefresh);
  }, [loadLibraryData]);

  const selectedClipsArray = useMemo(
    () => sortClipsByPart(clips.filter((c) => selectedClips.has(c.id || c.name))),
    [clips, selectedClips]
  );

  const normalizedQuery = searchQuery.trim().toLowerCase();

  const filteredGroups = useMemo(
    () =>
      groupedClips
        .map((g) => ({
          ...g,
          clips: g.clips.filter((c) =>
            normalizedQuery ? c.name.toLowerCase().includes(normalizedQuery) : true
          ),
        }))
        .filter((g) => g.clips.length > 0 || !normalizedQuery),
    [groupedClips, normalizedQuery]
  );

  const filteredDownloads = useMemo(
    () =>
      downloads.filter((d) => {
        const title = d.title || d.clean_title || d.filename || d.name || '';
        return normalizedQuery ? title.toLowerCase().includes(normalizedQuery) : true;
      }),
    [downloads, normalizedQuery]
  );

  const diskMb =
    typeof storageMetrics?.total_mb === 'number'
      ? `${storageMetrics.total_mb} MB`
      : typeof (storageMetrics as any)?.total_storage_mb === 'number'
      ? `${(storageMetrics as any).total_storage_mb} MB`
      : '0 MB';

  return (
    <div className="flex flex-col gap-6 pb-12 animate-in fade-in">
      {/* Top Header & Storage Bar */}
      <div className="flex flex-col items-stretch justify-between gap-4 lg:flex-row lg:items-center">
        <Tabs value={activeTab} onValueChange={(v) => setActiveTab(v as 'clips' | 'downloads')}>
          <TabsList>
            <TabsTrigger value="clips">
              <Film className="size-4" />
              <span>Rendered 9:16 Clips</span>
              <span className="rounded-full bg-white/20 px-2 py-0.5 font-mono text-[10px] font-bold">
                {clips.length}
              </span>
            </TabsTrigger>
            <TabsTrigger value="downloads">
              <Download className="size-4" />
              <span>Source Downloads</span>
              <span className="rounded-full bg-white/20 px-2 py-0.5 font-mono text-[10px] font-bold">
                {downloads.length}
              </span>
            </TabsTrigger>
          </TabsList>
        </Tabs>

        {/* Search & Storage Controls */}
        <div className="flex flex-wrap items-center gap-3">
          <div className="relative flex-1 sm:w-64">
            <Search className="pointer-events-none absolute left-3.5 top-1/2 z-10 size-4 -translate-y-1/2 text-muted-foreground" />
            <Input
              type="text"
              placeholder="Search reels or titles..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="pl-10 pr-4"
            />
          </div>

          <div className="flex items-center gap-3 rounded-2xl border border-border bg-card px-3.5 py-2 text-xs text-slate-300 shadow-sm backdrop-blur-md">
            <div className="flex items-center gap-2">
              <HardDrive className="size-4 text-blue-400" />
              <span>
                Disk: <strong className="font-mono text-foreground">{diskMb}</strong>
              </span>
            </div>
            <Separator orientation="vertical" className="h-4" />
            <button
              type="button"
              className="cursor-pointer text-[11px] font-semibold text-muted-foreground transition-colors hover:text-rose-400"
              onClick={() => cleanMediaStorage('downloads')}
              title="Delete all cached downloaded source videos"
            >
              Clean Sources
            </button>
            <span className="text-white/20">•</span>
            <button
              type="button"
              className="cursor-pointer text-[11px] font-semibold text-muted-foreground transition-colors hover:text-rose-400"
              onClick={() => cleanMediaStorage('clips')}
              title="Delete all rendered clips"
            >
              Clean Clips
            </button>
          </div>
        </div>
      </div>

      {activeTab === 'clips' ? (
        <div className="flex flex-col gap-6">
          {/* Controls Bar */}
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <Button variant="secondary" size="sm" onClick={() => expandAllFolders(true)}>
                Expand Folders
              </Button>
              <Button variant="secondary" size="sm" onClick={() => expandAllFolders(false)}>
                Collapse Folders
              </Button>
            </div>

            {selectedClips.size > 0 && (
              <div className="flex items-center gap-3 rounded-2xl border border-blue-500/40 bg-blue-950/60 px-4 py-2 shadow-lg shadow-blue-500/10 animate-in fade-in">
                <span className="text-xs font-bold text-blue-200">
                  {selectedClips.size} reel{selectedClips.size > 1 ? 's' : ''} selected
                </span>
                <Button
                  size="sm"
                  className="bg-gradient-to-r from-blue-600 to-cyan-600 text-white hover:from-blue-500 hover:to-cyan-500"
                  onClick={() =>
                    onOpenPublishModal(
                      selectedClipsArray.map((c) => ({
                        name: c.name,
                        url: c.url,
                        thumb: c.thumb_url,
                      })),
                      'now'
                    )
                  }
                >
                  <Share2 data-icon="inline-start" />
                  Publish Selected ({selectedClips.size})
                </Button>
                <Button
                  size="sm"
                  className="bg-gradient-to-r from-purple-600 to-indigo-600 text-white hover:from-purple-500 hover:to-indigo-500"
                  onClick={() =>
                    onOpenPublishModal(
                      selectedClipsArray.map((c) => ({
                        name: c.name,
                        url: c.url,
                        thumb: c.thumb_url,
                      })),
                      'schedule'
                    )
                  }
                >
                  <Calendar data-icon="inline-start" />
                  Schedule Selected ({selectedClips.size})
                </Button>
                <Button variant="ghost" size="sm" onClick={clearSelection}>
                  Clear
                </Button>
              </div>
            )}
          </div>

          {/* Grouped Folders */}
          {filteredGroups.length === 0 ? (
            <Empty>
              <EmptyHeader>
                <EmptyMedia variant="icon">
                  <Film />
                </EmptyMedia>
                <EmptyTitle>No rendered clips found</EmptyTitle>
                <EmptyDescription>
                  Paste a YouTube URL in the Studio tab and render 9:16 vertical reels to see them neatly organized here.
                </EmptyDescription>
              </EmptyHeader>
            </Empty>
          ) : (
            <div className="flex flex-col gap-5">
              {filteredGroups.map((group) => {
                const isCollapsed = collapsedFolders.has(group.folderName);
                const allSelected = group.clips.every((c) => selectedClips.has(c.id || c.name));

                return (
                  <Card key={group.folderName} className="overflow-hidden">
                    {/* Folder Header */}
                    <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border bg-[#0d1017] p-4">
                      <div
                        className="flex min-w-[200px] flex-1 cursor-pointer items-center gap-3"
                        onClick={() => toggleFolder(group.folderName)}
                      >
                        <div className="flex size-8 items-center justify-center rounded-xl border border-border bg-white/5 text-muted-foreground transition-colors hover:text-foreground">
                          {isCollapsed ? (
                            <ChevronRight className="size-4" />
                          ) : (
                            <ChevronDown className="size-4" />
                          )}
                        </div>
                        {isCollapsed ? (
                          <Folder className="size-5 text-blue-400" />
                        ) : (
                          <FolderOpen className="size-5 text-blue-400" />
                        )}
                        <h3 className="max-w-xl break-words text-sm font-bold text-foreground" title={group.folderTitle}>
                          {group.folderTitle}
                        </h3>
                        <Badge variant="default" className="font-mono">
                          {group.clips.length} reel{group.clips.length > 1 ? 's' : ''}
                        </Badge>
                      </div>

                      {/* Folder Actions */}
                      <div className="flex items-center gap-2">
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() => toggleFolderSelection(group.folderName, !allSelected)}
                        >
                          {allSelected ? (
                            <>
                              <CheckSquare data-icon="inline-start" className="text-blue-400" />
                              Deselect All
                            </>
                          ) : (
                            <>
                              <Square data-icon="inline-start" />
                              Select All
                            </>
                          )}
                        </Button>

                        <Button
                          variant="outline"
                          size="sm"
                          className="border-purple-500/30 bg-purple-500/10 text-purple-300 hover:bg-purple-500/20 hover:text-purple-200"
                          onClick={() =>
                            onOpenPublishModal(
                              sortClipsByPart(group.clips).map((c) => ({
                                name: c.name,
                                url: c.url,
                                thumb: c.thumb_url,
                              })),
                              'schedule'
                            )
                          }
                          title="Upload & schedule all clips in this folder on YouTube / Facebook"
                        >
                          <Calendar data-icon="inline-start" />
                          Schedule Folder
                        </Button>

                        <Button
                          variant="outline"
                          size="sm"
                          className="border-blue-500/30 bg-blue-500/10 text-blue-300 hover:bg-blue-500/20 hover:text-blue-200"
                          onClick={() =>
                            onOpenSubtitleStudio(group.clips[0]?.name || '', group.clips[0]?.url || '', {
                              folderPath: group.clips[0]?.folder_path || group.folderName,
                              count: group.clips.length,
                            })
                          }
                          title="Mount and burn subtitles across all reels in this folder"
                        >
                          <Subtitles data-icon="inline-start" />
                          Mount Subtitles
                        </Button>

                        <Button
                          variant="secondary"
                          size="icon"
                          className="hover:border-rose-500/30 hover:bg-rose-500/15 hover:text-rose-400"
                          onClick={() => deleteFolder(group.folderName, group.folderTitle)}
                          title="Delete folder and all clips"
                        >
                          <Trash2 />
                        </Button>
                      </div>
                    </div>

                    {/* Clips Grid */}
                    {!isCollapsed && (
                      <div className="grid grid-cols-2 gap-4 p-5 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 xl:grid-cols-6">
                        {group.clips.map((clip) => {
                          const isSelected = selectedClips.has(clip.id || clip.name);

                          return (
                            <div
                              key={clip.id || clip.name}
                              className={cn(
                                'group flex flex-col overflow-hidden rounded-2xl border bg-[#0c0e14] transition-all duration-200 hover:-translate-y-0.5',
                                isSelected
                                  ? 'border-blue-500 ring-1 ring-blue-500/50 shadow-xl shadow-blue-500/20'
                                  : 'border-border hover:border-white/25 hover:shadow-xl'
                              )}
                            >
                              {/* 9:16 Vertical Phone Preview Frame */}
                              <div className="relative aspect-[9/16] select-none overflow-hidden bg-black">
                                <img
                                  src={
                                    clip.thumb_url ||
                                    `/media/clip-thumbs/${encodeURIComponent(clip.relative_path || clip.name)}`
                                  }
                                  alt={clip.name}
                                  className="size-full object-cover transition-transform duration-500 group-hover:scale-[1.03]"
                                  onError={(e: any) => {
                                    e.target.style.display = 'none';
                                  }}
                                />

                                <div className="pointer-events-none absolute inset-x-0 top-0 h-16 bg-gradient-to-b from-black/70 to-transparent" />
                                <div className="pointer-events-none absolute inset-x-0 bottom-0 h-16 bg-gradient-to-t from-black/70 to-transparent" />

                                {/* Checkbox Selector (Top-Left) */}
                                <div
                                  className="absolute top-2.5 left-2.5 z-10 cursor-pointer"
                                  onClick={(e) => {
                                    e.stopPropagation();
                                    toggleClipSelection(clip.id || clip.name);
                                  }}
                                >
                                  <div
                                    className={cn(
                                      'flex size-6 items-center justify-center rounded-lg border transition-all',
                                      isSelected
                                        ? 'border-blue-400 bg-blue-600 text-white shadow-md shadow-blue-500/40'
                                        : 'border-white/30 bg-black/60 text-transparent backdrop-blur-md hover:border-white/60'
                                    )}
                                  >
                                    <Check className="size-3.5 stroke-[3]" />
                                  </div>
                                </div>

                                {/* Size Badge (Top-Right) */}
                                <div className="pointer-events-none absolute top-2.5 right-2.5 rounded-full border border-white/10 bg-black/65 px-2 py-0.5 font-mono text-[10px] text-slate-300 backdrop-blur-md">
                                  {clip.size_mb} MB
                                </div>

                                {/* Part Badge (Bottom-Left) */}
                                {clip.part_label && (
                                  <div className="pointer-events-none absolute bottom-2.5 left-2.5 z-10 rounded-lg border border-blue-400/40 bg-blue-600/90 px-2.5 py-0.5 text-[10px] font-black uppercase tracking-wider text-white shadow-lg backdrop-blur-md">
                                    {clip.part_label}
                                  </div>
                                )}

                                {/* Hover Play Overlay */}
                                <div
                                  className="absolute inset-0 flex cursor-pointer items-center justify-center bg-black/40 opacity-0 backdrop-blur-[2px] transition-opacity group-hover:opacity-100"
                                  onClick={() => onOpenPhonePlayer(clip.url, clip.name)}
                                >
                                  <div className="flex size-12 items-center justify-center rounded-full bg-gradient-to-tr from-blue-600 to-cyan-500 text-white shadow-xl shadow-blue-500/40 transition-transform group-hover:scale-105">
                                    <Play className="ml-0.5 size-5 fill-current" />
                                  </div>
                                </div>
                              </div>

                              {/* Card Body */}
                              <div className="flex flex-1 flex-col justify-between gap-2.5 p-3">
                                <h4
                                  className="select-text break-words text-xs font-semibold leading-relaxed text-foreground transition-colors group-hover:text-blue-300"
                                  title={clip.name}
                                >
                                  {clip.name}
                                </h4>

                                {/* Action Buttons Strip */}
                                <div className="grid grid-cols-4 gap-1 border-t border-border pt-1.5">
                                  <Button
                                    variant="secondary"
                                    size="icon"
                                    className="w-full hover:border-blue-500/40 hover:bg-blue-500/15 hover:text-blue-300"
                                    onClick={() => onOpenSubtitleStudio(clip.name, clip.url)}
                                    title="Open Subtitle Studio"
                                  >
                                    <Subtitles />
                                  </Button>

                                  <Button
                                    variant="secondary"
                                    size="icon"
                                    className="w-full hover:border-cyan-500/40 hover:bg-cyan-500/15 hover:text-cyan-300"
                                    onClick={() =>
                                      onOpenPublishModal([{ name: clip.name, url: clip.url, thumb: clip.thumb_url }])
                                    }
                                    title="Publish / Schedule Reel"
                                  >
                                    <Share2 />
                                  </Button>

                                  <a
                                    href={clip.url}
                                    download={clip.name}
                                    className="inline-flex h-8 w-full items-center justify-center rounded-xl border border-border bg-secondary text-secondary-foreground transition-all hover:border-emerald-500/40 hover:bg-emerald-500/15 hover:text-emerald-300 active:scale-[0.98]"
                                    title="Download MP4"
                                  >
                                    <Download className="size-3.5" />
                                  </a>

                                  <Button
                                    variant="secondary"
                                    size="icon"
                                    className="w-full hover:border-rose-500/40 hover:bg-rose-500/15 hover:text-rose-400"
                                    onClick={() => deleteClip(clip.id || clip.name, clip.name)}
                                    title="Delete clip"
                                  >
                                    <Trash2 />
                                  </Button>
                                </div>
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    )}
                  </Card>
                );
              })}
            </div>
          )}
        </div>
      ) : (
        /* Source Downloads View */
        <div className="flex flex-col gap-3">
          {filteredDownloads.length === 0 ? (
            <Empty>
              <EmptyHeader>
                <EmptyMedia variant="icon">
                  <Download />
                </EmptyMedia>
                <EmptyTitle>No cached source downloads</EmptyTitle>
                <EmptyDescription>
                  Downloaded YouTube videos will appear here for instant slicing and Opus Clip AI moment detection without re-downloading.
                </EmptyDescription>
              </EmptyHeader>
            </Empty>
          ) : (
            filteredDownloads.map((item) => {
              const filename = item.filename || item.name || '';
              const title = item.title || item.clean_title || filename || 'Untitled Video';
              const durationSec = typeof item.duration === 'number' && !isNaN(item.duration) ? Math.round(item.duration) : 0;
              const durationFormatted =
                item.duration_formatted ||
                (durationSec > 0
                  ? durationSec >= 60
                    ? `${Math.floor(durationSec / 60)}m ${durationSec % 60}s`
                    : `${durationSec}s`
                  : null);

              return (
                <Card
                  key={filename}
                  className="flex flex-col items-start justify-between gap-4 p-5 hover:border-blue-500/35 md:flex-row md:items-center"
                >
                  <div className="flex items-start gap-4">
                    <div className="flex size-12 shrink-0 items-center justify-center rounded-2xl border border-blue-500/30 bg-blue-500/15 text-blue-400">
                      <Film className="size-6" />
                    </div>
                    <div className="flex flex-col gap-1.5">
                      <h4 className="break-words text-sm font-bold text-foreground">{title}</h4>
                      <div className="flex items-center gap-3 font-mono text-xs text-muted-foreground">
                        <Badge variant="secondary" className="font-mono">
                          {typeof item.size_mb === 'number' ? item.size_mb : 0} MB
                        </Badge>
                        {durationFormatted && (
                          <>
                            <span>•</span>
                            <span className="flex items-center gap-1">
                              <Clock className="size-3.5 text-slate-500" />
                              {durationFormatted}
                            </span>
                          </>
                        )}
                      </div>
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center gap-2 self-end md:self-center">
                    <Button
                      variant="outline"
                      size="sm"
                      className="border-cyan-500/40 bg-cyan-500/10 text-cyan-300 hover:bg-cyan-500/20"
                      onClick={() => onOpenViralModal(filename)}
                    >
                      <Sparkles data-icon="inline-start" />
                      Detect Viral Moments
                    </Button>

                    <Button
                      variant="outline"
                      size="sm"
                      className="border-blue-500/40 bg-blue-500/10 text-blue-300 hover:bg-blue-500/20"
                      onClick={() => onSliceInStudio(filename)}
                    >
                      <Scissors data-icon="inline-start" />
                      Slice in Studio
                    </Button>

                    <Button
                      variant="secondary"
                      size="icon"
                      className="hover:border-rose-500/40 hover:bg-rose-500/15 hover:text-rose-400"
                      onClick={() => deleteDownload(filename)}
                      title="Delete source video"
                    >
                      <Trash2 />
                    </Button>
                  </div>
                </Card>
              );
            })
          )}
        </div>
      )}
    </div>
  );
};
