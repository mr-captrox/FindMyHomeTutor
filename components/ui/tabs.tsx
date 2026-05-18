'use client';

import React, { createContext, useContext, useState } from 'react';

// Create a Context for the Tabs state
interface TabsContextType {
  activeTab: string;
  setActiveTab: (value: string) => void;
}

const TabsContext = createContext<TabsContextType | undefined>(undefined);

// ─────────────────────────────────────────────────────────────────────────────
// 1. Tabs (Root Component)
// ─────────────────────────────────────────────────────────────────────────────
export interface TabsProps {
  defaultValue: string;
  className?: string;
  children: React.ReactNode;
}

export function Tabs({ defaultValue, className = '', children }: TabsProps) {
  const [activeTab, setActiveTab] = useState(defaultValue);

  return (
    <TabsContext.Provider value={{ activeTab, setActiveTab }}>
      <div className={`w-full ${className}`}>
        {children}
      </div>
    </TabsContext.Provider>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// 2. TabsList (Tabs Header/Container Component)
// ─────────────────────────────────────────────────────────────────────────────
export interface TabsListProps {
  className?: string;
  children: React.ReactNode;
}

export function TabsList({ className = '', children }: TabsListProps) {
  return (
    <div
      className={`inline-flex h-12 items-center justify-center rounded-2xl bg-slate-100 p-1 text-slate-500 shadow-sm border border-slate-200/50 ${className}`}
    >
      {children}
    </div>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// 3. TabsTrigger (Individual Tab Button)
// ─────────────────────────────────────────────────────────────────────────────
export interface TabsTriggerProps {
  value: string;
  className?: string;
  children: React.ReactNode;
}

export function TabsTrigger({ value, className = '', children }: TabsTriggerProps) {
  const context = useContext(TabsContext);
  if (!context) {
    throw new Error('TabsTrigger must be used within a Tabs component');
  }

  const { activeTab, setActiveTab } = context;
  const isActive = activeTab === value;

  return (
    <button
      type="button"
      role="tab"
      aria-selected={isActive}
      onClick={() => setActiveTab(value)}
      className={`
        inline-flex items-center justify-center whitespace-nowrap rounded-xl px-4 py-2.5 text-sm font-semibold 
        transition-all duration-300 ease-out select-none active:scale-[0.97] disabled:pointer-events-none disabled:opacity-50
        ${isActive 
          ? 'bg-white text-indigo-600 shadow-md shadow-indigo-100/40 ring-1 ring-black/5 font-extrabold' 
          : 'text-slate-500 hover:bg-slate-50 hover:text-slate-800'
        }
        ${className}
      `}
    >
      {children}
    </button>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// 4. TabsContent (Tab Panel Component)
// ─────────────────────────────────────────────────────────────────────────────
export interface TabsContentProps {
  value: string;
  className?: string;
  children: React.ReactNode;
}

export function TabsContent({ value, className = '', children }: TabsContentProps) {
  const context = useContext(TabsContext);
  if (!context) {
    throw new Error('TabsContent must be used within a Tabs component');
  }

  const { activeTab } = context;

  if (activeTab !== value) return null;

  return (
    <div
      role="tabpanel"
      className={`mt-4 ring-offset-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-slate-950 focus-visible:ring-offset-2 animate-fadeIn duration-300 ${className}`}
    >
      {children}
    </div>
  );
}
