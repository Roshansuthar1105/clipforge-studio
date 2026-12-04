"""
services/subtitle_service.py — Subtitle Styling, ASS Generation & FFmpeg Video Burner
Supports custom font family, colors, outline, text transform (UPPERCASE), and vertical positioning.
"""

from __future__ import annotations

import os
import re
import time
import logging
import threading
import subprocess
from pathlib import Path
from typing import Optional, Any, Dict, List, Callable

from services.transcription_service import normalize_word_timings, synthesize_word_timestamps
from services.ffmpeg_utils import build_video_encoder_args, run_ffmpeg_with_fallback
from services.media_utils import (
    JobPausedError,
    create_safe_temp_ass_path,
    escape_filter_path,
    get_video_duration_cached,
)

logger = logging.getLogger("clipforge.subtitles")

APP_DIR = Path(__file__).resolve().parent.parent
BASE_DIR = Path(os.getenv("DATA_DIR", str(APP_DIR / "data"))).resolve()
CLIPS_DIR = BASE_DIR / "clips"


def hex_to_ass_color(hex_str: str, alpha: int = 0) -> str:
    """Convert standard #RRGGBB or #RGB to ASS &HAABBGGRR& format."""
    hex_str = str(hex_str).strip().lstrip("#")
    if len(hex_str) == 3:
        hex_str = "".join([c * 2 for c in hex_str])
    if len(hex_str) == 6:
        r, g, b = hex_str[0:2], hex_str[2:4], hex_str[4:6]
        return f"&H{alpha:02X}{b}{g}{r}&"
    return f"&H{alpha:02X}FFFFFF&"


def _resolve_text_transform(style: Optional[Dict[str, Any]]) -> str:
    """Resolve text casing transform from explicit text_transform or boolean uppercase flag."""
    if not style:
        return "uppercase"
    explicit = style.get("text_transform")
    if explicit is not None and str(explicit).strip():
        return str(explicit).strip().lower()
    if "uppercase" in style:
        return "uppercase" if bool(style.get("uppercase")) else "none"
    return "uppercase"


def _apply_text_transform(text: str, text_transform: str) -> str:
    """Apply casing transform ('uppercase', 'title', or 'none') cleanly."""
    if not text:
        return ""
    if text_transform == "uppercase":
        return text.upper()
    if text_transform == "title":
        return re.sub(r"[A-Za-z]+('[A-Za-z]+)?", lambda mo: mo.group(0).capitalize(), text)
    return text


def _strip_highlight_token(token: str) -> tuple[str, bool]:
    """Strip inline [bracket] or *asterisk* markup from a token, returning (clean_token, was_marked)."""
    had_bracket = "[" in token and "]" in token
    had_asterisk = token.startswith("*") and token.endswith("*") and len(token) > 2
    cleaned = token.replace("[", "").replace("]", "").replace("*", "").strip()
    return cleaned, (had_bracket or had_asterisk)


def _format_ass_word_line(
    tokens: List[str],
    highlighted_flags: List[bool],
    highlight_color: str,
    primary_color: str,
    pos_tag: str = "",
    active_index: Optional[int] = None,
    highlight_style: str = "pop",
    outline_color: str = "&H00000000&",
    outline_width: float = 3.0,
) -> str:
    """Render tokens with ASS inline color/pop/pill overrides and stable exact anchor positioning."""
    parts: List[str] = []
    for idx, (tok, is_hl) in enumerate(zip(tokens, highlighted_flags)):
        safe_tok = tok.replace("{", "").replace("}", "")
        if not is_hl:
            parts.append(safe_tok)
            continue
        is_spoken = active_index is not None and idx == active_index
        if highlight_style == "pop" and is_spoken:
            parts.append(
                f"{{\\c{highlight_color}\\fscx108\\fscy108\\t(0,90,\\fscx100\\fscy100)}}"
                f"{safe_tok}{{\\c{primary_color}\\fscx100\\fscy100}}"
            )
        elif highlight_style == "pill" and is_spoken:
            pill_bord = round(max(4.0, outline_width + 3.0), 2)
            orig_bord = round(outline_width, 2)
            parts.append(
                f"{{\\c{highlight_color}\\3c&H00000000&\\bord{pill_bord}}}"
                f"{safe_tok}{{\\c{primary_color}\\3c{outline_color}\\bord{orig_bord}}}"
            )
        else:
            parts.append(f"{{\\c{highlight_color}}}{safe_tok}{{\\c{primary_color}}}")

    body = " ".join(parts).replace("\n", " ").replace("\\N", " ")
    return f"{pos_tag}{body}" if pos_tag else body


def _extract_cue_words(
    cue: Dict[str, Any],
    text_transform: str,
) -> tuple[List[str], List[Dict[str, Any]], List[bool]]:
    """
    Build synchronized (transformed_tokens, monotonic word_timings, manual_highlight_flags) for a cue.
    Preserves manual per-word highlights, cue-level highlights, [bracket]/*asterisk* markup,
    and edited cue.text changes even when word counts match stale cue.words entries.
    """
    cue_start = float(cue.get("start", 0.0))
    cue_end = max(cue_start + 0.08, float(cue.get("end", cue_start + 1.0)))
    raw_text = str(cue.get("text", "")).strip()
    raw_tokens = [t for t in raw_text.split() if t]

    clean_tokens: List[str] = []
    markup_flags: List[bool] = []
    for tok in raw_tokens:
        cleaned, marked = _strip_highlight_token(tok)
        if cleaned:
            clean_tokens.append(cleaned)
            markup_flags.append(marked)

    if not clean_tokens:
        return [], [], []

    clean_sentence = " ".join(clean_tokens)
    existing_words = cue.get("words") or []
    if len(existing_words) == len(clean_tokens):
        words = normalize_word_timings(existing_words, min_start=cue_start, max_end=cue_end)
    else:
        words = synthesize_word_timestamps(
            clean_sentence, cue_start, cue_end, existing_words=existing_words
        )

    cue_highlighted = bool(cue.get("highlighted") or cue.get("is_highlighted"))
    hl_words_set = {str(w).strip().lower() for w in (cue.get("highlight_words") or []) if w}

    transformed_tokens: List[str] = []
    manual_flags: List[bool] = []
    for idx, tok in enumerate(clean_tokens):
        word_entry = words[idx] if idx < len(words) else {}
        word_flag = bool(word_entry.get("is_highlighted"))
        is_manual = (
            cue_highlighted
            or word_flag
            or markup_flags[idx]
            or (tok.lower() in hl_words_set)
        )
        transformed_tokens.append(_apply_text_transform(tok, text_transform))
        manual_flags.append(is_manual)

    return transformed_tokens, words, manual_flags


def process_highlight_markup(
    text: str,
    highlight_color_ass: str,
    primary_color_ass: str,
    text_transform: str = "none",
    highlight_words: Optional[List[str]] = None,
    cue_highlighted: bool = False,
) -> str:
    """
    Process subtitle text for highlighting:
    - If cue_highlighted is True, wraps the entire text in highlight_color.
    - Replaces [word] or *word* markup with ASS inline color tags.
    - Highlights specific words in highlight_words list.
    - Applies text_transform (uppercase / title / none).
    """
    if not text:
        return ""

    text = _apply_text_transform(text, text_transform)

    if cue_highlighted:
        clean = text.replace("[", "").replace("]", "").replace("*", "")
        return f"{{\\c{highlight_color_ass}}}{clean}{{\\c{primary_color_ass}}}"

    # Handle highlight_words if provided
    if highlight_words:
        for hw in highlight_words:
            if not hw:
                continue
            hw_target = hw.upper() if text_transform == "uppercase" else hw
            pattern = re.compile(rf"\b({re.escape(hw_target)})\b", re.IGNORECASE)
            text = pattern.sub(f"[{hw_target}]", text)

    # Process bracket markup [highlighted text] and asterisk markup *highlighted text*
    def _rep_bracket(match):
        inner = match.group(1).strip()
        return f"{{\\c{highlight_color_ass}}}{inner}{{\\c{primary_color_ass}}}"

    text = re.sub(r"\[([^\]]+)\]", _rep_bracket, text)
    text = re.sub(r"\*([^\*]+)\*", _rep_bracket, text)

    return text


def format_ass_timestamp(seconds: float) -> str:
    """Format seconds to ASS timestamp format: H:MM:SS.cs (centiseconds)."""
    if seconds < 0:
        seconds = 0.0
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    centis = int(round((seconds - int(seconds)) * 100))
    if centis >= 100:
        centis = 99
    return f"{hours}:{minutes:02d}:{secs:02d}.{centis:02d}"


def format_srt_timestamp(seconds: float) -> str:
    """Format seconds to SRT timestamp format: HH:MM:SS,mmm."""
    if seconds < 0:
        seconds = 0.0
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int(round((seconds - int(seconds)) * 1000))
    if millis >= 1000:
        millis = 999
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def _resolve_ass_anchor_and_pos(
    style: Dict[str, Any],
    video_width: int,
    video_height: int,
) -> tuple[int, str]:
    """Compute ASS middle alignment code and exact {\\anX\\pos(x,y)} tag matching CSS top-% center."""
    pos_preset = style.get("position_preset", "safe")
    align_h = str(style.get("align_h", "center")).lower()
    raw_pct = style.get("position_percent")

    if raw_pct is not None:
        try:
            pct = float(raw_pct)
        except Exception:
            pct = 79.0
    elif pos_preset == "top":
        pct = 20.0
    elif pos_preset == "middle":
        pct = 50.0
    elif pos_preset == "bottom":
        pct = 88.0
    else:
        pct = 79.0

    pct = max(8.0, min(92.0, pct))
    y_px = int(round(video_height * (pct / 100.0)))

    if align_h == "left":
        align_code = 4
        x_px = 60
    elif align_h == "right":
        align_code = 6
        x_px = video_width - 60
    else:
        align_code = 5
        x_px = video_width // 2

    return align_code, f"{{\\an{align_code}\\pos({x_px},{y_px})}}"


def _generate_ass_header(
    style: Optional[Dict[str, Any]] = None,
    video_width: int = 1080,
    video_height: int = 1920
) -> tuple[str, str, str, str, str, str, float]:
    """Generate ASS header and return primary/highlight/outline colors, transform, pos_tag, outline_width."""
    style = style or {}
    font_name = style.get("font_name") or style.get("font_family") or "Verdana"
    font_size = int(style.get("font_size", 64))
    primary_color = hex_to_ass_color(style.get("primary_color") or style.get("text_color") or "#FFFFFF")
    highlight_color = hex_to_ass_color(style.get("highlight_color") or "#4B9FF5")
    outline_color = hex_to_ass_color(style.get("outline_color") or "#000000")
    outline_width = float(style.get("outline_width", 0.0))
    shadow_depth = float(style.get("shadow_depth", 1.5))
    text_transform = _resolve_text_transform(style)
    box_style = style.get("box_style", "none")  # none, box, pill, banner
    box_opacity = float(style.get("box_opacity", 0.65))

    # Border style: 1 = outline + drop shadow, 3 = opaque box
    border_style = 3 if box_style in ("box", "pill", "banner") else 1
    box_alpha = int(round(max(0.0, min(1.0, 1.0 - box_opacity)) * 255))
    back_color = hex_to_ass_color(style.get("box_color", "#000000"), alpha=box_alpha)

    alignment, pos_tag = _resolve_ass_anchor_and_pos(style, video_width, video_height)
    margin_v = 0

    ass_header = f"""[Script Info]
Title: ClipForge Subtitles
ScriptType: v4.00+
WrapStyle: 0
ScaledBorderAndShadow: yes
PlayResX: {video_width}
PlayResY: {video_height}

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font_name},{font_size},{primary_color},&H000000FF&,{outline_color},{back_color},-1,0,0,0,100,100,1,0,{border_style},{outline_width},{shadow_depth},{alignment},60,60,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    return ass_header, primary_color, highlight_color, text_transform, pos_tag, outline_color, outline_width


def build_overlay_styles_and_events(
    overlays: Optional[List[Dict[str, Any]]],
    video_width: int = 1080,
    video_height: int = 1920
) -> tuple[List[str], List[str]]:
    """
    Generate ASS style declarations and dialogue events for custom text overlays.
    Returns (style_lines, dialogue_event_lines).
    """
    if not overlays:
        return [], []

    styles: List[str] = []
    events: List[str] = []

    for idx, ov in enumerate(overlays, start=1):
        raw_text = str(ov.get("text") or "").strip()
        if not raw_text:
            continue

        style_name = f"TextOverlay_{idx}"
        font_name = ov.get("font_family") or ov.get("font_name") or "Outfit"
        font_size = int(ov.get("font_size", 64))
        text_color = hex_to_ass_color(ov.get("text_color", "#FFFFFF"))
        outline_color = hex_to_ass_color(ov.get("outline_color", "#000000"))
        outline_width = float(ov.get("outline_width", 0.0))
        box_style = ov.get("box_style", "none")
        box_opacity = float(ov.get("box_opacity", 0.65))
        box_alpha = int(round(max(0.0, min(1.0, 1.0 - box_opacity)) * 255))
        back_color = hex_to_ass_color(ov.get("box_color", "#000000"), alpha=box_alpha)
        border_style = 3 if box_style in ("box", "banner") else 1

        pos_pct = float(ov.get("position_y_pct", 16))
        align_h = str(ov.get("alignment", "center")).lower()

        if pos_pct <= 45:
            base_align = 8
            margin_v = int(video_height * (pos_pct / 100.0))
        elif pos_pct >= 65:
            base_align = 2
            margin_v = int(video_height * (1.0 - (pos_pct / 100.0)))
        else:
            base_align = 5
            margin_v = 0

        if align_h == "left":
            align_code = base_align - 1
        elif align_h == "right":
            align_code = base_align + 1
        else:
            align_code = base_align

        # Style definition
        styles.append(
            f"Style: {style_name},{font_name},{font_size},{text_color},&H000000FF&,{outline_color},{back_color},-1,0,0,0,100,100,1,0,{border_style},{outline_width},0,{align_code},60,60,{margin_v},1"
        )

        # Timing
        apply_to_whole = bool(ov.get("apply_to_whole", False))
        start_sec = 0.0 if apply_to_whole else max(0.0, float(ov.get("start_time", 0.0)))
        end_sec = 99999.0 if apply_to_whole else max(start_sec + 0.1, float(ov.get("end_time", 99999.0)))

        # Text transform
        text_transform = ov.get("text_transform", "none")
        if text_transform == "uppercase":
            disp_text = raw_text.upper()
        else:
            disp_text = raw_text

        disp_text = disp_text.replace("\n", "\\N")
        events.append(
            f"Dialogue: 2,{format_ass_timestamp(start_sec)},{format_ass_timestamp(end_sec)},{style_name},,0,0,0,,{disp_text}"
        )

    return styles, events


def build_active_word_ass_content(
    cues: List[Dict[str, Any]],
    style: Optional[Dict[str, Any]] = None,
    video_width: int = 1080,
    video_height: int = 1920,
    overlays: Optional[List[Dict[str, Any]]] = None
) -> str:
    """
    Generate Advanced SubStation Alpha (.ass) subtitle file content with strictly monotonic,
    non-overlapping micro-dialogue events for voice-synced word-by-word illumination.
    - Guarantees libass never vertically double-stacks overlapping dialogue lines.
    - Honors exact Y% placement, manual word highlights, and color/pop/pill highlight styles.
    """
    style = style or {}
    highlight_style = str(style.get("highlight_style") or "pop").lower()
    if highlight_style not in ("color", "pop", "pill"):
        highlight_style = "pop"

    (
        ass_header,
        primary_color,
        highlight_color,
        text_transform,
        pos_tag,
        outline_color,
        outline_width,
    ) = _generate_ass_header(style, video_width, video_height)

    extra_styles, extra_events = build_overlay_styles_and_events(overlays, video_width, video_height)
    if extra_styles:
        parts = ass_header.split("[Events]")
        ass_header = parts[0] + "\n".join(extra_styles) + "\n\n[Events]" + parts[1]

    events: List[str] = []
    last_event_end = 0.0
    num_cues = len(cues)

    for cue_idx, cue in enumerate(cues):
        cue_start = max(last_event_end, float(cue.get("start", 0.0)))
        next_cue_start = float(cues[cue_idx + 1].get("start", 99999.0)) if cue_idx + 1 < num_cues else 99999.0
        raw_cue_end = float(cue.get("end", 0.0))
        cue_end = min(raw_cue_end, next_cue_start) if next_cue_start > cue_start + 0.05 else raw_cue_end
        if cue_end <= cue_start + 0.02:
            continue

        transformed_tokens, words, manual_flags = _extract_cue_words(cue, text_transform)
        if not transformed_tokens or not words:
            continue

        num_words = len(transformed_tokens)
        first_word_start = min(cue_end, max(cue_start, float(words[0].get("start", cue_start))))

        # 1. Silence gap before the first word: render line preserving manual highlights
        if cue_start + 0.05 < first_word_start:
            gap_start = round(max(last_event_end, cue_start), 2)
            gap_end = round(min(cue_end, first_word_start), 2)
            if gap_end > gap_start:
                base_line = _format_ass_word_line(
                    transformed_tokens,
                    manual_flags,
                    highlight_color,
                    primary_color,
                    pos_tag=pos_tag,
                    highlight_style=highlight_style,
                    outline_color=outline_color,
                    outline_width=outline_width,
                )
                events.append(
                    f"Dialogue: 0,{format_ass_timestamp(gap_start)},{format_ass_timestamp(gap_end)},Default,,0,0,0,,{base_line}"
                )
                last_event_end = gap_end

        # 2. Emit strictly non-overlapping micro-events for each spoken word
        for i in range(num_words):
            w_cur = words[i]
            w_start = float(w_cur.get("start", cue_start))
            w_end = float(w_cur.get("end", cue_end))

            ev_start = round(max(last_event_end, cue_start, w_start), 2)
            if i + 1 < num_words:
                next_start = float(words[i + 1].get("start", w_end))
                target_end = max(ev_start + 0.05, next_start)
                ev_end = round(min(cue_end, target_end), 2)
            else:
                ev_end = round(min(cue_end, max(ev_start + 0.05, cue_end, w_end)), 2)

            if ev_end <= ev_start:
                continue

            active_flags = [manual_flags[j] or (j == i) for j in range(num_words)]
            line_str = _format_ass_word_line(
                transformed_tokens,
                active_flags,
                highlight_color,
                primary_color,
                pos_tag=pos_tag,
                active_index=i,
                highlight_style=highlight_style,
                outline_color=outline_color,
                outline_width=outline_width,
            )
            events.append(
                f"Dialogue: 0,{format_ass_timestamp(ev_start)},{format_ass_timestamp(ev_end)},Default,,0,0,0,,{line_str}"
            )
            last_event_end = ev_end

    if extra_events:
        events.extend(extra_events)

    return ass_header + "\n".join(events) + "\n"


def build_ass_content(
    cues: List[Dict[str, Any]],
    style: Optional[Dict[str, Any]] = None,
    video_width: int = 1080,
    video_height: int = 1920,
    overlays: Optional[List[Dict[str, Any]]] = None
) -> str:
    """
    Generate Advanced SubStation Alpha (.ass) subtitle file content
    with full custom styling. Supports active word micro-events, static line highlighting,
    or plain subtitles based on style['highlight_mode'], and custom text overlays.
    """
    style = style or {}
    highlight_mode = style.get("highlight_mode", "active_word")

    if highlight_mode in ("active_word", "voice_synced"):
        return build_active_word_ass_content(
            cues, style=style, video_width=video_width, video_height=video_height, overlays=overlays
        )

    # Standard static or plain ASS generation (strictly non-overlapping)
    (
        ass_header,
        primary_color,
        highlight_color,
        text_transform,
        pos_tag,
        outline_color,
        outline_width,
    ) = _generate_ass_header(style, video_width, video_height)
    highlight_style = str(style.get("highlight_style") or "color").lower()

    extra_styles, extra_events = build_overlay_styles_and_events(overlays, video_width, video_height)
    if extra_styles:
        parts = ass_header.split("[Events]")
        ass_header = parts[0] + "\n".join(extra_styles) + "\n\n[Events]" + parts[1]

    events = []
    last_end = 0.0
    for idx, cue in enumerate(cues):
        raw_start = float(cue.get("start", 0.0))
        next_start = float(cues[idx + 1].get("start", 99999.0)) if idx + 1 < len(cues) else 99999.0
        st = round(max(last_end, raw_start), 2)
        en = round(min(float(cue.get("end", 0.0)), next_start) if next_start > st + 0.02 else float(cue.get("end", 0.0)), 2)
        if en <= st:
            continue
        start_str = format_ass_timestamp(st)
        end_str = format_ass_timestamp(en)
        last_end = en

        raw_text = str(cue.get("text", "")).strip()
        if highlight_mode == "disabled":
            clean_text = raw_text.replace("[", "").replace("]", "").replace("*", "")
            clean_text = f"{pos_tag}{_apply_text_transform(clean_text, text_transform)}"
        else:
            transformed_tokens, _, manual_flags = _extract_cue_words(cue, text_transform)
            if transformed_tokens and any(manual_flags):
                clean_text = _format_ass_word_line(
                    transformed_tokens,
                    manual_flags,
                    highlight_color,
                    primary_color,
                    pos_tag=pos_tag,
                    highlight_style=highlight_style,
                    outline_color=outline_color,
                    outline_width=outline_width,
                )
            else:
                markup_line = process_highlight_markup(
                    raw_text,
                    highlight_color_ass=highlight_color,
                    primary_color_ass=primary_color,
                    text_transform=text_transform,
                    highlight_words=cue.get("highlight_words"),
                    cue_highlighted=bool(cue.get("highlighted") or cue.get("is_highlighted")),
                )
                clean_text = f"{pos_tag}{markup_line}"

        clean_text = clean_text.replace("\n", " ").replace("\\N", " ")
        events.append(f"Dialogue: 0,{start_str},{end_str},Default,,0,0,0,,{clean_text}")

    if extra_events:
        events.extend(extra_events)

    return ass_header + "\n".join(events) + "\n"


def build_srt_content(cues: List[Dict[str, Any]], text_transform: str = "none") -> str:
    """Generate standard SRT subtitle text, stripping inline markup for plain SRT."""
    lines = []
    for idx, cue in enumerate(cues, start=1):
        start = format_srt_timestamp(float(cue.get("start", 0.0)))
        end = format_srt_timestamp(float(cue.get("end", 0.0)))
        text = str(cue.get("text", "")).strip()
        # Clean highlight markup brackets for plain SRT
        text = re.sub(r"\[([^\]]+)\]", r"\1", text)
        text = re.sub(r"\*([^\*]+)\*", r"\1", text)
        if text_transform == "uppercase":
            text = text.upper()
        elif text_transform == "title":
            text = text.title()
        lines.append(f"{idx}\n{start} --> {end}\n{text}\n")
    return "\n".join(lines)


def probe_video_duration(video_path: Path) -> float:
    """Get video duration in seconds using cached ffprobe."""
    return get_video_duration_cached(video_path)


def burn_subtitles_to_clip(
    input_video: Path,
    output_video: Path,
    cues: List[Dict[str, Any]],
    style: Optional[Dict[str, Any]] = None,
    overlays: Optional[List[Dict[str, Any]]] = None,
    progress_callback: Optional[Callable[[float, float], None]] = None,
    cancel_event: Optional[threading.Event] = None,
    pause_event: Optional[threading.Event] = None,
) -> Path:
    """
    Burn custom styled ASS subtitles and text overlays into video using FFmpeg.
    Supports real-time frame/second progress callbacks, pause, and cooperative cancellation.
    """
    if not input_video.exists():
        raise FileNotFoundError(f"Input video not found: {input_video}")
    if cancel_event and cancel_event.is_set():
        raise RuntimeError("Job cancelled by user")
    if pause_event and pause_event.is_set():
        raise JobPausedError("Job paused by user")

    total_duration = probe_video_duration(input_video)

    ass_path = create_safe_temp_ass_path()
    try:
        ass_content = build_ass_content(cues, style=style, overlays=overlays)
        with open(ass_path, "w", encoding="utf-8") as f:
            f.write(ass_content)

        escaped_ass = escape_filter_path(ass_path)

        def _build_burn_cmd(encoder: str) -> list[str]:
            return [
                "ffmpeg", "-y",
                "-hide_banner",
                "-nostats",
                "-loglevel", "error",
                "-threads", "0",
                "-progress", "pipe:1",
                "-i", str(input_video),
                "-vf", f"ass='{escaped_ass}'",
                *build_video_encoder_args(encoder, crf=21, preset="veryfast"),
                "-c:a", "copy",
                "-movflags", "+faststart",
                str(output_video),
            ]

        logger.info("Burning subtitles into %s...", output_video.name)
        run_ffmpeg_with_fallback(
            _build_burn_cmd,
            total_duration=total_duration,
            progress_callback=progress_callback,
            cancel_event=cancel_event,
            pause_event=pause_event,
        )
        return output_video
    except Exception:
        if output_video.exists():
            output_video.unlink(missing_ok=True)
        raise

    finally:
        if ass_path.exists():
            try:
                ass_path.unlink(missing_ok=True)
            except Exception:
                pass

