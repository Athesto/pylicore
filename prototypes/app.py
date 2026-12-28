"""ffpympeg — Reproductor de estudio en 1 ventana (pywebview + HTML5 <video> + FFmpeg)."""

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
import threading
import urllib.parse
from pathlib import Path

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


def main() -> None:
    import webview

    initial_file = Path(sys.argv[1]).expanduser().resolve() if len(sys.argv) > 1 else None
    bridge = FfpympegApp(webview)
    html_url = bridge.start_server()

    window = webview.create_window(
        "ffpympeg — Study Player (Demo)",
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
    webview.start()


class _ReusableThreadingServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


class FfpympegApp:
    """Backend local: sirve video con HTTP Range, subtítulos WebVTT y capítulos .cap.txt."""

    def __init__(self, webview_mod) -> None:
        self._webview = webview_mod
        self._window = None
        self._base_dir = Path(__file__).resolve().parent
        self._tmp_dir = tempfile.TemporaryDirectory(prefix="ffpympeg_")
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
                        (app_ref._base_dir / "index.html").read_bytes(),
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
                    match = RANGE_RE.match(range_hdr.strip())
                    if match:
                        raw_start, raw_end = match.groups()
                        if raw_start:
                            start = int(raw_start)
                        if raw_end:
                            end = int(raw_end)
                        elif raw_start:
                            end = file_size - 1
                        else:
                            suffix = int(raw_end) if raw_end else file_size
                            start = max(0, file_size - suffix)
                        if start >= file_size or end < start:
                            self.send_response(416)
                            self.send_header("Content-Range", f"bytes */{file_size}")
                            self.end_headers()
                            return
                        end = min(end, file_size - 1)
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
            self._chapter_source = "cap" if remaining else "none"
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


def _prepare_playable_media(
    media_path: Path, tmp_root: Path
) -> tuple[Path | None, bool, str | None]:
    if media_path.suffix.lower() in NATIVE_VIDEO_EXTS:
        return media_path, False, None

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return None, False, "Se necesita ffmpeg en el PATH para abrir archivos .mkv."

    vcodec, acodec = _probe_codecs(media_path)
    out_mp4 = tmp_root / f"{media_path.stem}_remux.mp4"
    cmd = [ffmpeg, "-y", "-v", "error", "-i", str(media_path), "-map", "0:v:0?", "-map", "0:a:0?"]

    if vcodec in WEBKIT_VIDEO_CODECS or not vcodec:
        cmd.extend(["-c:v", "copy"])
        if vcodec == "hevc":
            cmd.extend(["-tag:v", "hvc1"])
    else:
        cmd.extend(["-c:v", "libx264", "-preset", "veryfast", "-crf", "22"])

    if acodec in WEBKIT_AUDIO_CODECS or not acodec:
        cmd.extend(["-c:a", "copy"])
    else:
        cmd.extend(["-c:a", "aac", "-b:a", "160k"])

    cmd.extend(["-movflags", "+faststart", str(out_mp4)])
    try:
        subprocess.run(cmd, check=True, timeout=120)
    except subprocess.SubprocessError as exc:
        return None, False, f"Error de ffmpeg al preparar MKV: {exc}"
    return out_mp4, True, None


def _probe_codecs(media_path: Path) -> tuple[str, str]:
    ffprobe = shutil.which("ffprobe")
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
        data = json.loads(subprocess.check_output(cmd, timeout=5).decode("utf-8"))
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
    sidecar = _load_sidecar_chapters(media_path.with_suffix(".cap.txt"))
    if sidecar:
        return sidecar, "cap"
    embedded = _load_embedded_chapters(media_path)
    if embedded:
        return embedded, "embedded"
    return [], "none"


def _load_embedded_chapters(media_path: Path) -> list[dict]:
    ffprobe = shutil.which("ffprobe")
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
        data = json.loads(subprocess.check_output(cmd, timeout=5).decode("utf-8"))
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

    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe")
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
        data = json.loads(subprocess.check_output(cmd, timeout=5).decode("utf-8"))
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
            subprocess.run(ext_cmd, check=True, timeout=15)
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
