"use client";

import React from "react";
import { motion, MotionValue } from "framer-motion";

interface HeroSceneProps {
  skylineY: MotionValue<number>;
  viaductY: MotionValue<number>;
  metroX: MotionValue<number>;
  busX: MotionValue<number>;
  foregroundY: MotionValue<number>;
}

/**
 * Custom isometric-inspired Bengaluru multi-modal transit scene with independent
 * scroll-linked parallax layers (skyline, Metro viaduct, Suburban rail, BMTC feeders).
 */
export function HeroIsometricBengaluruScene({
  skylineY,
  viaductY,
  metroX,
  busX,
  foregroundY,
}: HeroSceneProps) {
  return (
    <div className="relative w-full max-w-6xl mx-auto h-[320px] sm:h-[380px] md:h-[430px] overflow-hidden rounded-3xl border border-slate-200/80 bg-gradient-to-b from-white via-[#F1F5FB] to-[#E5ECF7] shadow-sm">
      {/* Soft atmospheric skyline layer (slowest parallax) */}
      <motion.svg
        style={{ y: skylineY }}
        viewBox="0 0 1200 440"
        className="absolute inset-0 w-full h-full pointer-events-none"
        preserveAspectRatio="xMidYMax slice"
      >
        {/* Distant Bengaluru skyline blocks */}
        <g fill="#D7E2F2" opacity="0.85">
          <rect x="60" y="95" width="70" height="190" rx="6" />
          <rect x="145" y="130" width="55" height="155" rx="6" />
          <rect x="220" y="75" width="85" height="210" rx="6" />
          {/* Vidhana Soudha inspired central dome */}
          <rect x="470" y="135" width="220" height="145" rx="6" fill="#CEDBEF" />
          <path d="M535 135 C535 90, 625 90, 625 135 Z" fill="#C4D3EB" />
          <rect x="576" y="74" width="8" height="24" rx="3" fill="#B5C7E4" />
          <rect x="820" y="105" width="76" height="180" rx="6" />
          <rect x="915" y="65" width="95" height="220" rx="6" />
          <rect x="1030" y="120" width="78" height="165" rx="6" />
        </g>
        {/* Subtle floating clouds */}
        <g fill="#FFFFFF" opacity="0.9">
          <rect x="170" y="45" width="110" height="22" rx="11" />
          <rect x="740" y="38" width="130" height="24" rx="12" />
          <rect x="970" y="62" width="90" height="18" rx="9" />
        </g>
      </motion.svg>

      {/* Midground Elevated Namma Metro Viaduct & Train */}
      <motion.svg
        style={{ y: viaductY }}
        viewBox="0 0 1200 440"
        className="absolute inset-0 w-full h-full pointer-events-none"
        preserveAspectRatio="xMidYMax slice"
      >
        {/* Concrete viaduct pillars */}
        <g fill="#BCCCE4">
          <rect x="140" y="210" width="28" height="145" rx="4" />
          <rect x="380" y="210" width="28" height="145" rx="4" />
          <rect x="640" y="210" width="28" height="145" rx="4" />
          <rect x="900" y="210" width="28" height="145" rx="4" />
          <rect x="1090" y="210" width="28" height="145" rx="4" />
        </g>
        {/* Viaduct deck */}
        <rect x="0" y="196" width="1200" height="22" fill="#4F78BD" />
        <rect x="0" y="214" width="1200" height="6" fill="#3B5F9E" />

        {/* Overhead Skywalk Bridge connecting station concourse to bus bay */}
        <g>
          <rect x="490" y="216" width="185" height="30" rx="5" fill="#FFFFFF" stroke="#4F78BD" strokeWidth="2" />
          <text x="582" y="235" textAnchor="middle" fill="#141923" fontSize="11" fontWeight="700">
            OSM VERIFIED SKYWALK
          </text>
        </g>

        {/* Animated Metro Train gliding horizontally with scroll */}
        <motion.g style={{ x: metroX }}>
          <rect x="210" y="152" width="370" height="44" rx="10" fill="#FFFFFF" stroke="#4F78BD" strokeWidth="2.5" />
          {/* Purple & Green Line accent stripe */}
          <rect x="214" y="177" width="180" height="6" rx="3" fill="#7E3AF2" />
          <rect x="394" y="177" width="182" height="6" rx="3" fill="#169B6A" />
          {/* Windows */}
          <g fill="#DCE7F8">
            <rect x="230" y="160" width="34" height="13" rx="3" />
            <rect x="274" y="160" width="34" height="13" rx="3" />
            <rect x="318" y="160" width="34" height="13" rx="3" />
            <rect x="368" y="160" width="34" height="13" rx="3" />
            <rect x="412" y="160" width="34" height="13" rx="3" />
            <rect x="456" y="160" width="34" height="13" rx="3" />
            <rect x="500" y="160" width="34" height="13" rx="3" />
          </g>
          <circle cx="564" cy="174" r="4" fill="#E5B324" />
        </motion.g>
      </motion.svg>

      {/* Foreground Suburban Rail + BMTC Feeder Bus Bay + AI Sync Beacons */}
      <motion.svg
        style={{ y: foregroundY }}
        viewBox="0 0 1200 440"
        className="absolute inset-0 w-full h-full pointer-events-none"
        preserveAspectRatio="xMidYMax slice"
      >
        {/* Ground platform & road deck */}
        <rect x="0" y="340" width="1200" height="100" fill="#EEF2F8" />
        <rect x="0" y="340" width="1200" height="4" fill="#CBD6E8" />

        {/* Rail Track */}
        <rect x="0" y="316" width="520" height="5" fill="#7B8BA3" />
        <rect x="0" y="324" width="520" height="3" fill="#9AA8BD" />

        {/* Suburban / Express Train Nose on Left */}
        <g>
          <rect x="30" y="274" width="265" height="44" rx="9" fill="#222C3C" />
          <rect x="34" y="299" width="257" height="6" fill="#E5B324" />
          <rect x="242" y="282" width="38" height="14" rx="4" fill="#93C5FD" />
          <rect x="190" y="282" width="38" height="14" rx="3" fill="#CBD5E1" />
          <rect x="140" y="282" width="38" height="14" rx="3" fill="#CBD5E1" />
          <rect x="90" y="282" width="38" height="14" rx="3" fill="#CBD5E1" />
          <text x="118" y="314" fill="#FFFFFF" fontSize="9" fontWeight="700">
            SUBURBAN / RAIL
          </text>
        </g>

        {/* Covered Interchange Hub Canopy */}
        <g>
          <polygon points="445,274 710,274 730,290 425,290" fill="#4F78BD" />
          <rect x="445" y="290" width="10" height="50" fill="#8BA6D4" />
          <rect x="698" y="290" width="10" height="50" fill="#8BA6D4" />
          <rect x="520" y="296" width="115" height="26" rx="6" fill="#FFFFFF" stroke="#CBD6E8" />
          <text x="577" y="313" textAnchor="middle" fill="#141923" fontSize="10" fontWeight="700">
            AI RELAY SYNC +3m
          </text>
        </g>

        {/* Animated BMTC Feeder Buses gliding smoothly */}
        <motion.g style={{ x: busX }}>
          {/* Bus 1 (Steel Blue AC Vajra / Feeder) */}
          <g>
            <rect x="735" y="292" width="165" height="46" rx="9" fill="#4F78BD" />
            <rect x="742" y="299" width="150" height="16" rx="4" fill="#E2ECFB" />
            <rect x="735" y="321" width="165" height="5" fill="#E5B324" />
            <circle cx="768" cy="340" r="9" fill="#141923" />
            <circle cx="868" cy="340" r="9" fill="#141923" />
            <text x="818" y="335" textAnchor="middle" fill="#FFFFFF" fontSize="9" fontWeight="700">
              BMTC FEEDER
            </text>
          </g>

          {/* Bus 2 (Amber Feeder Loop) */}
          <g>
            <rect x="935" y="296" width="150" height="42" rx="9" fill="#FFFFFF" stroke="#4F78BD" strokeWidth="2" />
            <rect x="942" y="302" width="136" height="14" rx="4" fill="#DCE7F8" />
            <rect x="937" y="320" width="146" height="6" fill="#4F78BD" />
            <circle cx="965" cy="340" r="8.5" fill="#141923" />
            <circle cx="1055" cy="340" r="8.5" fill="#141923" />
            <text x="1010" y="335" textAnchor="middle" fill="#141923" fontSize="9" fontWeight="700">
              LAST-MILE BAY
            </text>
          </g>
        </motion.g>

        {/* Sync pulse arcs between Rail, Metro, and Feeder */}
        <g stroke="#169B6A" strokeWidth="2" strokeDasharray="5 5" fill="none">
          <path d="M295 292 Q370 245 455 280" />
          <path d="M685 280 Q715 255 745 295" />
        </g>
        <circle cx="455" cy="280" r="5" fill="#169B6A" />
        <circle cx="745" cy="295" r="5" fill="#E5B324" />
      </motion.svg>

      {/* Bottom Legend Bar inside the illustration */}
      <div className="absolute bottom-3 left-4 right-4 flex flex-wrap items-center justify-between gap-2 px-4 py-2 rounded-xl bg-white/90 backdrop-blur-sm border border-slate-200 text-xs font-medium text-slatecopy">
        <div className="flex items-center gap-4 flex-wrap">
          <span className="inline-flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-full bg-metroPurple" /> Namma Metro
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-full bg-ink" /> Railways & Suburban
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-full bg-steel" /> BMTC Feeder Bays
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-full bg-safeMint" /> OSM Verified Crossing
          </span>
        </div>
        <span className="text-[11px] font-mono text-steel-dark">
          Scroll to animate coordination layers
        </span>
      </div>
    </div>
  );
}

/**
 * Isometric cutaway illustration for the "Inside the Agent Brain" section.
 */
export function InterchangeCutawayDiagram() {
  return (
    <svg viewBox="0 0 540 360" className="w-full h-auto drop-shadow-sm">
      {/* Isometric Base Slab */}
      <polygon points="40,250 270,335 500,250 270,165" fill="#E8EEF8" stroke="#BACAE3" strokeWidth="2" />
      <polygon points="40,250 270,335 270,350 40,265" fill="#CEDAF0" />
      <polygon points="270,335 500,250 500,265 270,350" fill="#B5C7E4" />

      {/* Metro Viaduct Deck (Top Left -> Center) */}
      <polygon points="75,140 285,65 345,88 135,163" fill="#4F78BD" />
      <polygon points="75,140 135,163 135,175 75,152" fill="#365996" />
      {/* Metro Train Box */}
      <polygon points="115,112 255,62 292,76 152,126" fill="#FFFFFF" stroke="#4F78BD" strokeWidth="1.5" />
      <polygon points="115,112 152,126 152,146 115,132" fill="#EEF2F8" />
      <polygon points="152,126 292,76 292,96 152,146" fill="#DCE6F7" />
      <line x1="158" y1="138" x2="286" y2="92" stroke="#7E3AF2" strokeWidth="4" />

      {/* Skywalk Connector */}
      <polygon points="225,162 325,126 355,138 255,174" fill="#FFFFFF" stroke="#169B6A" strokeWidth="2" />
      <text x="292" y="156" textAnchor="middle" fill="#141923" fontSize="10" fontWeight="700" transform="rotate(-19 292 156)">
        GATE A FOB
      </text>

      {/* BMTC Bus Bay (Bottom Right) */}
      <polygon points="290,232 425,184 465,200 330,248" fill="#4F78BD" />
      <polygon points="290,232 330,248 330,268 290,252" fill="#3B5F9E" />
      <polygon points="330,248 465,200 465,220 330,268" fill="#E5B324" />
      <circle cx="355" cy="264" r="6" fill="#141923" />
      <circle cx="435" cy="235" r="6" fill="#141923" />

      {/* Railway Platform (Bottom Left) */}
      <polygon points="100,225 225,180 260,194 135,239" fill="#253042" />
      <polygon points="135,239 260,194 260,214 135,259" fill="#141923" />
      <line x1="142" y1="248" x2="252" y2="208" stroke="#E5B324" strokeWidth="3" />

      {/* NVIDIA NIM Brain Node Overhead */}
      <g>
        <rect x="200" y="14" width="150" height="36" rx="18" fill="#141923" />
        <circle cx="220" cy="32" r="5" fill="#169B6A" />
        <text x="283" y="36" textAnchor="middle" fill="#FFFFFF" fontSize="11" fontWeight="700">
          NVIDIA NIM BRAIN
        </text>
        <line x1="255" y1="50" x2="215" y2="96" stroke="#4F78BD" strokeWidth="1.5" strokeDasharray="4 4" />
        <line x1="275" y1="50" x2="292" y2="132" stroke="#169B6A" strokeWidth="1.5" strokeDasharray="4 4" />
        <line x1="305" y1="50" x2="375" y2="202" stroke="#E5B324" strokeWidth="1.5" strokeDasharray="4 4" />
      </g>
    </svg>
  );
}
