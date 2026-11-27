"use client";

import React, { createContext, useContext, useState, ReactNode } from 'react';

type Mode = 'LIVE' | 'REPLAY';

interface ModeContextType {
  mode: Mode;
  setMode: (mode: Mode) => void;
  replayStormId: string | null;
  setReplayStormId: (id: string | null) => void;
  replayTime: string | null;
  setReplayTime: (time: string | null) => void;
}

const ModeContext = createContext<ModeContextType | undefined>(undefined);

export function ModeProvider({ children }: { children: ReactNode }) {
  const [mode, setMode] = useState<Mode>('LIVE');
  const [replayStormId, setReplayStormId] = useState<string | null>(null);
  const [replayTime, setReplayTime] = useState<string | null>(null);

  return (
    <ModeContext.Provider value={{
      mode, setMode,
      replayStormId, setReplayStormId,
      replayTime, setReplayTime
    }}>
      {children}
    </ModeContext.Provider>
  );
}

export function useMode() {
  const context = useContext(ModeContext);
  if (context === undefined) {
    throw new Error('useMode must be used within a ModeProvider');
  }
  return context;
}
