"use client";

import React, { useState, useEffect } from "react";
import TopBar from "../components/TopBar";
import ChatPanel from "../components/ChatPanel";
import CartPanel from "../components/CartPanel";
import OrderTracker from "../components/OrderTracker";
import { UserProfile, CartState, Order, ChatMessage } from "../types/twiggy";
import { getToken, clearToken, evalToken, getCart, getOrders, trackOrder, streamChat } from "../lib/api";
import { ShoppingBag, MessageSquare, Clock } from "lucide-react";

export default function Home() {
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [cart, setCart] = useState<CartState | null>(null);
  const [orders, setOrders] = useState<Order[]>([]);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [mobileTab, setMobileTab] = useState<"chat" | "cart" | "orders">("chat");

  const refreshCartAndOrders = async () => {
    try {
      const [c, o] = await Promise.all([getCart(), getOrders()]);
      if (c) setCart(c);
      if (o) setOrders(o);
    } catch (e) { console.error(e); }
  };

  const handleSignOut = () => {
    clearToken();
    setProfile(null);
    setCart(null);
    setOrders([]);
    setMessages([]);
    setSessionId(null);
    window.location.reload();
  };

  useEffect(() => {
    const initApp = async () => {
      let token = getToken();
      if (!token) {
        try {
          token = await evalToken({ city: "Bengaluru", diet: "veg", allergens: ["peanuts"], budget: 500 });
          setProfile({ city: "Bengaluru", diet: "veg", allergens: ["peanuts"], budget: 500 });
        } catch (e) { console.error(e); }
      }
      refreshCartAndOrders();
    };
    initApp();
  }, []);

  const handleSendMessage = async (text: string) => {
    const token = getToken();
    if (!token || isStreaming) return;

    const userMsg: ChatMessage = { id: Date.now().toString(), role: "user", content: text, timestamp: new Date().toLocaleTimeString() };
    setMessages((prev) => [...prev, userMsg]);
    setIsStreaming(true);

    const assistantMsgId = (Date.now() + 1).toString();
    const assistantMsg: ChatMessage = { id: assistantMsgId, role: "assistant", content: "", timestamp: new Date().toLocaleTimeString() };
    setMessages((prev) => [...prev, assistantMsg]);

    let fullReply = "";
    let triggered = false;

    await streamChat({
      token, message: text, sessionId,
      onToken: (t) => {
        fullReply += t;
        setMessages((prev) => prev.map((m) => m.id === assistantMsgId ? { ...m, content: fullReply } : m));
      },
      onToolStart: (name) => { if (["place_order", "track_order", "cancel_order"].includes(name)) triggered = true; },
      onToolEnd: (name) => { if (["place_order", "track_order", "cancel_order"].includes(name)) triggered = true; },
      onDone: (data) => {
        if (data.cart) setCart(data.cart);
        if (data.session_id) setSessionId(data.session_id);
        if (data.reply && !fullReply) {
          fullReply = data.reply;
          setMessages((prev) => prev.map((m) => m.id === assistantMsgId ? { ...m, content: fullReply } : m));
        }
        setIsStreaming(false);
        refreshCartAndOrders();
      },
      onError: (err) => {
        fullReply += `\n[Error: ${err}]`;
        setMessages((prev) => prev.map((m) => m.id === assistantMsgId ? { ...m, content: fullReply } : m));
        setIsStreaming(false);
      },
    });

    if (triggered || text.toLowerCase().includes("order")) refreshCartAndOrders();
  };

  return (
    <div className="flex flex-col flex-1 h-screen bg-gray-50 dark:bg-zinc-950 overflow-hidden">
      <TopBar
        profile={profile}
        onProfileChange={(p) => { setProfile(p); refreshCartAndOrders(); }}
        onNewChat={() => { setMessages([]); setSessionId(null); refreshCartAndOrders(); }}
        onSignOut={handleSignOut}
      />
      <div className="md:hidden flex border-b border-gray-200 bg-white">
        <button onClick={() => setMobileTab("chat")} className={`flex-1 py-3 text-xs font-bold flex items-center justify-center gap-1.5 border-b-2 ${mobileTab === "chat" ? "border-[#FC8019] text-[#FC8019]" : "border-transparent text-gray-500"}`}><MessageSquare className="w-4 h-4" /><span>Chat</span></button>
        <button onClick={() => setMobileTab("cart")} className={`flex-1 py-3 text-xs font-bold flex items-center justify-center gap-1.5 border-b-2 ${mobileTab === "cart" ? "border-[#FC8019] text-[#FC8019]" : "border-transparent text-gray-500"}`}><ShoppingBag className="w-4 h-4" /><span>Cart ({cart?.item_count || 0})</span></button>
        <button onClick={() => setMobileTab("orders")} className={`flex-1 py-3 text-xs font-bold flex items-center justify-center gap-1.5 border-b-2 ${mobileTab === "orders" ? "border-[#FC8019] text-[#FC8019]" : "border-transparent text-gray-500"}`}><Clock className="w-4 h-4" /><span>Orders</span></button>
      </div>

      <main className="flex-1 max-w-7xl w-full mx-auto p-3 sm:p-4 grid grid-cols-1 md:grid-cols-12 gap-4 overflow-hidden">
        <div className={`md:col-span-7 h-full flex flex-col ${mobileTab !== "chat" ? "hidden md:flex" : ""}`}>
          <ChatPanel messages={messages} isStreaming={isStreaming} onSendMessage={handleSendMessage} onQuickReply={handleSendMessage} />
        </div>
        <div className={`md:col-span-5 h-full flex flex-col gap-4 overflow-hidden ${mobileTab !== "cart" && mobileTab !== "orders" ? "hidden md:flex" : ""}`}>
          <div className={`flex-1 flex flex-col ${mobileTab === "orders" ? "hidden md:flex" : ""}`}>
            <CartPanel cart={cart} onPreviewOrder={() => handleSendMessage("Preview my current cart")} onCartUpdated={(c) => setCart(c)} isStreaming={isStreaming} />
          </div>
          <div className={`flex-1 flex flex-col ${mobileTab === "cart" ? "hidden md:flex" : ""}`}>
            <OrderTracker orders={orders} onOrdersRefresh={refreshCartAndOrders} onTrackOrderQuery={handleSendMessage} isStreaming={isStreaming} />
          </div>
        </div>
      </main>
    </div>
  );
}

