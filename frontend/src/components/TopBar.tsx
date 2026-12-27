"use client";

import React, { useState, useEffect } from "react";
import { UserProfile } from "../types/twiggy";
import { evalToken, login, signup, getProfile, getStoredProfile } from "../lib/api";

interface TopBarProps {
  profile: UserProfile | null;
  onProfileChange: (newProfile: UserProfile) => void;
  onNewChat: () => void;
  onSignOut: () => void;
}

export default function TopBar({ profile, onProfileChange, onNewChat, onSignOut }: TopBarProps) {
  const [isAuthModalOpen, setIsAuthModalOpen] = useState(false);
  const [authMode, setAuthMode] = useState<"login" | "signup">("login");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [email, setEmail] = useState("");
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");

  useEffect(() => {
    if (!profile) {
      const stored = getStoredProfile();
      if (stored) {
        onProfileChange(stored);
      } else {
        handleSelectPreset("bengaluru_veg");
      }
    }
  }, []);

  const handleSelectPreset = async (presetKey: string) => {
    setLoading(true);
    setErrorMsg("");
    try {
      let payload = { city: "Bengaluru", diet: "veg", allergens: [] as string[], budget: 500 };
      if (presetKey === "bengaluru_veg") {
        payload = { city: "Bengaluru", diet: "veg", allergens: ["peanuts"], budget: 500 };
      } else if (presetKey === "mumbai_nonveg") {
        payload = { city: "Mumbai", diet: "nonveg", allergens: [], budget: 1200 };
      } else if (presetKey === "delhi_party") {
        payload = { city: "Delhi", diet: "nonveg", allergens: [], budget: 3000 };
      }

      await evalToken(payload);
      const updatedProfile: UserProfile = {
        city: payload.city,
        diet: payload.diet,
        allergens: payload.allergens,
        budget: payload.budget,
      };
      onProfileChange(updatedProfile);
    } catch (err: any) {
      setErrorMsg(err.message || "Failed to switch persona");
    } finally {
      setLoading(false);
    }
  };

  const handleAuthSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setErrorMsg("");
    try {
      if (authMode === "login") {
        await login({ username, password });
      } else {
        await signup({
          username,
          email,
          password,
          city: profile?.city || "Bengaluru",
          diet: profile?.diet || "veg",
          allergens: profile?.allergens || [],
        });
      }
      const fetchedProfile = await getProfile();
      onProfileChange(fetchedProfile);
      setIsAuthModalOpen(false);
    } catch (err: any) {
      setErrorMsg(err.message || "Authentication failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <header className="bg-white border-b border-gray-200 sticky top-0 z-50 shadow-sm">
      <div className="max-w-7xl mx-auto px-4 py-3 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center space-x-3">
          <div className="bg-[#FC8019] text-white font-black text-xl px-3 py-1.5 rounded-xl shadow-md tracking-wider">
            T
          </div>
          <div>
            <h1 className="text-lg font-bold text-gray-900 tracking-tight flex items-center gap-1.5">
              Twiggy Genie <span className="text-xs bg-orange-100 text-[#FC8019] px-2 py-0.5 rounded-full font-semibold">AI Assistant</span>
            </h1>
            <p className="text-xs text-gray-500">Autonomous Food Commerce Agent</p>
          </div>
        </div>

        <div className="flex items-center flex-wrap gap-2 text-xs">
          {profile && (
            <div className="hidden sm:flex items-center gap-1.5 bg-gray-50 border border-gray-200 px-3 py-1.5 rounded-lg text-gray-700">
              <span className="font-semibold text-gray-900">📍 {profile.city}</span>
              <span className="text-gray-300">|</span>
              <span className="uppercase bg-orange-50 text-[#FC8019] font-bold px-1.5 py-0.5 rounded">
                {profile.diet}
              </span>
              {profile.allergens && profile.allergens.length > 0 && (
                <>
                  <span className="text-gray-300">|</span>
                  <span className="text-red-600 font-medium">No {profile.allergens.join(", ")}</span>
                </>
              )}
              {profile.budget && (
                <>
                  <span className="text-gray-300">|</span>
                  <span className="text-green-700 font-semibold">₹{profile.budget}</span>
                </>
              )}
            </div>
          )}

          <select
            aria-label="Switch Persona Preset"
            className="bg-white border border-gray-300 hover:border-[#FC8019] text-gray-700 font-medium py-1.5 px-3 rounded-lg shadow-sm focus:outline-none focus:ring-2 focus:ring-[#FC8019] cursor-pointer transition text-xs"
            onChange={(e) => {
              if (e.target.value) handleSelectPreset(e.target.value);
            }}
            defaultValue="bengaluru_veg"
            disabled={loading}
          >
            <option value="" disabled>⚡ Switch Persona Preset...</option>
            <option value="bengaluru_veg">Bengaluru Veg / No Peanuts / ₹500</option>
            <option value="mumbai_nonveg">Mumbai Non-Veg / ₹1200</option>
            <option value="delhi_party">Delhi High-Budget Party / ₹3000</option>
          </select>

          <button
            onClick={onSignOut}
            className="bg-red-50 hover:bg-red-100 text-red-600 font-semibold px-3 py-1.5 rounded-lg transition"
          >
            Sign Out
          </button>

          <button
            onClick={onNewChat}
            className="bg-[#FC8019] hover:bg-[#e07015] text-white font-bold px-3 py-1.5 rounded-lg shadow transition flex items-center gap-1"
          >
            <span>✨</span> New Chat
          </button>
        </div>
      {isAuthModalOpen && (
        <div className="fixed inset-0 bg-black/50 backdrop-blur-sm flex items-center justify-center z-50 p-4">
          <div className="bg-white rounded-2xl shadow-2xl max-w-md w-full p-6 relative border border-gray-100">
            <button
              onClick={() => setIsAuthModalOpen(false)}
              className="absolute top-4 right-4 text-gray-400 hover:text-gray-600 font-bold text-lg"
            >
              ✕
            </button>

            <h2 className="text-xl font-bold text-gray-900 mb-1">
              {authMode === "login" ? "Sign in to Twiggy Genie" : "Create Twiggy Account"}
            </h2>
            <p className="text-xs text-gray-500 mb-4">
              {authMode === "login" ? "Enter your credentials to access your orders & cart." : "Register with your custom diet & city preferences."}
            </p>

            {errorMsg && (
              <div className="bg-red-50 border border-red-200 text-red-700 text-xs p-3 rounded-lg mb-4">
                {errorMsg}
              </div>
            )}

            <form onSubmit={handleAuthSubmit} className="space-y-4 text-xs">
              <div>
                <label className="block font-medium text-gray-700 mb-1">Username</label>
                <input
                  type="text"
                  required
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  className="w-full border border-gray-300 rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-[#FC8019]"
                  placeholder="e.g. foodie_alex"
                />
              </div>

              {authMode === "signup" && (
                <div>
                  <label className="block font-medium text-gray-700 mb-1">Email</label>
                  <input
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    className="w-full border border-gray-300 rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-[#FC8019]"
                    placeholder="alex@example.com"
                  />
                </div>
              )}

              <div>
                <label className="block font-medium text-gray-700 mb-1">Password</label>
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full border border-gray-300 rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-[#FC8019]"
                  placeholder="••••••••"
                />
              </div>

              <button
                type="submit"
                disabled={loading}
                className="w-full bg-[#FC8019] hover:bg-[#e07015] text-white font-bold py-2.5 rounded-lg shadow transition text-sm disabled:opacity-50"
              >
                {loading ? "Please wait..." : authMode === "login" ? "Sign In" : "Register Account"}
              </button>
            </form>

            <div className="mt-4 text-center text-xs text-gray-600">
              {authMode === "login" ? (
                <p>
                  Don't have an account?{" "}
                  <button onClick={() => setAuthMode("signup")} className="text-[#FC8019] font-bold hover:underline">
                    Sign Up
                  </button>
                </p>
              ) : (
                <p>
                  Already have an account?{" "}
                  <button onClick={() => setAuthMode("login")} className="text-[#FC8019] font-bold hover:underline">
                    Sign In
                  </button>
                </p>
              )}
            </div>
          </div>
        </div>
      )}

      </div>
    </header>
  );
}

