# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["pywebview>=6,<7"]
# ///

"""Pylicore: reproductor de video para estudiar."""

from __future__ import annotations

import http.server
import json
import mimetypes
import re
import shutil
import socketserver
import subprocess
import sys
import tempfile
import time
import threading
import urllib.parse
from pathlib import Path

HTML = r'''<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Pylicore</title>
  <style>
    :root {
      --bg: #121020;
      --panel: #19172c;
      --panel-hover: #23203c;
      --surface: #211e38;
      --border: #312d52;
      --text: #f7efea;
      --muted: #9b96bd;
      --accent: #e85d82;
      --accent-hover: #f27294;
      --accent-soft: rgba(232, 93, 130, 0.16);
      --gold: #f6c88b;
      --sky: #4a74d8;
      --danger: #fb7185;
    }

    * { box-sizing: border-box; }

    body {
      margin: 0;
      height: 100vh;
      display: grid;
      grid-template-columns: 1fr 330px;
      background: var(--bg);
      color: var(--text);
      font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Segoe UI", sans-serif;
      font-size: 13px;
      overflow: hidden;
    }

    body.sidebar-hidden {
      grid-template-columns: 1fr 0px;
    }

    body.fullscreen .topbar {
      display: none;
    }

    /* Left: Video Stage */
    .stage {
      display: flex;
      flex-direction: column;
      min-width: 0;
      background: #000;
    }

    .topbar {
      display: flex;
      align-items: center;
      gap: 10px;
      padding: 10px 14px;
      background: var(--panel);
      border-bottom: 1px solid var(--border);
    }

    .brand {
      font-weight: 700;
      letter-spacing: -0.02em;
      background: linear-gradient(90deg, var(--accent), var(--gold));
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
      font-size: 13px;
    }

    .media-title {
      flex: 1;
      min-width: 0;
      color: var(--text);
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
      font-weight: 500;
    }

    .pill-btn {
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--text);
      border-radius: 7px;
      padding: 5px 10px;
      font: inherit;
      font-size: 12px;
      font-weight: 500;
      cursor: pointer;
      transition: background 120ms ease, border-color 120ms ease;
    }

    .pill-btn:hover { background: #2c284a; border-color: #453f72; }

    .pill-btn.accent {
      background: var(--accent-soft);
      border-color: rgba(232, 93, 130, 0.45);
      color: #f9b4c7;
    }

    .pill-btn.accent:hover {
      background: rgba(232, 93, 130, 0.26);
      border-color: var(--accent);
    }

    .video-box {
      position: relative;
      flex: 1;
      min-height: 0;
      display: flex;
      align-items: center;
      justify-content: center;
      background: #000;
    }

    video {
      width: 100%;
      height: 100%;
      object-fit: contain;
      outline: none;
    }

    video::cue {
      background: rgba(10, 12, 16, 0.78);
      color: #fff;
      font-size: 16px;
      line-height: 1.4;
    }

    .placeholder {
      position: absolute;
      inset: 0;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      gap: 12px;
      color: var(--muted);
      background: radial-gradient(circle at 70% 30%, #241b3d 0%, #121020 65%);
    }

    .placeholder.hidden { display: none; }

    /* Bottom Player Controls */
    .player-bar {
      padding: 10px 16px 12px;
      background: var(--panel);
      border-top: 1px solid var(--border);
      display: flex;
      flex-direction: column;
      gap: 9px;
    }

    .timeline-wrap {
      position: relative;
      padding: 7px 0;
      cursor: pointer;
    }

    .timeline {
      position: relative;
      height: 6px;
      background: var(--surface);
      border-radius: 99px;
      transition: height 120ms ease;
    }

    .timeline-wrap:hover .timeline {
      height: 9px;
    }

    .timeline-segment {
      position: absolute;
      top: 0;
      bottom: 0;
      background: rgba(246, 200, 139, 0.22);
      border-radius: 99px;
      pointer-events: none;
      opacity: 0;
      transition: opacity 100ms ease;
    }

    .timeline-segment.visible { opacity: 1; }

    .timeline-fill {
      position: relative;
      height: 100%;
      width: 0%;
      background: linear-gradient(90deg, var(--sky) 0%, var(--accent) 62%, var(--gold) 100%);
      border-radius: 99px;
      pointer-events: none;
    }

    .timeline-cursor {
      position: absolute;
      top: -2px;
      bottom: -2px;
      width: 2px;
      background: var(--text);
      border-radius: 99px;
      pointer-events: none;
      opacity: 0;
      transform: translateX(-50%);
    }

    .timeline-cursor.visible { opacity: 0.9; }

    .timeline-tick {
      position: absolute;
      top: 0;
      bottom: 0;
      width: 2px;
      background: rgba(18, 16, 32, 0.92);
      pointer-events: none;
    }

    .timeline-tooltip {
      position: absolute;
      bottom: calc(100% + 6px);
      left: 0;
      display: flex;
      align-items: center;
      gap: 7px;
      max-width: 340px;
      padding: 6px 10px;
      border-radius: 8px;
      background: rgba(25, 23, 44, 0.96);
      border: 1px solid #453f72;
      box-shadow: 0 8px 24px rgba(0, 0, 0, 0.45);
      pointer-events: none;
      opacity: 0;
      transform: translateY(4px);
      transition: opacity 100ms ease, transform 100ms ease;
      z-index: 20;
      white-space: nowrap;
    }

    .timeline-tooltip.visible {
      opacity: 1;
      transform: translateY(0);
    }

    .tt-time {
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 11px;
      font-weight: 700;
      color: var(--gold);
      font-variant-numeric: tabular-nums;
      flex-shrink: 0;
    }

    .tt-title {
      font-size: 12px;
      color: var(--text);
      overflow: hidden;
      text-overflow: ellipsis;
    }

    .bar-row {
      display: flex;
      align-items: center;
      gap: 8px;
    }

    .bar-group {
      display: flex;
      align-items: center;
      gap: 4px;
    }

    .bar-spacer { flex: 1; }

    .ctrl-btn {
      border: 0;
      background: transparent;
      color: var(--text);
      padding: 5px 8px;
      border-radius: 6px;
      font: inherit;
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
      font-variant-numeric: tabular-nums;
      transition: background 120ms ease, color 120ms ease;
    }

    .ctrl-btn:hover { background: var(--panel-hover); }

    .ctrl-btn.primary {
      background: var(--accent);
      color: #fff;
      width: 34px;
      height: 28px;
      display: grid;
      place-items: center;
      padding: 0;
      font-size: 13px;
      box-shadow: 0 0 14px rgba(232, 93, 130, 0.32);
    }

    .ctrl-btn.primary:hover { background: var(--accent-hover); }

    .ctrl-btn.active {
      background: var(--accent-soft);
      color: #f9b4c7;
    }

    .time-label {
      font-size: 12px;
      color: var(--muted);
      font-variant-numeric: tabular-nums;
      margin-left: 6px;
    }

    .speed-tag {
      font-size: 12px;
      font-weight: 700;
      color: var(--gold);
      min-width: 44px;
      text-align: center;
      font-variant-numeric: tabular-nums;
    }

    select {
      background: var(--surface);
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 6px;
      padding: 4px 8px;
      font: inherit;
      font-size: 12px;
      max-width: 150px;
      outline: none;
    }

    select:focus { border-color: var(--sky); }

    /* Right: MuxPM-inspired Sidebar */
    aside {
      display: flex;
      flex-direction: column;
      background: var(--panel);
      border-left: 1px solid var(--border);
      min-width: 0;
      overflow: hidden;
    }

    .side-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 11px 14px;
      border-bottom: 1px solid var(--border);
    }

    .side-title {
      font-weight: 600;
      font-size: 12px;
      letter-spacing: 0.04em;
      text-transform: uppercase;
      color: var(--muted);
    }

    .side-tools {
      padding: 8px 12px;
      border-bottom: 1px solid var(--border);
      display: flex;
      flex-direction: column;
      gap: 8px;
    }

    .search-input,
    .bookmark-input {
      width: 100%;
      background: var(--bg);
      border: 1px solid var(--border);
      color: var(--text);
      border-radius: 7px;
      padding: 7px 10px;
      font: inherit;
      font-size: 12px;
      outline: none;
    }

    .search-input:focus,
    .bookmark-input:focus { border-color: var(--sky); }

    .bookmark-form {
      display: none;
      gap: 6px;
      align-items: center;
    }

    .bookmark-form.open { display: flex; }

    .chapter-list {
      flex: 1;
      overflow-y: auto;
      padding: 6px 0;
    }

    .chap-row {
      position: relative;
      display: grid;
      grid-template-columns: 56px 1fr auto;
      align-items: center;
      gap: 8px;
      padding: 9px 14px;
      cursor: pointer;
      border-left: 3px solid transparent;
      transition: background 110ms ease, border-color 110ms ease;
    }

    .chap-row:hover { background: var(--panel-hover); }

    .chap-row.active {
      background: var(--accent-soft);
      border-left-color: var(--accent);
    }

    .chap-ts {
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 11px;
      color: var(--muted);
      font-variant-numeric: tabular-nums;
    }

    .chap-row.active .chap-ts { color: var(--gold); font-weight: 600; }

    .chap-text {
      color: var(--text);
      line-height: 1.35;
      overflow: hidden;
      display: -webkit-box;
      -webkit-line-clamp: 2;
      -webkit-box-orient: vertical;
    }

    .chap-del {
      opacity: 0;
      border: 0;
      background: transparent;
      color: var(--muted);
      cursor: pointer;
      font-size: 14px;
      padding: 2px 5px;
      border-radius: 4px;
    }

    .chap-row:hover .chap-del { opacity: 1; }
    .chap-del:hover { color: var(--danger); background: rgba(248, 113, 113, 0.12); }

    .side-empty {
      padding: 28px 16px;
      color: var(--muted);
      text-align: center;
      line-height: 1.5;
    }

    .side-footer {
      padding: 8px 14px;
      border-top: 1px solid var(--border);
      font-size: 11px;
      color: var(--muted);
      display: flex;
      justify-content: space-between;
    }
  </style>
</head>
<body>
  <section class="stage">
    <div class="topbar">
      <span class="brand">Pylicore</span>
      <span class="media-title" id="mediaTitle">Sin video abierto</span>
      <button class="pill-btn accent" id="openBtn">Abrir video…</button>
      <button class="pill-btn" id="toggleSideBtn" title="Mostrar u ocultar barra lateral">Panel</button>
    </div>

    <div class="video-box">
      <video id="video" playsinline></video>
      <div class="placeholder" id="placeholder">
        <div>Abre un archivo <strong>.mkv</strong> o <strong>.mp4</strong> para reproducirlo aquí</div>
        <button class="pill-btn accent" id="openBtn2">Elegir archivo…</button>
      </div>
    </div>

    <div class="player-bar">
      <div class="timeline-wrap" id="timelineWrap">
        <div class="timeline-tooltip" id="timelineTooltip">
          <span class="tt-time" id="ttTime">00:00</span>
          <span class="tt-title" id="ttTitle"></span>
        </div>
        <div class="timeline" id="timeline">
          <div class="timeline-segment" id="timelineSegment"></div>
          <div class="timeline-fill" id="timelineFill"></div>
          <div class="timeline-cursor" id="timelineCursor"></div>
        </div>
      </div>

      <div class="bar-row">
        <div class="bar-group">
          <button class="ctrl-btn" data-seek="-30">-30s</button>
          <button class="ctrl-btn" data-seek="-10">-10s</button>
          <button class="ctrl-btn primary" id="playBtn">▶</button>
          <button class="ctrl-btn" data-seek="10">+10s</button>
          <button class="ctrl-btn" data-seek="30">+30s</button>
          <span class="time-label" id="timeLabel">00:00 / 00:00</span>
        </div>

        <div class="bar-spacer"></div>

        <div class="bar-group">
          <button class="ctrl-btn" id="stepDown">−</button>
          <span class="speed-tag" id="speedTag">1.00x</span>
          <button class="ctrl-btn" id="stepUp">+</button>
          <button class="ctrl-btn" data-rate="50">0.5x</button>
          <button class="ctrl-btn" data-rate="80">0.8x</button>
          <button class="ctrl-btn active" data-rate="100">1x</button>
          <button class="ctrl-btn" data-rate="150">1.5x</button>
          <button class="ctrl-btn" data-rate="200">2x</button>
        </div>

        <select id="subSelect" title="Subtítulos">
          <option value="">Sub: Off</option>
        </select>

        <button class="ctrl-btn" id="fsBtn" title="Pantalla completa (F)">⛶</button>
      </div>
    </div>
  </section>

  <aside>
    <div class="side-header">
      <span class="side-title" id="sideTitle">Capítulos</span>
      <button class="pill-btn accent" id="addMarkBtn" title="Añadir marca en el segundo actual (B)">+ Marca</button>
    </div>

    <div class="side-tools">
      <div class="bookmark-form" id="bookmarkForm">
        <input class="bookmark-input" id="bookmarkInput" placeholder="Título de la marca…" />
        <button class="pill-btn accent" id="saveMarkBtn">Guardar</button>
      </div>
      <input class="search-input" id="searchInput" placeholder="Filtrar capítulos…" />
    </div>

    <div class="chapter-list" id="chapterList">
      <div class="side-empty">
        Aquí aparecerán los capítulos embebidos o tus marcas de <code>.cap.txt</code>.
      </div>
    </div>

    <div class="side-footer">
      <span id="sourceLabel">Sin fuente</span>
      <span>B: marca · F: full · P: panel</span>
    </div>
  </aside>

  <script>
    const video = document.getElementById("video");
    const timelineWrap = document.getElementById("timelineWrap");
    const timeline = document.getElementById("timeline");
    const timelineFill = document.getElementById("timelineFill");
    const timelineSegment = document.getElementById("timelineSegment");
    const timelineCursor = document.getElementById("timelineCursor");
    const timelineTooltip = document.getElementById("timelineTooltip");
    const ttTime = document.getElementById("ttTime");
    const ttTitle = document.getElementById("ttTitle");
    const playBtn = document.getElementById("playBtn");
    const fsBtn = document.getElementById("fsBtn");
    const timeLabel = document.getElementById("timeLabel");
    const speedTag = document.getElementById("speedTag");
    const subSelect = document.getElementById("subSelect");
    const chapterList = document.getElementById("chapterList");
    const sideTitle = document.getElementById("sideTitle");
    const sourceLabel = document.getElementById("sourceLabel");
    const mediaTitle = document.getElementById("mediaTitle");
    const placeholder = document.getElementById("placeholder");
    const bookmarkForm = document.getElementById("bookmarkForm");
    const bookmarkInput = document.getElementById("bookmarkInput");
    const searchInput = document.getElementById("searchInput");

    let chapters = [];
    let ratePct = 100;
    let activeChapIdx = null;
    let pendingMarkSec = 0;

    function fmtTime(sec) {
      const s = Math.max(0, Math.floor(sec || 0));
      const h = Math.floor(s / 3600);
      const m = Math.floor((s % 3600) / 60);
      const r = s % 60;
      const pad = (n) => String(n).padStart(2, "0");
      return h > 0 ? `${pad(h)}:${pad(m)}:${pad(r)}` : `${pad(m)}:${pad(r)}`;
    }

    function setRatePct(pct) {
      ratePct = Math.max(25, Math.min(400, Math.round(pct)));
      video.playbackRate = ratePct / 100;
      speedTag.textContent = `${(ratePct / 100).toFixed(2)}x`;
      document.querySelectorAll("[data-rate]").forEach((btn) => {
        btn.classList.toggle("active", Number(btn.dataset.rate) === ratePct);
      });
    }

    function renderTicks() {
      timeline.querySelectorAll(".timeline-tick").forEach((n) => n.remove());
      const dur = video.duration || 0;
      if (!dur || !chapters.length) return;
      chapters.forEach((ch) => {
        if (ch.seconds <= 0 || ch.seconds >= dur) return;
        const tick = document.createElement("div");
        tick.className = "timeline-tick";
        tick.style.left = `${(ch.seconds / dur) * 100}%`;
        timeline.appendChild(tick);
      });
    }

    function renderChapters() {
      const q = searchInput.value.trim().toLowerCase();
      const filtered = q
        ? chapters.filter((c) => c.title.toLowerCase().includes(q))
        : chapters;

      sideTitle.textContent = `Capítulos (${chapters.length})`;
      if (!filtered.length) {
        chapterList.innerHTML = chapters.length
          ? '<div class="side-empty">Sin coincidencias.</div>'
          : '<div class="side-empty">Sin capítulos aún. Pulsa <strong>+ Marca</strong> (o tecla <code>B</code>) para crear el primero.</div>';
        return;
      }

      chapterList.innerHTML = "";
      filtered.forEach((ch) => {
        const row = document.createElement("div");
        row.className = "chap-row" + (ch.index === activeChapIdx ? " active" : "");
        row.dataset.index = String(ch.index);

        const ts = document.createElement("span");
        ts.className = "chap-ts";
        ts.textContent = fmtTime(ch.seconds);

        const title = document.createElement("span");
        title.className = "chap-text";
        title.textContent = ch.title;

        const del = document.createElement("button");
        del.className = "chap-del";
        del.textContent = "×";
        del.title = "Eliminar marca";
        del.addEventListener("click", async (ev) => {
          ev.stopPropagation();
          const res = await window.pywebview.api.delete_bookmark(ch.index);
          if (res && res.ok) {
            chapters = res.chapters;
            updateSourceLabel(res.chapter_source);
            renderChapters();
            renderTicks();
          }
        });

        row.append(ts, title, del);
        row.addEventListener("click", () => {
          video.currentTime = ch.seconds;
          if (video.paused) video.play().catch(() => {});
        });
        chapterList.appendChild(row);
      });
    }

    function updateActiveChapter() {
      if (!chapters.length) return;
      const now = video.currentTime || 0;
      let nextIdx = chapters[0].index;
      for (const ch of chapters) {
        if (ch.seconds <= now + 0.5) nextIdx = ch.index;
        else break;
      }
      if (nextIdx === activeChapIdx) return;
      activeChapIdx = nextIdx;
      chapterList.querySelectorAll(".chap-row").forEach((row) => {
        const isAct = Number(row.dataset.index) === activeChapIdx;
        row.classList.toggle("active", isAct);
        if (isAct) row.scrollIntoView({ block: "nearest", behavior: "smooth" });
      });
    }

    function updateSourceLabel(src) {
      sourceLabel.textContent =
        src === "cap"
          ? "Fuente: .cap.txt"
          : src === "embedded"
            ? "Fuente: embebidos"
            : "Sin capítulos";
    }

    function loadSubtitles(subs) {
      video.querySelectorAll("track").forEach((t) => t.remove());
      subSelect.innerHTML = '<option value="">Sub: Off</option>';
      (subs || []).forEach((s) => {
        const track = document.createElement("track");
        track.kind = "subtitles";
        track.label = s.label;
        track.src = s.url;
        track.dataset.id = s.id;
        video.appendChild(track);

        const opt = document.createElement("option");
        opt.value = s.id;
        opt.textContent = s.label;
        subSelect.appendChild(opt);
      });
    }

    window.__onMediaLoaded = function (payload) {
      if (!payload || !payload.loaded) return;
      placeholder.classList.add("hidden");
      mediaTitle.textContent = payload.name;
      chapters = payload.chapters || [];
      activeChapIdx = null;
      updateSourceLabel(payload.chapter_source);
      renderChapters();
      loadSubtitles(payload.subtitles);
      video.src = payload.media_url;
      video.load();
      setRatePct(ratePct);
      video.play().catch(() => {});
    };

    async function pickFile() {
      const res = await window.pywebview.api.pick_file();
      if (res && res.error) mediaTitle.textContent = res.error;
    }

    function openBookmarkForm() {
      if (!video.src) return;
      pendingMarkSec = video.currentTime || 0;
      bookmarkForm.classList.add("open");
      bookmarkInput.value = "";
      bookmarkInput.placeholder = `Marca en ${fmtTime(pendingMarkSec)}…`;
      bookmarkInput.focus();
    }

    async function saveBookmark() {
      const res = await window.pywebview.api.add_bookmark(pendingMarkSec, bookmarkInput.value);
      bookmarkForm.classList.remove("open");
      if (res && res.ok) {
        chapters = res.chapters;
        updateSourceLabel(res.chapter_source);
        renderChapters();
        renderTicks();
        updateActiveChapter();
      }
    }

    function stepChapter(delta) {
      if (!chapters.length) return;
      const curPos = chapters.findIndex((c) => c.index === activeChapIdx);
      const basePos = curPos >= 0 ? curPos : 0;
      const targetPos = Math.max(0, Math.min(chapters.length - 1, basePos + delta));
      video.currentTime = chapters[targetPos].seconds;
      if (video.paused) video.play().catch(() => {});
      updateActiveChapter();
    }

    async function toggleFullscreen() {
      const res = await window.pywebview.api.toggle_fullscreen();
      if (res && "fullscreen" in res) {
        document.body.classList.toggle("fullscreen", Boolean(res.fullscreen));
        fsBtn.classList.toggle("active", Boolean(res.fullscreen));
      }
    }

    fsBtn.addEventListener("click", toggleFullscreen);

    document.getElementById("openBtn").addEventListener("click", pickFile);
    document.getElementById("openBtn2").addEventListener("click", pickFile);
    document.getElementById("toggleSideBtn").addEventListener("click", () => {
      document.body.classList.toggle("sidebar-hidden");
    });

    document.getElementById("addMarkBtn").addEventListener("click", openBookmarkForm);
    document.getElementById("saveMarkBtn").addEventListener("click", saveBookmark);
    bookmarkInput.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter") saveBookmark();
      if (ev.key === "Escape") bookmarkForm.classList.remove("open");
    });
    searchInput.addEventListener("input", renderChapters);

    playBtn.addEventListener("click", () => {
      if (video.paused) video.play().catch(() => {});
      else video.pause();
    });

    video.addEventListener("click", () => {
      if (video.paused) video.play().catch(() => {});
      else video.pause();
    });
    video.addEventListener("error", () => { mediaTitle.textContent = "No se pudo reproducir este video. Comprueba el formato o los códecs."; });
    video.addEventListener("play", () => { playBtn.textContent = "❚❚"; });
    video.addEventListener("pause", () => { playBtn.textContent = "▶"; });
    video.addEventListener("loadedmetadata", () => {
      setRatePct(ratePct);
      renderTicks();
    });
    video.addEventListener("timeupdate", () => {
      const cur = video.currentTime || 0;
      const dur = video.duration || 0;
      timelineFill.style.width = dur > 0 ? `${(cur / dur) * 100}%` : "0%";
      updateActiveChapter();
      const chapNote =
        chapters.length && activeChapIdx
          ? ` · #${String(activeChapIdx).padStart(2, "0")}/${chapters.length}`
          : "";
      timeLabel.textContent = `${fmtTime(cur)} / ${fmtTime(dur)}${chapNote}`;
    });

    let scrubbing = false;

    function chapterSpanAt(sec, dur) {
      if (!chapters.length) return null;
      let matchIdx = -1;
      for (let i = 0; i < chapters.length; i++) {
        if (chapters[i].seconds <= sec + 0.001) matchIdx = i;
        else break;
      }
      if (matchIdx < 0) return null;
      const ch = chapters[matchIdx];
      const nextStart = matchIdx + 1 < chapters.length ? chapters[matchIdx + 1].seconds : dur;
      return { chapter: ch, start: ch.seconds, end: Math.max(ch.seconds, nextStart) };
    }

    function updateTimelineHover(clientX) {
      const dur = video.duration || 0;
      if (!dur) return;
      const rect = timeline.getBoundingClientRect();
      const ratio = Math.max(0, Math.min(1, (clientX - rect.left) / rect.width));
      const hoverSec = ratio * dur;
      const span = chapterSpanAt(hoverSec, dur);

      timelineCursor.style.left = `${ratio * 100}%`;
      timelineCursor.classList.add("visible");

      if (span) {
        timelineSegment.style.left = `${(span.start / dur) * 100}%`;
        timelineSegment.style.width = `${((span.end - span.start) / dur) * 100}%`;
        timelineSegment.classList.add("visible");
        ttTitle.textContent = span.chapter.title;
        ttTitle.style.display = "";
      } else {
        timelineSegment.classList.remove("visible");
        ttTitle.textContent = "";
        ttTitle.style.display = "none";
      }

      ttTime.textContent = fmtTime(hoverSec);
      timelineTooltip.classList.add("visible");
      const tipW = timelineTooltip.offsetWidth || 120;
      const rawLeft = ratio * rect.width - tipW / 2;
      const clampedLeft = Math.max(0, Math.min(rect.width - tipW, rawLeft));
      timelineTooltip.style.left = `${clampedLeft}px`;
      return hoverSec;
    }

    function hideTimelineHover() {
      timelineTooltip.classList.remove("visible");
      timelineCursor.classList.remove("visible");
      timelineSegment.classList.remove("visible");
    }

    timelineWrap.addEventListener("pointermove", (ev) => {
      const sec = updateTimelineHover(ev.clientX);
      if (scrubbing && sec !== undefined) video.currentTime = sec;
    });

    timelineWrap.addEventListener("pointerdown", (ev) => {
      scrubbing = true;
      timelineWrap.setPointerCapture(ev.pointerId);
      const sec = updateTimelineHover(ev.clientX);
      if (sec !== undefined) video.currentTime = sec;
    });

    timelineWrap.addEventListener("pointerup", (ev) => {
      scrubbing = false;
      if (timelineWrap.hasPointerCapture(ev.pointerId)) {
        timelineWrap.releasePointerCapture(ev.pointerId);
      }
    });

    timelineWrap.addEventListener("pointerleave", () => {
      if (!scrubbing) hideTimelineHover();
    });

    document.querySelectorAll("[data-seek]").forEach((btn) => {
      btn.addEventListener("click", () => {
        video.currentTime = Math.max(0, (video.currentTime || 0) + Number(btn.dataset.seek));
      });
    });

    document.querySelectorAll("[data-rate]").forEach((btn) => {
      btn.addEventListener("click", () => setRatePct(Number(btn.dataset.rate)));
    });
    document.getElementById("stepDown").addEventListener("click", () => setRatePct(ratePct - 10));
    document.getElementById("stepUp").addEventListener("click", () => setRatePct(ratePct + 10));

    subSelect.addEventListener("change", () => {
      const chosen = subSelect.value;
      const tracks = video.querySelectorAll("track");
      for (let i = 0; i < video.textTracks.length; i++) {
        const trackEl = tracks[i];
        video.textTracks[i].mode =
          chosen && trackEl && trackEl.dataset.id === chosen ? "showing" : "disabled";
      }
    });

    window.addEventListener("keydown", (ev) => {
      if (ev.target.tagName === "INPUT" || ev.target.tagName === "SELECT") return;
      if (ev.code === "Space") { ev.preventDefault(); playBtn.click(); }
      else if (ev.key === "ArrowLeft" && ev.shiftKey) { ev.preventDefault(); stepChapter(-1); }
      else if (ev.key === "ArrowRight" && ev.shiftKey) { ev.preventDefault(); stepChapter(1); }
      else if (ev.key === "ArrowLeft") { ev.preventDefault(); video.currentTime = Math.max(0, video.currentTime - 10); }
      else if (ev.key === "ArrowRight") { ev.preventDefault(); video.currentTime += 10; }
      else if (ev.key === "[") setRatePct(ratePct - 10);
      else if (ev.key === "]") setRatePct(ratePct + 10);
      else if (ev.key === "1") setRatePct(100);
      else if (ev.key.toLowerCase() === "b") { ev.preventDefault(); openBookmarkForm(); }
      else if (ev.key.toLowerCase() === "f") { ev.preventDefault(); toggleFullscreen(); }
      else if (ev.key.toLowerCase() === "p") { ev.preventDefault(); document.body.classList.toggle("sidebar-hidden"); }
      else if (ev.key === "Escape" && document.body.classList.contains("fullscreen")) {
        ev.preventDefault();
        toggleFullscreen();
      }
    });

    window.addEventListener("pywebviewready", async () => {
      const st = await window.pywebview.api.get_state();
      if (st && st.loaded) window.__onMediaLoaded(st);
    });
  </script>
</body>
</html>
'''

WINDOW_WIDTH = 1220
WINDOW_HEIGHT = 740
WINDOW_MIN_WIDTH = 860
WINDOW_MIN_HEIGHT = 540

CAP_HMS = re.compile(r"^(\d+):(\d{2}):(\d{2})\s+(.+)$")
CAP_MS = re.compile(r"^(\d+):(\d{2})\s+(.+)$")
RANGE_RE = re.compile(r"bytes=(\d*)-(\d*)")
NATIVE_VIDEO_EXTS = {".mp4", ".m4v", ".mov", ".webm"}
WEBKIT_VIDEO_CODECS = {"h264", "hevc", "av1", "vp9"}
WEBKIT_AUDIO_CODECS = {"aac", "mp3", "alac", "flac", "opus"}
WINDOWS_VIDEO_CODECS = {"h264"}
WINDOWS_AUDIO_CODECS = {"aac", "mp3"}


def main() -> None:
    if sys.argv[1:] in (["--smoke-test"], ["--smoke-test-ui"]):
        _smoke_test(ui=sys.argv[1] == "--smoke-test-ui")
        return

    import webview

    initial_file = Path(sys.argv[1]).expanduser().resolve() if len(sys.argv) > 1 else None
    bridge = PylicoreApp(webview)
    html_url = bridge.start_server()

    window = webview.create_window(
        "Pylicore",
        url=html_url,
        js_api=bridge,
        width=WINDOW_WIDTH,
        height=WINDOW_HEIGHT,
        min_size=(WINDOW_MIN_WIDTH, WINDOW_MIN_HEIGHT),
        background_color="#121020",
    )
    bridge.attach_window(window)

    def on_loaded() -> None:
        if initial_file and initial_file.is_file():
            bridge.open_path(str(initial_file))

    def on_closed() -> None:
        bridge.shutdown()

    window.events.loaded += on_loaded
    window.events.closed += on_closed
    webview.start(gui="edgechromium" if sys.platform == "win32" else None)


class _ReusableThreadingServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


class PylicoreApp:
    """Backend local: sirve video con HTTP Range, subtítulos WebVTT y capítulos .cap.txt."""

    def __init__(self, webview_mod) -> None:
        self._webview = webview_mod
        self._window = None
        self._tmp_dir = tempfile.TemporaryDirectory(prefix="pylicore_")
        self._server: _ReusableThreadingServer | None = None
        self._port = 0
        self._lock = threading.Lock()

        self._media_path: Path | None = None
        self._playable_path: Path | None = None
        self._chapters: list[dict] = []
        self._chapter_source = "none"
        self._subtitles: list[dict] = []  # [{"id": str, "label": str, "vtt_path": Path}]
        self._media_token = 0
        self._is_fullscreen = False

    def attach_window(self, window) -> None:
        self._window = window

    def toggle_fullscreen(self) -> dict:
        if not self._window:
            return {"fullscreen": False}
        self._window.toggle_fullscreen()
        self._is_fullscreen = not self._is_fullscreen
        return {"fullscreen": self._is_fullscreen}

    def exit_fullscreen(self) -> dict:
        if self._window and self._is_fullscreen:
            self._window.toggle_fullscreen()
            self._is_fullscreen = False
        return {"fullscreen": self._is_fullscreen}

    def start_server(self) -> str:
        app_ref = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self) -> None:  # noqa: N802
                parsed = urllib.parse.urlparse(self.path)
                route = parsed.path
                if route in ("/", "/index.html"):
                    self._send_bytes(
                        HTML.encode("utf-8"),
                        "text/html; charset=utf-8",
                    )
                    return
                if route == "/media":
                    path = app_ref.get_playable_path()
                    if not path or not path.is_file():
                        self.send_error(404, "No media loaded")
                        return
                    self._send_file_range(path)
                    return
                if route.startswith("/sub/"):
                    sub_id = route.removeprefix("/sub/").removesuffix(".vtt")
                    vtt_path = app_ref.get_subtitle_path(sub_id)
                    if not vtt_path or not vtt_path.is_file():
                        self.send_error(404, "Subtitle not found")
                        return
                    self._send_bytes(vtt_path.read_bytes(), "text/vtt; charset=utf-8")
                    return
                self.send_error(404)

            def log_message(self, format: str, *args) -> None:  # noqa: A002
                return

            def _send_bytes(self, data: bytes, content_type: str) -> None:
                self.send_response(200)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(data)

            def _send_file_range(self, file_path: Path) -> None:
                file_size = file_path.stat().st_size
                mime = mimetypes.guess_type(file_path.name)[0] or "video/mp4"
                range_hdr = self.headers.get("Range")
                start, end = 0, file_size - 1
                status = 200

                if range_hdr:
                    bounds = _parse_byte_range(range_hdr, file_size)
                    if bounds is None:
                        self.send_response(416)
                        self.send_header("Content-Range", f"bytes */{file_size}")
                        self.send_header("Content-Length", "0")
                        self.end_headers()
                        return
                    start, end = bounds
                    status = 206

                length = end - start + 1
                self.send_response(status)
                self.send_header("Content-Type", mime)
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Length", str(length))
                if status == 206:
                    self.send_header("Content-Range", f"bytes {start}-{end}/{file_size}")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()

                with file_path.open("rb") as fh:
                    fh.seek(start)
                    remaining = length
                    while remaining > 0:
                        chunk = fh.read(min(256 * 1024, remaining))
                        if not chunk:
                            break
                        try:
                            self.wfile.write(chunk)
                        except (BrokenPipeError, ConnectionResetError):
                            break
                        remaining -= len(chunk)

        self._server = _ReusableThreadingServer(("127.0.0.1", 0), Handler)
        self._port = int(self._server.server_address[1])
        threading.Thread(target=self._server.serve_forever, daemon=True).start()
        return f"http://127.0.0.1:{self._port}/"

    def get_playable_path(self) -> Path | None:
        with self._lock:
            return self._playable_path

    def get_subtitle_path(self, sub_id: str) -> Path | None:
        with self._lock:
            for item in self._subtitles:
                if item["id"] == sub_id:
                    return item["vtt_path"]
            return None

    def get_state(self) -> dict:
        with self._lock:
            if not self._media_path:
                return {"loaded": False}
            return self._build_payload()

    def pick_file(self) -> dict:
        if not self._window:
            return {"ok": False, "error": "Ventana no inicializada."}
        file_types = (
            "Video (*.mkv;*.mp4;*.mov;*.m4v;*.webm)",
            "Todos los archivos (*.*)",
        )
        selection = self._window.create_file_dialog(
            self._webview.FileDialog.OPEN,
            allow_multiple=False,
            file_types=file_types,
        )
        if not selection:
            return {"ok": False, "cancelled": True}
        return self.open_path(selection[0])

    def open_path(self, raw_path: str) -> dict:
        path = Path(raw_path).expanduser().resolve()
        if not path.is_file():
            return {"ok": False, "error": f"No existe: {path}"}

        tmp_root = Path(self._tmp_dir.name)
        playable, remuxed, err = _prepare_playable_media(path, tmp_root)
        if err or not playable:
            return {"ok": False, "error": err or "No se pudo preparar el video."}

        chapters, source = _load_chapters(path)
        subtitles = _load_subtitles(path, tmp_root)

        with self._lock:
            self._media_token += 1
            self._media_path = path
            self._playable_path = playable
            self._chapters = chapters
            self._chapter_source = source
            self._subtitles = subtitles
            payload = self._build_payload()
            payload["remuxed"] = remuxed

        if self._window:
            self._window.evaluate_js(f"window.__onMediaLoaded({json.dumps(payload)})")
        return payload

    def add_bookmark(self, seconds: float, raw_title: str) -> dict:
        with self._lock:
            if not self._media_path:
                return {"ok": False, "error": "No hay video abierto."}
            secs = max(0, int(round(seconds)))
            title = raw_title.strip() or f"Marca {_format_hms(secs)}"
            updated = [dict(ch) for ch in self._chapters]
            updated.append({"index": 0, "seconds": float(secs), "title": title})
            updated.sort(key=lambda ch: ch["seconds"])
            for idx, ch in enumerate(updated, start=1):
                ch["index"] = idx
            cap_path = self._media_path.with_suffix(".cap.txt")
            _write_cap_file(cap_path, updated)
            self._chapters = updated
            self._chapter_source = "cap"
            return {
                "ok": True,
                "chapters": self._chapters,
                "chapter_source": self._chapter_source,
                "cap_name": cap_path.name,
            }

    def delete_bookmark(self, index: int) -> dict:
        with self._lock:
            if not self._media_path:
                return {"ok": False, "error": "No hay video abierto."}
            remaining = [dict(ch) for ch in self._chapters if ch["index"] != int(index)]
            for idx, ch in enumerate(remaining, start=1):
                ch["index"] = idx
            cap_path = self._media_path.with_suffix(".cap.txt")
            _write_cap_file(cap_path, remaining)
            self._chapters = remaining
            self._chapter_source = "cap"
            return {
                "ok": True,
                "chapters": self._chapters,
                "chapter_source": self._chapter_source,
            }

    def shutdown(self) -> None:
        if self._server:
            self._server.shutdown()
            self._server.server_close()
            self._server = None
        self._tmp_dir.cleanup()

    def _build_payload(self) -> dict:
        assert self._media_path is not None
        return {
            "ok": True,
            "loaded": True,
            "name": self._media_path.name,
            "media_url": f"/media?t={self._media_token}",
            "chapters": self._chapters,
            "chapter_source": self._chapter_source,
            "subtitles": [
                {
                    "id": s["id"],
                    "label": s["label"],
                    "url": f"/sub/{s['id']}.vtt?t={self._media_token}",
                }
                for s in self._subtitles
            ],
        }


def _parse_byte_range(header: str, size: int) -> tuple[int, int] | None:
    match = RANGE_RE.fullmatch(header.strip())
    if not match or size <= 0:
        return None
    raw_start, raw_end = match.groups()
    if not raw_start:
        if not raw_end or int(raw_end) == 0:
            return None
        return max(0, size - int(raw_end)), size - 1
    start = int(raw_start)
    end = min(int(raw_end), size - 1) if raw_end else size - 1
    return (start, end) if start <= end else None


def _find_tool(name: str) -> str | None:
    """Find an included FFmpeg executable, or use one installed on the system."""
    executable = name + (".exe" if sys.platform == "win32" else "")
    bundled = Path(__file__).resolve().parent / "ffmpeg" / executable
    if bundled.is_file():
        return str(bundled)
    return shutil.which(name)


def _smoke_test(ui: bool = False) -> None:
    import webview

    for name in ("ffmpeg", "ffprobe"):
        tool = _find_tool(name)
        if not tool or (getattr(sys, "frozen", False) and
                        Path(tool).parent != Path(__file__).resolve().parent / "ffmpeg"):
            raise RuntimeError(f"Missing bundled {name}")
        subprocess.run([tool, "-version"], capture_output=True, check=True, timeout=30)

    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        sample = root / "sample.mkv"
        subprocess.run(
            [_find_tool("ffmpeg"), "-v", "error", "-f", "lavfi", "-i",
             "color=size=64x64:rate=10:duration=3", "-c:v", "mpeg4", str(sample)],
            capture_output=True, check=True, timeout=30,
        )
        playable, _, error = _prepare_playable_media(sample, root)
        if error or not playable or _probe_codecs(playable)[0] != "h264":
            raise RuntimeError(error or "MKV conversion failed")
        if ui:
            _smoke_test_playback(webview, playable)


def _smoke_test_playback(webview, playable: Path) -> None:
    bridge = PylicoreApp(webview)
    url = bridge.start_server()
    try:
        window = webview.create_window("Pylicore smoke test", url, js_api=bridge)
        bridge.attach_window(window)
        ready = threading.Event()
        window.events.loaded += lambda: ready.set()
        errors = []
        played = threading.Event()

        def verify() -> None:
            try:
                if not ready.wait(20):
                    raise RuntimeError("WebView did not load")
                result = bridge.open_path(str(playable))
                if not result.get("ok"):
                    raise RuntimeError(str(result))
                window.evaluate_js("document.querySelector('video').muted = true; void document.querySelector('video').play().catch(() => {})")
                deadline = time.monotonic() + 20
                while time.monotonic() < deadline:
                    if window.evaluate_js("document.querySelector('video').currentTime > 0.2"):
                        played.set()
                        return
                    time.sleep(0.2)
                raise RuntimeError("WebView did not play video")
            except Exception as exc:
                errors.append(exc)
            finally:
                window.destroy()

        webview.start(verify, gui="edgechromium" if sys.platform == "win32" else None)
        if errors:
            raise RuntimeError("Playback test failed") from errors[0]
        if not played.is_set():
            raise RuntimeError("WebView closed before playback was verified")
    finally:
        bridge.shutdown()


def _prepare_playable_media(
    media_path: Path, tmp_root: Path
) -> tuple[Path | None, bool, str | None]:
    native = media_path.suffix.lower() in NATIVE_VIDEO_EXTS
    windows = sys.platform == "win32"
    if native and not windows:
        return media_path, False, None

    vcodec, acodec = _probe_codecs(media_path)
    video_codecs = WINDOWS_VIDEO_CODECS if windows else WEBKIT_VIDEO_CODECS
    audio_codecs = WINDOWS_AUDIO_CODECS if windows else WEBKIT_AUDIO_CODECS
    if native and (not vcodec or (vcodec in video_codecs and
                                    (not acodec or acodec in audio_codecs))):
        return media_path, False, None

    ffmpeg = _find_tool("ffmpeg")
    if not ffmpeg:
        return None, False, "Se necesita ffmpeg en el PATH para abrir archivos .mkv."

    out_mp4 = tmp_root / f"{media_path.stem}_remux.mp4"
    cmd = [ffmpeg, "-y", "-v", "error", "-i", str(media_path), "-map", "0:v:0?", "-map", "0:a:0?"]

    if vcodec in video_codecs or not vcodec:
        cmd.extend(["-c:v", "copy"])
        if vcodec == "hevc":
            cmd.extend(["-tag:v", "hvc1"])
    else:
        cmd.extend(["-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p"])

    if acodec in audio_codecs or not acodec:
        cmd.extend(["-c:a", "copy"])
    else:
        cmd.extend(["-c:a", "aac", "-b:a", "160k"])

    cmd.extend(["-movflags", "+faststart", str(out_mp4)])
    try:
        subprocess.run(cmd, check=True, timeout=120, capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.SubprocessError as exc:
        return None, False, f"Error de ffmpeg al preparar el video: {exc}"
    return out_mp4, True, None


def _probe_codecs(media_path: Path) -> tuple[str, str]:
    ffprobe = _find_tool("ffprobe")
    if not ffprobe:
        return "", ""
    cmd = [
        ffprobe,
        "-v",
        "quiet",
        "-print_format",
        "json",
        "-show_streams",
        str(media_path),
    ]
    try:
        data = json.loads(subprocess.check_output(cmd, timeout=5, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).decode("utf-8"))
    except (subprocess.SubprocessError, json.JSONDecodeError, OSError):
        return "", ""
    vcodec, acodec = "", ""
    for stream in data.get("streams", []):
        stype = stream.get("codec_type")
        if stype == "video" and not vcodec:
            vcodec = (stream.get("codec_name") or "").lower()
        elif stype == "audio" and not acodec:
            acodec = (stream.get("codec_name") or "").lower()
    return vcodec, acodec


def _load_chapters(media_path: Path) -> tuple[list[dict], str]:
    sidecar = media_path.with_suffix(".cap.txt")
    if sidecar.is_file():
        return _load_sidecar_chapters(sidecar), "cap"
    embedded = _load_embedded_chapters(media_path)
    if embedded:
        return embedded, "embedded"
    return [], "none"


def _load_embedded_chapters(media_path: Path) -> list[dict]:
    ffprobe = _find_tool("ffprobe")
    if not ffprobe:
        return []
    cmd = [
        ffprobe,
        "-v",
        "quiet",
        "-print_format",
        "json",
        "-show_chapters",
        str(media_path),
    ]
    try:
        data = json.loads(subprocess.check_output(cmd, timeout=5, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).decode("utf-8"))
    except (subprocess.SubprocessError, json.JSONDecodeError, OSError):
        return []
    chapters: list[dict] = []
    for idx, item in enumerate(data.get("chapters", []), start=1):
        start = float(item.get("start_time") or 0.0)
        tags = item.get("tags") or {}
        title = (tags.get("title") or "").strip() or f"Capítulo {idx:02d}"
        chapters.append({"index": idx, "seconds": start, "title": title})
    return chapters


def _load_sidecar_chapters(cap_path: Path) -> list[dict]:
    if not cap_path.is_file():
        return []
    chapters: list[dict] = []
    for raw_line in cap_path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        match_hms = CAP_HMS.match(line)
        match_ms = CAP_MS.match(line) if not match_hms else None
        if match_hms:
            h, m, s, title = match_hms.groups()
            secs = int(h) * 3600 + int(m) * 60 + int(s)
        elif match_ms:
            m, s, title = match_ms.groups()
            secs = int(m) * 60 + int(s)
        else:
            continue
        chapters.append(
            {"index": len(chapters) + 1, "seconds": float(secs), "title": title.strip()}
        )
    return chapters


def _write_cap_file(cap_path: Path, chapters: list[dict]) -> None:
    lines = [f"{_format_hms(int(round(ch['seconds'])))} {ch['title']}" for ch in chapters]
    cap_path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")


def _load_subtitles(media_path: Path, tmp_root: Path) -> list[dict]:
    result: list[dict] = []
    for suffix in (".srt", ".srt.txt"):
        sidecar = media_path.with_suffix(suffix)
        if sidecar.is_file():
            vtt_path = tmp_root / f"sidecar_{len(result)}.vtt"
            vtt_path.write_text(_srt_to_vtt(sidecar.read_text(encoding="utf-8", errors="replace")), encoding="utf-8")
            result.append({"id": f"sidecar_{len(result)}", "label": sidecar.name, "vtt_path": vtt_path})

    ffmpeg = _find_tool("ffmpeg")
    ffprobe = _find_tool("ffprobe")
    if not (ffmpeg and ffprobe):
        return result

    cmd = [
        ffprobe,
        "-v",
        "quiet",
        "-print_format",
        "json",
        "-select_streams",
        "s",
        "-show_streams",
        str(media_path),
    ]
    try:
        data = json.loads(subprocess.check_output(cmd, timeout=5, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).decode("utf-8"))
    except (subprocess.SubprocessError, json.JSONDecodeError, OSError):
        return result

    for sub_idx, stream in enumerate(data.get("streams", [])):
        tags = stream.get("tags") or {}
        title = (tags.get("title") or "").strip()
        lang = (tags.get("language") or "").strip()
        label = title or lang or f"Subtítulo {sub_idx + 1}"
        if title and lang and lang.lower() not in title.lower():
            label = f"{title} ({lang})"
        vtt_path = tmp_root / f"emb_{sub_idx}.vtt"
        ext_cmd = [
            ffmpeg,
            "-y",
            "-v",
            "error",
            "-i",
            str(media_path),
            "-map",
            f"0:s:{sub_idx}",
            "-f",
            "webvtt",
            str(vtt_path),
        ]
        try:
            subprocess.run(ext_cmd, check=True, timeout=15, capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            result.append({"id": f"emb_{sub_idx}", "label": label, "vtt_path": vtt_path})
        except subprocess.SubprocessError:
            continue
    return result


def _srt_to_vtt(srt_text: str) -> str:
    cleaned = srt_text.replace("\r\n", "\n").lstrip("\ufeff")
    blocks = re.split(r"\n{2,}", cleaned.strip())
    out = ["WEBVTT", ""]
    for idx, block in enumerate(blocks):
        lines = block.splitlines()
        if not lines:
            continue
        # Skip 1ms CUN metadata cue 1 if present.
        if idx == 0 and any("00:00:00,000 --> 00:00:00,001" in ln for ln in lines):
            continue
        if re.fullmatch(r"\d+", lines[0].strip()) and len(lines) >= 2:
            lines = lines[1:]
        if not lines:
            continue
        lines[0] = re.sub(r"(\d{2}:\d{2}:\d{2}),(\d{3})", r"\1.\2", lines[0])
        out.append("\n".join(lines))
        out.append("")
    return "\n".join(out)


def _format_hms(total_seconds: int) -> str:
    secs = max(0, int(total_seconds))
    h, rem = divmod(secs, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


if __name__ == "__main__":
    main()
