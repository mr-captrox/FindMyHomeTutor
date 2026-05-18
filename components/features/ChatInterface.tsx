'use client';

import React, { useState, useEffect, useRef } from 'react';
import { Send, Clock } from 'lucide-react';
import { getBrowserSupabase } from '@/lib/supabase';
import { sendMessage } from '@/app/actions/sendMessage';
import type { Message } from '@/types';

interface ChatInterfaceProps {
  applicationId: string;
  currentUserId: string;
  chatPartnerName: string;
  initialMessages: Message[];
}

export default function ChatInterface({
  applicationId,
  currentUserId,
  chatPartnerName,
  initialMessages,
}: ChatInterfaceProps) {
  const [messages, setMessages] = useState<Message[]>(initialMessages);
  const [inputText, setInputText] = useState('');
  const [isSending, setIsSending] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const supabase = getBrowserSupabase();

  // 1. WebSocket / Real-time Message Subscription ────────────────────────────
  useEffect(() => {
    // Scroll to bottom immediately on initial load
    scrollToBottom('auto');

    // Subscribe to messages insert for this application
    console.log('[ChatInterface] Connecting to Realtime WebSocket channel for application:', applicationId);
    
    const channel = supabase
      .channel(`chat_messages:${applicationId}`)
      .on(
        'postgres_changes',
        {
          event: 'INSERT',
          schema: 'public',
          table: 'messages',
          filter: `application_id=eq.${applicationId}`,
        },
        (payload: any) => {
          console.log('[ChatInterface] Realtime message insert received:', payload);
          const newMessage = payload.new as Message;
          // Append new message if not already present
          setMessages((prev) => {
            if (prev.some((msg) => msg.id === newMessage.id)) return prev;
            return [...prev, newMessage];
          });
        }
      )
      .subscribe((status: string) => {
        console.log('[ChatInterface] WebSocket connection status:', status);
      });

    return () => {
      console.log('[ChatInterface] Unsubscribing from channel:', channel.topic);
      supabase.removeChannel(channel);
    };
  }, [applicationId, supabase]);

  // 2. Scroll to Bottom Helper ────────────────────────────────────────────────
  const scrollToBottom = (behavior: ScrollBehavior = 'smooth') => {
    messagesEndRef.current?.scrollIntoView({ behavior });
  };

  // Scroll to bottom whenever messages list updates
  useEffect(() => {
    scrollToBottom('smooth');
  }, [messages]);

  // 3. Send Message Action Handler ───────────────────────────────────────────
  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = inputText.trim();
    if (!trimmed || isSending) return;

    setIsSending(true);
    setInputText('');

    // Call Next.js Server Action
    const result = await sendMessage(applicationId, trimmed);

    if (result.error) {
      console.error('Failed to send message:', result.error);
      // Restore input text on error
      setInputText(trimmed);
    } else {
      // Message successfully sent. WebSockets will handle appending the message in real-time,
      // but we scroll to bottom to guarantee immediate user feedback.
      scrollToBottom('smooth');
    }
    setIsSending(false);
  };

  // 4. Format Timestamps Beautifully ──────────────────────────────────────────
  const formatTime = (isoString: string) => {
    try {
      const date = new Date(isoString);
      return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    } catch {
      return '';
    }
  };

  return (
    <div className="flex flex-1 flex-col overflow-hidden bg-slate-50">
      {/* ── Messages List ── */}
      <div className="flex-1 overflow-y-auto px-6 py-8 space-y-6">
        {messages.length === 0 ? (
          <div className="flex h-full flex-col items-center justify-center rounded-2xl border border-dashed border-slate-200 bg-white/40 p-8 text-center animate-fadeIn">
            <div className="mb-4 flex h-16 w-16 items-center justify-center rounded-full bg-indigo-50 shadow-inner">
              <Send className="h-7 w-7 text-indigo-500 animate-pulse" />
            </div>
            <h2 className="text-lg font-black text-slate-800">Start the conversation</h2>
            <p className="mt-1.5 max-w-sm text-sm text-slate-500 font-medium">
              Say hi to {chatPartnerName}! Discuss schedules, requirements, and align on an interview time.
            </p>
          </div>
        ) : (
          <div className="space-y-4">
            {messages.map((message) => {
              const isMe = message.sender_id === currentUserId;
              return (
                <div
                  key={message.id}
                  className={`flex ${isMe ? 'justify-end' : 'justify-start'} animate-fadeIn duration-200`}
                >
                  <div
                    className={`max-w-[75%] rounded-2xl px-4 py-3 shadow-sm flex flex-col gap-1.5 transition-all
                      ${isMe
                        ? 'bg-indigo-600 text-white rounded-tr-none'
                        : 'bg-white text-slate-800 border border-slate-100 rounded-tl-none'
                      }
                    `}
                  >
                    <p className="text-sm font-medium leading-relaxed break-words whitespace-pre-wrap">
                      {message.content}
                    </p>
                    <span
                      className={`text-[10px] self-end font-semibold flex items-center gap-1 opacity-70
                        ${isMe ? 'text-indigo-200' : 'text-slate-400'}
                      `}
                    >
                      <Clock className="h-3 w-3" />
                      {formatTime(message.created_at)}
                    </span>
                  </div>
                </div>
              );
            })}
            <div ref={messagesEndRef} />
          </div>
        )}
      </div>

      {/* ── Message Input Bar ── */}
      <div className="border-t border-slate-200/60 bg-white px-6 py-4 shadow-[0_-4px_24px_rgba(0,0,0,0.02)]">
        <form onSubmit={handleSend} className="flex items-center gap-3">
          <input
            type="text"
            value={inputText}
            onChange={(e) => setInputText(e.target.value)}
            disabled={isSending}
            placeholder={`Message ${chatPartnerName}...`}
            className="w-full rounded-2xl border border-slate-200 bg-slate-50/60 px-5 py-3.5 text-sm font-medium text-slate-700 placeholder-slate-400 outline-none transition-all focus:border-indigo-500 focus:bg-white focus:ring-1 focus:ring-indigo-500 disabled:opacity-50"
          />
          <button
            type="submit"
            disabled={!inputText.trim() || isSending}
            className={`flex shrink-0 items-center justify-center rounded-2xl p-3.5 text-white shadow-md shadow-indigo-100 transition-all active:scale-95 disabled:scale-100 disabled:pointer-events-none disabled:opacity-30
              ${inputText.trim() 
                ? 'bg-indigo-600 hover:bg-indigo-700 hover:shadow-indigo-200' 
                : 'bg-indigo-400'
              }
            `}
          >
            {isSending ? (
              <svg className="animate-spin h-5 w-5 text-white" fill="none" viewBox="0 0 24 24">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z" />
              </svg>
            ) : (
              <Send className="h-5 w-5" />
            )}
          </button>
        </form>
      </div>
    </div>
  );
}
