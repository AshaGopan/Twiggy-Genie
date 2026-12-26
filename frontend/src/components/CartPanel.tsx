"use client";

import React, { useState } from "react";
import { CartState } from "../types/twiggy";
import { ShoppingBag, Trash2, ArrowRight } from "lucide-react";
import { removeCartItem, updateCartItem } from "../lib/api";

interface CartPanelProps {
  cart: CartState | null;
  onPreviewOrder: () => void;
  onCartUpdated: (newCart: CartState) => void;
  isStreaming?: boolean;
}

export default function CartPanel({ cart, onPreviewOrder, onCartUpdated, isStreaming = false }: CartPanelProps) {
  const [loadingItemId, setLoadingItemId] = useState<string | null>(null);

  const handleUpdateQty = async (itemId: string, newQty: number) => {
    try {
      setLoadingItemId(itemId);
      const updated = newQty <= 0 ? await removeCartItem(itemId) : await updateCartItem(itemId, newQty);
      onCartUpdated(updated);
    } catch (err) {
      console.error("Failed to update cart item", err);
    } finally {
      setLoadingItemId(null);
    }
  };

  const hasItems = cart && cart.items && cart.items.length > 0;

  return (
    <div className="bg-white dark:bg-zinc-900 rounded-2xl shadow-xl border border-gray-100 dark:border-zinc-800 flex flex-col h-full overflow-hidden">
      <div className="p-4 border-b border-gray-100 dark:border-zinc-800 flex items-center justify-between bg-gray-50/50 dark:bg-zinc-800/50">
        <div className="flex items-center space-x-2">
          <div className="w-8 h-8 rounded-lg bg-orange-100 text-orange-600 flex items-center justify-center font-bold">
            <ShoppingBag className="w-4 h-4" />
          </div>
          <div>
            <h3 className="text-sm font-bold text-gray-900 dark:text-zinc-100">Live Cart</h3>
            <p className="text-[11px] text-gray-500 dark:text-zinc-400">
              {cart?.restaurant_name ? `From ${cart.restaurant_name}` : "No restaurant"}
            </p>
          </div>
        </div>
        <span className="text-xs bg-orange-100 dark:bg-orange-950/50 text-orange-700 dark:text-orange-400 px-2.5 py-1 rounded-full font-bold">
          {cart?.item_count || 0} items
        </span>
      </div>

      <div className="flex-1 overflow-y-auto p-4 space-y-3">
        {!hasItems ? (
          <div className="h-full flex flex-col items-center justify-center text-center py-8">
            <div className="w-12 h-12 bg-gray-100 dark:bg-zinc-800 rounded-full flex items-center justify-center text-gray-400 mb-3">
              <ShoppingBag className="w-6 h-6" />
            </div>
            <p className="text-sm font-semibold text-gray-700 dark:text-zinc-300">Your cart is empty</p>
            <p className="text-xs text-gray-400 dark:text-zinc-500 max-w-[200px] mt-1">
              Ask Genie to add dishes!
            </p>
          </div>
        ) : (
            <div className="space-y-3">
              {cart.items.map((item, index) => {
                const itemId = item.id || item.cart_item_id || item.dish_id || "";
                const rowKey = itemId ? `${itemId}-${index}` : `cart-item-${index}`;
                
                return (
                  <div
                   key={rowKey}
                   className="flex items-center justify-between p-3 rounded-xl border border-gray-100 dark:border-zinc-800 bg-gray-50/30 dark:bg-zinc-800/30 gap-3"
                  >
                   <div className="flex-1 min-w-0">
                     <h4 className="text-xs font-bold text-gray-900 dark:text-zinc-100 truncate">{item.name}</h4>
                     <p className="text-[11px] text-gray-500 dark:text-zinc-400">₹{item.price} each</p>
                   </div>
                   <div className="flex items-center space-x-2">
                    <div className="flex items-center border border-gray-200 dark:border-zinc-700 rounded-lg overflow-hidden bg-white dark:bg-zinc-900">
                      <button
                        onClick={() => handleUpdateQty(itemId, item.quantity - 1)}
                        disabled={loadingItemId === itemId || isStreaming}
                        className="px-2 py-1 text-xs text-gray-600 dark:text-zinc-300"
                      >
                        -
                      </button>
                      <span className="px-2 py-1 text-xs font-bold text-gray-800 dark:text-zinc-200">{item.quantity}</span>
                      <button
                        onClick={() => handleUpdateQty(itemId, item.quantity + 1)}
                        disabled={loadingItemId === itemId || isStreaming}
                        className="px-2 py-1 text-xs text-gray-600 dark:text-zinc-300"
                      >
                        +
                      </button>
                    </div>
                    <span className="text-xs font-bold text-gray-900 dark:text-zinc-100 w-12 text-right">
                      ₹{item.price * item.quantity}
                    </span>
                    <button
                      onClick={() => handleUpdateQty(itemId, 0)}
                      disabled={loadingItemId === itemId || isStreaming}
                      className="text-gray-400 hover:text-red-500 transition p-1"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>
              );
            })}
          </div>

        )}
      </div>

      {hasItems && (
        <div className="p-4 bg-gray-50/50 dark:bg-zinc-800/50 border-t border-gray-100 dark:border-zinc-800 space-y-2">
          <div className="space-y-1 text-xs text-gray-600 dark:text-zinc-400">
            <div className="flex justify-between"><span>Subtotal</span><span className="font-semibold text-gray-900 dark:text-zinc-200">₹{cart.subtotal}</span></div>
            <div className="flex justify-between"><span>Delivery Fee</span><span className="font-semibold text-gray-900 dark:text-zinc-200">₹{cart.delivery_fee}</span></div>
            <div className="flex justify-between"><span>Taxes</span><span className="font-semibold text-gray-900 dark:text-zinc-200">₹{cart.taxes}</span></div>
            <div className="flex justify-between pt-2 border-t border-gray-200 dark:border-zinc-700 text-sm font-bold text-gray-900 dark:text-zinc-100">
              <span>Grand Total</span><span className="text-[#FC8019]">₹{cart.total}</span>
            </div>
          </div>
          <button onClick={onPreviewOrder} disabled={isStreaming} className="w-full mt-2 bg-[#FC8019] hover:bg-[#e07015] text-white font-bold py-2.5 px-4 rounded-xl shadow transition flex items-center justify-center gap-2 text-xs disabled:opacity-50">
            <span>Preview Order</span>
            <ArrowRight className="w-4 h-4" />
          </button>
        </div>
      )}
    </div>
  );
}
