"use client";

import React, { useState, useRef, useEffect } from "react";
import { Send, Loader2, Bot, User } from "lucide-react";
import VoiceButton from "./VoiceButton";
import { ChatMessage } from "../types/twiggy";

interface ChatPanelProps {
  messages: ChatMessage[];
  isStreaming: boolean;
  onSendMessage: (text: string) => void;
  onQuickReply: (text: string) => void;
}

const STARTER_CHIPS = [
  "Veg South Indian under ₹400, no peanuts",
  "Bhai spicy paneer aur cold drink suggest karo",
  "Show me top rated open restaurants nearby",
  "Track my last order",
];

export default function ChatPanel({
  messages,
  isStreaming,
  onSendMessage,
  onQuickReply,
}: ChatPanelProps) {
  const [input, setInput] = useState("");
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isStreaming]);

  const handleSend = (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || isStreaming) return;
    onSendMessage(input.trim());
    setInput("");
  };

  return (
    <div className="flex flex-col h-full bg-white dark:bg-zinc-900 rounded-2xl shadow-xl border border-gray-100 dark:border-zinc-800 overflow-hidden">
      <div className="flex-1 overflow-y-auto p-4 sm:p-6 space-y-6">
        {messages.length === 0 ? (
          <div className="h-full flex flex-col items-center justify-center text-center px-4 py-12">
            <div className="w-16 h-16 bg-orange-100 dark:bg-orange-950/50 rounded-2xl flex items-center justify-center text-orange-600 mb-4 shadow-inner">
              <Bot className="w-8 h-8" />
            </div>
            <h3 className="text-xl font-bold text-gray-800 dark:text-zinc-100 mb-2">
              Namaste! I&apos;m Genie 🧞‍♂️
            </h3>
            <p className="text-gray-500 dark:text-zinc-400 max-w-md mb-8 text-sm">
              Your AI food concierge. Craving something delicious? Ask in English or Hinglish!
            </p>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 w-full max-w-xl">
              {STARTER_CHIPS.map((chip, idx) => (
                <button
                  key={idx}
                  onClick={() => onQuickReply(chip)}
                  disabled={isStreaming}
                  className="text-left p-3.5 rounded-xl border border-gray-200 dark:border-zinc-800 bg-gray-50/50 dark:bg-zinc-800/50 hover:bg-orange-50 text-gray-700 dark:text-zinc-300 text-sm font-medium transition-all"
                >
                  ✨ {chip}
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map((msg) => {
            const isUser = msg.role === "user";
            const showOrderActions = !isUser && (msg.content.toLowerCase().includes("order preview") || msg.content.toLowerCase().includes("confirmation"));
            return (
              <div key={msg.id} className={`flex items-start space-x-3 ${isUser ? "flex-row-reverse space-x-reverse" : ""}`}>
                <div className={`w-9 h-9 rounded-xl flex items-center justify-center flex-shrink-0 ${isUser ? "bg-orange-600 text-white" : "bg-gradient-to-br from-orange-500 to-amber-500 text-white"}`}>
                  {isUser ? <User className="w-5 h-5" /> : <Bot className="w-5 h-5" />}
                </div>
                <div className={`max-w-[80%] sm:max-w-[70%] space-y-2 ${isUser ? "items-end" : "items-start"}`}>
                  <div className={`p-4 rounded-2xl text-sm leading-relaxed shadow-sm ${isUser ? "bg-orange-600 text-white rounded-tr-none" : "bg-gray-100 dark:bg-zinc-800 text-gray-800 dark:text-zinc-100 rounded-tl-none border border-gray-200/50 dark:border-zinc-700/50"}`}>
                    {msg.content}
                  </div>
                  {showOrderActions && (
                    <div className="flex gap-2 pt-1">
                      <button onClick={() => onQuickReply("Yes, confirm and place the order")} disabled={isStreaming} className="px-3 py-1.5 bg-emerald-600 text-white text-xs rounded-xl font-medium">
                        Confirm & Place Order
                      </button>
                      <button onClick={() => onQuickReply("Let me edit my cart first")} disabled={isStreaming} className="px-3 py-1.5 bg-gray-200 dark:bg-zinc-700 text-gray-800 dark:text-zinc-200 text-xs rounded-xl font-medium">
                        Edit Cart
                      </button>
                    </div>
                  )}
                </div>
              </div>
            );
          })
        )}
        <div ref={messagesEndRef} />
      </div>
      <div className="p-4 bg-white dark:bg-zinc-900 border-t border-gray-100 dark:border-zinc-800">
        <form onSubmit={handleSend} className="flex items-center space-x-2">
          <VoiceButton onTranscript={(txt, isFinal) => { setInput(txt); if (isFinal && txt.trim()) { onSendMessage(txt.trim()); setInput(""); } }} disabled={isStreaming} />
          <input type="text" value={input} onChange={(e) => setInput(e.target.value)} placeholder="Ask Genie for food, restaurants, or order tracking..." disabled={isStreaming} className="flex-1 px-4 py-3 bg-gray-50 dark:bg-zinc-800 border border-gray-200 dark:border-zinc-700 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-orange-500" />
          <button type="submit" disabled={!input.trim() || isStreaming} className="p-3 bg-orange-600 text-white rounded-xl disabled:opacity-50 flex items-center justify-center">
            {isStreaming ? <Loader2 className="w-5 h-5 animate-spin" /> : <Send className="w-5 h-5" />}
          </button>
        </form>
      </div>
    </div>
  );
}
