import React, { useState } from 'react';
import {
  Scissors,
  Wand2,
  ListChecks,
  Film,
  Radio,
  HardDrive,
  LogOut,
  ChevronDown,
  Menu,
  X,
  Gauge,
} from 'lucide-react';
import { useAuthStore } from '@/stores/useAuthStore';
import { useJobsStore } from '@/stores/useJobsStore';
import { useLibraryStore } from '@/stores/useLibraryStore';
import { useAccountsStore } from '@/stores/useAccountsStore';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Separator } from '@/components/ui/separator';
import { cn } from '@/lib/utils';

export type AppView = 'studio' | 'jobs' | 'library' | 'accounts' | 'subtitles' | 'viral' | 'guide' | 'speedtest';

interface HeaderProps {
  currentView: AppView;
  onSwitchView: (view: AppView) => void;
}

export const Header: React.FC<HeaderProps> = ({ currentView, onSwitchView }) => {
  const { user, dbConnected, openAuthModal, logout } = useAuthStore();
  const { jobsList } = useJobsStore();
  const { clips, storageMetrics } = useLibraryStore();
  const { accounts } = useAccountsStore();

  const [dropdownOpen, setDropdownOpen] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const activeNavId =
    currentView === 'subtitles'
      ? null
      : currentView === 'viral'
      ? null
      : currentView === 'guide'
      ? 'accounts'
      : currentView;

  const runningJobsCount = jobsList.filter(
    (j) =>
      j.status === 'queued' ||
      j.status === 'pending' ||
      j.status === 'downloading' ||
      j.status === 'slicing' ||
      j.status === 'processing' ||
      j.status === 'uploading' ||
      j.status === 'running'
  ).length;

  interface NavItem {
    id: 'studio' | 'jobs' | 'library' | 'accounts';
    label: string;
    icon: React.ComponentType<{ className?: string }>;
    count: number | null;
    alert?: boolean;
  }

  const navItems: NavItem[] = [
    { id: 'studio', label: 'Studio', icon: Wand2, count: null },
    { id: 'jobs', label: 'Job Queue', icon: ListChecks, count: runningJobsCount > 0 ? runningJobsCount : null, alert: true },
    { id: 'library', label: 'Library', icon: Film, count: clips.length > 0 ? clips.length : null },
    { id: 'accounts', label: 'Accounts', icon: Radio, count: accounts.length > 0 ? accounts.length : null },
  ];

  const handleNavClick = (view: AppView) => {
    onSwitchView(view);
    setMobileMenuOpen(false);
  };

  const storageMb =
    typeof storageMetrics?.total_mb === 'number'
      ? `${storageMetrics.total_mb} MB`
      : typeof (storageMetrics as any)?.total_storage_mb === 'number'
      ? `${(storageMetrics as any).total_storage_mb} MB`
      : 'Storage';

  return (
    <header className="sticky top-0 z-40 w-full border-b border-border bg-[#090a0f]/85 backdrop-blur-2xl transition-all">
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
        {/* Brand Logo */}
        <button
          type="button"
          className="group flex cursor-pointer items-center gap-3 text-left select-none focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring rounded-xl"
          onClick={() => handleNavClick('studio')}
        >
          <div className="flex size-9 items-center justify-center rounded-xl bg-gradient-to-tr from-blue-600 to-cyan-500 text-white shadow-lg shadow-blue-500/20 transition-all group-hover:scale-105 group-hover:shadow-blue-500/35">
            <Scissors className="size-4 -rotate-45" />
          </div>
          <div className="flex items-center gap-2">
            <span className="font-['Outfit'] text-lg font-black tracking-tight text-foreground">
              ClipForge
            </span>
            {currentView === 'subtitles' ? (
              <Badge variant="default">Subtitle Studio</Badge>
            ) : currentView === 'viral' ? (
              <Badge variant="purple">AI Viral</Badge>
            ) : currentView === 'guide' ? (
              <Badge variant="default">Channel Guide</Badge>
            ) : (
              <Badge variant="outline" className="font-black tracking-widest">
                STUDIO
              </Badge>
            )}
          </div>
        </button>

        {/* Desktop Navigation Segmented Control */}
        <nav
          aria-label="Primary Navigation"
          className="hidden items-center gap-1 rounded-2xl border border-border bg-[#0e1017] p-1 shadow-inner md:flex"
        >
          {navItems.map((item) => {
            const Icon = item.icon;
            const isActive = activeNavId === item.id;

            return (
              <button
                key={item.id}
                type="button"
                className={cn(
                  'relative flex cursor-pointer items-center gap-2 rounded-xl px-4 py-1.5 text-xs font-bold transition-all duration-150 active:scale-[0.98]',
                  isActive
                    ? 'bg-primary text-primary-foreground shadow-md shadow-blue-500/20'
                    : 'text-muted-foreground hover:bg-white/5 hover:text-foreground'
                )}
                onClick={() => handleNavClick(item.id)}
              >
                <Icon className={cn('size-3.5', isActive ? 'text-primary-foreground' : 'text-muted-foreground')} />
                <span>{item.label}</span>
                {item.count !== null && (
                  <span
                    className={cn(
                      'rounded-full px-1.5 py-0.5 font-mono text-[10px] font-extrabold leading-none',
                      item.alert
                        ? 'animate-pulse bg-rose-500 text-white'
                        : isActive
                        ? 'bg-blue-950/70 text-blue-100'
                        : 'bg-white/10 text-slate-300'
                    )}
                  >
                    {item.count}
                  </span>
                )}
              </button>
            );
          })}
        </nav>

        {/* Right Header Controls */}
        <div className="flex items-center gap-2 sm:gap-2.5">
          {/* MongoDB Connection Status Pill */}
          <Badge
            variant={dbConnected ? 'success' : 'destructive'}
            className="hidden sm:inline-flex normal-case tracking-normal font-semibold py-1"
            title={dbConnected ? 'Connected to MongoDB' : 'MongoDB Offline'}
          >
            <span
              className={cn(
                'size-2 rounded-full',
                dbConnected ? 'bg-emerald-400 animate-pulse' : 'bg-rose-400'
              )}
            />
            <span className="hidden lg:inline">{dbConnected ? 'MongoDB Active' : 'Offline'}</span>
          </Badge>

          {/* Storage Meter Pill */}
          <Button
            variant="secondary"
            size="sm"
            onClick={() => handleNavClick('library')}
            title="Click to view Media Library and disk usage"
          >
            <HardDrive data-icon="inline-start" className="text-blue-400" />
            <span className="font-mono text-[11px]">{storageMb}</span>
          </Button>

          {/* Network & Server Speed Test Pill */}
          <Button
            variant={currentView === 'speedtest' ? 'success' : 'secondary'}
            size="sm"
            onClick={() => handleNavClick('speedtest')}
            title="Network and server speed test"
          >
            <Gauge data-icon="inline-start" className="text-emerald-400" />
            <span className="hidden text-[11px] sm:inline">Speed Test</span>
          </Button>

          {/* User Auth Section */}
          {user ? (
            <div className="relative">
              <button
                type="button"
                className="flex cursor-pointer items-center gap-2 rounded-full border border-border bg-[#11131a] p-1 pl-2.5 transition-all hover:border-white/20"
                onClick={() => setDropdownOpen(!dropdownOpen)}
              >
                <span className="hidden max-w-[90px] truncate text-xs font-bold text-foreground sm:inline">
                  {user.username}
                </span>
                <div className="flex size-7 items-center justify-center rounded-full bg-gradient-to-tr from-blue-600 to-cyan-500 text-[11px] font-bold text-white shadow-md">
                  {user.username.slice(0, 2).toUpperCase()}
                </div>
                <ChevronDown className="mr-1 size-3 text-muted-foreground" />
              </button>

              {dropdownOpen && (
                <div className="absolute right-0 top-12 z-50 w-52 rounded-2xl border border-border bg-popover/95 p-2 shadow-2xl backdrop-blur-xl animate-in fade-in slide-in-from-top-2">
                  <div className="px-3 py-2">
                    <div className="truncate text-xs font-bold text-foreground">
                      {user.full_name || user.username}
                    </div>
                    <div className="truncate text-[10px] text-muted-foreground">{user.email}</div>
                  </div>
                  <Separator className="my-1" />
                  <Button
                    variant="ghost"
                    size="sm"
                    className="w-full justify-start text-rose-400 hover:bg-rose-500/10 hover:text-rose-300"
                    onClick={() => {
                      setDropdownOpen(false);
                      logout();
                    }}
                  >
                    <LogOut data-icon="inline-start" />
                    Log Out
                  </Button>
                </div>
              )}
            </div>
          ) : (
            <div className="flex items-center gap-1.5">
              <Button variant="ghost" size="sm" onClick={() => openAuthModal('login')}>
                Log In
              </Button>
              <Button size="sm" onClick={() => openAuthModal('signup')}>
                Sign Up
              </Button>
            </div>
          )}

          {/* Mobile Menu Hamburger */}
          <Button
            variant="secondary"
            size="icon"
            className="md:hidden"
            onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
            aria-label="Toggle navigation menu"
          >
            {mobileMenuOpen ? <X /> : <Menu />}
          </Button>
        </div>
      </div>

      {/* Mobile Dropdown Navigation */}
      {mobileMenuOpen && (
        <div className="flex flex-col gap-1.5 border-b border-border bg-[#090a0f]/95 px-4 py-3 md:hidden animate-in slide-in-from-top-2">
          {navItems.map((item) => {
            const Icon = item.icon;
            const isActive = activeNavId === item.id;

            return (
              <Button
                key={item.id}
                variant={isActive ? 'default' : 'ghost'}
                className="w-full justify-between"
                onClick={() => handleNavClick(item.id)}
              >
                <span className="flex items-center gap-2">
                  <Icon className="size-4" />
                  <span>{item.label}</span>
                </span>
                {item.count !== null && (
                  <Badge variant={isActive ? 'secondary' : 'outline'} className="font-mono">
                    {item.count}
                  </Badge>
                )}
              </Button>
            );
          })}
        </div>
      )}
    </header>
  );
};
