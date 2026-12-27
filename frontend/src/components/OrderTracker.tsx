"use client";

import React, { useState } from "react";
import { Order } from "../types/twiggy";
import { Clock, RefreshCw, XCircle } from "lucide-react";
import { cancelOrder, trackOrder } from "../lib/api";

interface OrderTrackerProps {
  orders: Order[];
  onOrdersRefresh: () => void;
  onTrackOrderQuery: (orderId: string) => void;
  isStreaming?: boolean;
}

export default function OrderTracker({ orders, onOrdersRefresh, onTrackOrderQuery, isStreaming = false }: OrderTrackerProps) {
  const [loadingId, setLoadingId] = useState<string | null>(null);

  const handleCancel = async (id: string) => {
    try { setLoadingId(id); await cancelOrder(id); onOrdersRefresh(); } catch (e) { console.error(e); } finally { setLoadingId(null); }
  };

  const handleRefresh = async (id: string) => {
    try { setLoadingId(id); await trackOrder(id); onOrdersRefresh(); } catch (e) { console.error(e); } finally { setLoadingId(null); }
  };

  return (
    <div className="bg-white dark:bg-zinc-900 rounded-2xl shadow-xl border border-gray-100 flex flex-col h-full overflow-hidden">
      <div className="p-4 border-b border-gray-100 flex items-center justify-between bg-gray-50/50">
        <div className="flex items-center space-x-2">
          <div className="w-8 h-8 rounded-lg bg-orange-100 text-orange-600 flex items-center justify-center font-bold">
            <Clock className="w-4 h-4" />
          </div>
          <div>
            <h3 className="text-sm font-bold text-gray-900">Order Tracker</h3>
            <p className="text-[11px] text-gray-500">Live order status</p>
          </div>
        </div>
        <button onClick={onOrdersRefresh} disabled={isStreaming} className="p-1.5 rounded-lg bg-gray-100 hover:text-orange-600 transition">
          <RefreshCw className={`w-4 h-4 ${isStreaming ? "animate-spin" : ""}`} />
        </button>
      </div>

      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {!orders || orders.length === 0 ? (
          <div className="h-full flex flex-col items-center justify-center text-center py-8">
            <div className="w-12 h-12 bg-gray-100 rounded-full flex items-center justify-center text-gray-400 mb-3">
              <Clock className="w-6 h-6" />
            </div>
            <p className="text-sm font-semibold text-gray-700">No active orders</p>
            <p className="text-xs text-gray-400 mt-1">Place an order to track it here!</p>
          </div>
        ) : (
          orders.map((o) => {
            const isCancelled = o.status.toLowerCase() === "cancelled";
            const stepIdx = ["placed", "preparing", "out_for_delivery", "delivered"].indexOf(o.status.toLowerCase());

            return (
              <div key={o.id} className="p-4 rounded-xl border border-gray-100 bg-gray-50/40 space-y-3">
                <div className="flex items-center justify-between">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-bold text-gray-900">{o.restaurant_name || "Order"}</span>
                      {isCancelled ? (
                        <span className="text-[10px] bg-red-100 text-red-700 px-2 py-0.5 rounded-full font-bold">Cancelled</span>
                      ) : (
                        <span className="text-[10px] bg-emerald-100 text-emerald-700 px-2 py-0.5 rounded-full font-bold uppercase">{o.status.replace("_", " ")}</span>
                      )}
                    </div>
                    <p className="text-[11px] text-gray-400 font-mono mt-0.5">ID: {o.id.substring(0, 8)}... {o.delivery_eta_mins ? `• ETA: ${o.delivery_eta_mins}m` : ""}</p>
                  </div>
                  <span className="text-xs font-bold text-gray-900">₹{o.total}</span>
                </div>

                {o.items && o.items.length > 0 && (
                  <div className="bg-white rounded-lg p-2.5 border border-gray-100 space-y-1">
                    <p className="text-[10px] font-bold text-gray-400 uppercase tracking-wider">Ordered Items</p>
                    {o.items.map((item, idx) => (
                      <div key={idx} className="flex justify-between items-center text-xs">
                        <span className="text-gray-700 font-medium">
                          <span className="font-bold text-[#FC8019] mr-1.5">{item.quantity}x</span>
                          {item.name}
                        </span>
                        <span className="text-gray-900 font-semibold">₹{item.item_total || (item.price * item.quantity)}</span>
                      </div>
                    ))}
                  </div>
                )}

                {!isCancelled && (
                  <div className="py-2">
                    <div className="grid grid-cols-4 gap-1 text-center">
                      {["Confirmed", "Preparing", "Out", "Delivered"].map((lbl, idx) => {
                        const active = stepIdx >= idx;
                        return (
                          <div key={idx} className="flex flex-col items-center">
                            <div className={`w-6 h-6 rounded-full flex items-center justify-center text-[10px] font-bold ${active ? "bg-[#FC8019] text-white" : "bg-gray-200 text-gray-400"}`}>{idx + 1}</div>
                            <span className="text-[9px] text-gray-500 mt-1">{lbl}</span>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                )}

                <div className="flex items-center justify-between pt-2 border-t border-gray-200/50 text-xs">
                  <div className="flex gap-2">
                    <button onClick={() => handleRefresh(o.id)} disabled={loadingId === o.id || isStreaming} className="text-gray-600 hover:text-[#FC8019] font-medium flex items-center gap-1">
                      <RefreshCw className={`w-3 h-3 ${loadingId === o.id ? "animate-spin" : ""}`} />
                      <span>Refresh</span>
                    </button>
                    <button onClick={() => onTrackOrderQuery(`Track order ${o.id}`)} disabled={isStreaming} className="text-[#FC8019] font-semibold hover:underline">Ask Genie</button>
                  </div>

                  {!isCancelled && stepIdx < 2 && (
                    <button onClick={() => handleCancel(o.id)} disabled={loadingId === o.id || isStreaming} className="text-red-600 hover:text-red-700 font-semibold flex items-center gap-1 bg-red-50 px-2 py-1 rounded-lg transition">
                      <XCircle className="w-3.5 h-3.5" />
                      <span>Cancel</span>
                    </button>
                  )}
                </div>
              </div>
            );
          })
        )}
      </div>
    </div>
  );
}
