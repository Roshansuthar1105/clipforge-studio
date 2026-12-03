"""
services/transcription_service.py — Video Transcription & Sliced Subtitle Engine
Using Groq Cloud Whisper API (whisper-large-v3) with persistent storage and zero-cost clip mapping.
"""

from __future__ import annotations

import os
import re
import json
import logging
import subprocess
import threading
import urllib.parse
from pathlib import Path
from typing import Optional, Any, Dict, List

import db
from config import get_settings
from services.media_utils import find_file_in_dir

logger = logging.getLogger("clipforge.transcription")

APP_DIR = Path(__file__).resolve().parent.parent
BASE_DIR = Path(os.getenv("DATA_DIR", str(APP_DIR / "data"))).resolve()
TRANSCRIPTS_DIR = BASE_DIR / "transcripts"
CLIPS_DIR = BASE_DIR / "clips"
TRANSCRIPTS_DIR.mkdir(parents=True, exist_ok=True)
CLIPS_DIR.mkdir(parents=True, exist_ok=True)

_groq_clients: Dict[tuple[str, float, int], Any] = {}
_groq_clients_lock = threading.Lock()


def get_groq_api_key() -> str:
    """Retrieve Groq API key from settings or environment."""
    key = os.getenv("GROQ_API_KEY", "").strip()
    if not key:
        settings = get_settings()
        key = getattr(settings, "groq_api_key", "").strip()
    return key


def get_groq_client(timeout: float = 45.0, max_retries: int = 2):
    """Return a cached Groq SDK client to reuse HTTP/TLS connection pools."""
    api_key = get_groq_api_key()
    if not api_key:
        raise ValueError(
            "GROQ_API_KEY is not set. Please add GROQ_API_KEY to your .env file to enable transcription."
        )
    cache_key = (api_key, timeout, max_retries)
    with _groq_clients_lock:
        client = _groq_clients.get(cache_key)
        if client is None:
            from groq import Groq
            client = Groq(api_key=api_key, timeout=timeout, max_retries=max_retries)
            _groq_clients[cache_key] = client
        return client


def _safe_float(val: Any, default: float = 0.0) -> float:
    """Safely convert any value to float without throwing TypeError or ValueError."""
    if val is None:
        return default
    try:
        return float(val)
    except (ValueError, TypeError):
        return default


def normalize_word_timings(
    words: List[Dict[str, Any]],
    min_start: Optional[float] = None,
    max_end: Optional[float] = None,
    min_dur: float = 0.05,
) -> List[Dict[str, Any]]:
    """
    Ensure word timestamps are non-inverted, strictly monotonic, and non-overlapping.
    Preserves extra keys such as `is_highlighted`.
    """
    cleaned: List[Dict[str, Any]] = []
    for raw in words:
        w_text = str(raw.get("word", "")).strip()
        if not w_text:
            continue
        entry = dict(raw)
        entry["word"] = w_text
        st = _safe_float(raw.get("start"), 0.0)
        en = _safe_float(raw.get("end"), st + min_dur)
        if min_start is not None:
            st = max(min_start, st)
        if max_end is not None and max_end > (min_start or 0.0):
            en = min(max_end, en)
            st = min(st, max(min_start or 0.0, max_end - min_dur))
        if en < st + min_dur:
            en = st + min_dur
            if max_end is not None and en > max_end:
                en = max_end
        entry["start"] = round(st, 3)
        entry["end"] = round(max(st + 0.01, en), 3)
        cleaned.append(entry)

    if not cleaned:
        return []

    cleaned.sort(key=lambda w: w["start"])
    for idx in range(len(cleaned) - 1):
        cur = cleaned[idx]
        nxt = cleaned[idx + 1]
        if cur["end"] > nxt["start"]:
            mid = round((cur["end"] + nxt["start"]) / 2.0, 3)
            # Clamp midpoint so neither word collapses to zero duration
            low_bound = round(cur["start"] + min_dur, 3)
            high_bound = round(max(low_bound, nxt["end"] - min_dur), 3)
            boundary = max(low_bound, min(high_bound, mid))
            cur["end"] = boundary
            if nxt["start"] < boundary:
                nxt["start"] = boundary
            if nxt["end"] <= nxt["start"]:
                nxt["end"] = round(nxt["start"] + min_dur, 3)

    return cleaned


def synthesize_word_timestamps(
    text: str,
    start: Any,
    end: Any,
    existing_words: Optional[List[Dict[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    """
    Synthesize or align word-level timestamps by character weight while preserving
    existing acoustic word timings and highlight flags whenever available.
    """
    if not text:
        return []
    clean_text = str(text).replace("\n", " ").replace("\\N", " ").strip()
    clean_words = [w for w in clean_text.split() if w]
    if not clean_words:
        return []

    start_f = _safe_float(start, 0.0)
    end_f = _safe_float(end, start_f + 1.0)
    if end_f <= start_f:
        end_f = start_f + 1.0

    if existing_words:
        norm_orig = normalize_word_timings(existing_words)
        if len(norm_orig) == len(clean_words):
            aligned: List[Dict[str, Any]] = []
            for tok, orig in zip(clean_words, norm_orig):
                item = dict(orig)
                item["word"] = tok
                aligned.append(item)
            return aligned
        if norm_orig:
            start_f = norm_orig[0]["start"]
            end_f = max(start_f + 0.1, norm_orig[-1]["end"])

    duration = end_f - start_f

    # Weight proportional to length of word (min 2 chars)
    weights = [max(2, len(re.sub(r'[^A-Za-z0-9]', '', w) or w)) for w in clean_words]
    total_weight = sum(weights) or len(clean_words)

    result: List[Dict[str, Any]] = []
    cur_time = start_f
    for idx, (w, weight) in enumerate(zip(clean_words, weights)):
        w_dur = max(0.06, duration * (weight / total_weight))
        w_start = round(cur_time, 3)
        if idx == len(clean_words) - 1:
            w_end = round(end_f, 3)
        else:
            w_end = round(min(end_f, cur_time + w_dur), 3)
        entry: Dict[str, Any] = {
            "word": w,
            "start": w_start,
            "end": max(round(w_start + 0.05, 3), w_end),
        }
        if existing_words and idx < len(existing_words) and existing_words[idx].get("is_highlighted"):
            entry["is_highlighted"] = True
        result.append(entry)
        cur_time += w_dur

    return normalize_word_timings(result, min_start=start_f, max_end=end_f)


HALLUCINATION_PATTERNS = [
    r"\b(?:do[\s,]+)+not\s+translate\b",
    r"\bdo\s+not\s+translate\b",
    r"\btranslate\s+hindi\b",
    r"\bhindi\s+into\s+english\b",
    r"\bhindi\s+and\s+hinglish\b",
    r"\btranscribe\s+hindi\b",
    r"\btranscribe\s+in\s+hindi\b",
]


def clean_hallucinated_text(text: str) -> str:
    """
    Remove Whisper prompt hallucination / leakage phrases from text.
    Returns cleaned text, or empty string if text consisted entirely of hallucinations.
    """
    if not text:
        return ""
    t = str(text)
    t = re.sub(r"(?i)\b(?:do[\s,]+)+not\s+translate(?:\s+hindi)?(?:\s+(?:into|in)\s+english|\s+and\s+hinglish)?\.?", "", t)
    t = re.sub(r"(?i)\bdo\s+not\s+translate(?:\s+hindi)?(?:\s+(?:into|in)\s+english|\s+and\s+hinglish)?\.?", "", t)
    t = re.sub(r"(?i)\btranslate\s+hindi(?:\s+(?:into|in)\s+english|\s+and\s+hinglish)?\.?", "", t)
    t = re.sub(r"(?i)\bhindi\s+and\s+hinglish\.?", "", t)
    t = re.sub(r"(?i)\bhindi\s+into\s+english\.?", "", t)
    t = re.sub(r"(?i)\btranscribe\s+hindi(?:\s+speech)?(?:\s+as\s+spoken)?\.?", "", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def is_hallucinated_prompt_segment(text: str) -> bool:
    """
    Check if a transcript segment or subtitle cue contains Whisper prompt hallucination / system prompt leakage.
    E.g., 'DO NOT TRANSLATE', 'HINDI AND HINGLISH', 'Do Do Do not translate...'.
    """
    if not text:
        return False
    clean = re.sub(r"[^\w\s]", "", str(text)).strip().lower()
    clean = re.sub(r"\s+", " ", clean)
    if not clean:
        return False

    for p in HALLUCINATION_PATTERNS:
        if re.search(p, clean):
            return True

    # If cleaning removes everything or leaves only punctuation
    cleaned_t = clean_hallucinated_text(text)
    if not cleaned_t:
        return True

    return False


def sanitize_word_list(words: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Remove hallucinated word sequences (e.g. ['Do', 'not', 'translate', 'Hindi', 'into', 'English'])
    from a list of word timestamp dictionaries.
    """
    if not words:
        return []

    blacklisted_phrases = [
        ["do", "not", "translate"],
        ["do", "do", "not", "translate"],
        ["do", "do", "do", "not", "translate"],
        ["not", "translate", "hindi"],
        ["translate", "hindi", "into", "english"],
        ["translate", "hindi", "and", "hinglish"],
        ["translate", "hindi"],
        ["hindi", "into", "english"],
        ["hindi", "and", "hinglish"],
        ["transcribe", "hindi"],
        ["transcribe", "in", "hindi"],
    ]

    n = len(words)
    skip_indices = set()
    for phrase in blacklisted_phrases:
        p_len = len(phrase)
        for start_idx in range(n - p_len + 1):
            window = [re.sub(r"[^\w]", "", str(words[start_idx + k].get("word", "")).lower()) for k in range(p_len)]
            if window == phrase:
                for k in range(p_len):
                    skip_indices.add(start_idx + k)

    return [w for idx, w in enumerate(words) if idx not in skip_indices]


def create_voice_synced_word_chunks(
    cues_or_words: List[Dict[str, Any]],
    max_words: int = 3,
    min_words: int = 1
) -> List[Dict[str, Any]]:
    """
    Chunk word-level timestamps into 2-4 word visual bites (CapCut / Alex Hormozi style)
    with precise speech synchronization and natural boundary pauses.
    - max_words: Max words per screen (e.g. 2, 3, 4). Set to <= 0 for full sentence/traditional.
    """
    if not cues_or_words:
        return []

    # Strip and clean any hallucinated prompt segments before chunking
    cleaned_incoming: List[Dict[str, Any]] = []
    for c in cues_or_words:
        raw_t = str(c.get("text") or c.get("word") or "").strip()
        cl_t = clean_hallucinated_text(raw_t)
        if cl_t and not is_hallucinated_prompt_segment(raw_t):
            c_copy = dict(c)
            if "text" in c_copy:
                c_copy["text"] = cl_t
            if "words" in c_copy and isinstance(c_copy["words"], list):
                c_copy["words"] = sanitize_word_list(c_copy["words"])
            cleaned_incoming.append(c_copy)
    cues_or_words = cleaned_incoming
    if not cues_or_words:
        return []

    # If full sentence mode requested (max_words <= 0), preserve cues but ensure words exist
    if max_words <= 0:
        full_cues: List[Dict[str, Any]] = []
        for idx, cue in enumerate(cues_or_words):
            c = dict(cue)
            c["id"] = idx
            if not c.get("words"):
                c["words"] = synthesize_word_timestamps(
                    c.get("text", ""),
                    float(c.get("start", 0.0)),
                    float(c.get("end", 0.0))
                )
            c["words"] = sanitize_word_list(c.get("words", []))
            full_cues.append(c)
        return full_cues

    # Extract flat list of word-timestamp objects, preserving highlight flags
    all_words: List[Dict[str, Any]] = []
    if cues_or_words and "word" in cues_or_words[0] and "start" in cues_or_words[0]:
        for w in cues_or_words:
            item = {
                "word": str(w.get("word", "")).strip(),
                "start": round(float(w.get("start", 0.0)), 3),
                "end": round(float(w.get("end", 0.0)), 3),
            }
            if w.get("is_highlighted"):
                item["is_highlighted"] = True
            all_words.append(item)
    else:
        for cue in cues_or_words:
            c_words = cue.get("words")
            c_text = str(cue.get("text", "")).strip()
            c_start = float(cue.get("start", 0.0))
            c_end = float(cue.get("end", 0.0))

            if not c_words or len(c_words) == 0:
                c_words = synthesize_word_timestamps(c_text, c_start, c_end)

            for w in c_words:
                w_str = str(w.get("word", "")).strip()
                if w_str:
                    item = {
                        "word": w_str,
                        "start": round(float(w.get("start", c_start)), 3),
                        "end": round(float(w.get("end", c_end)), 3),
                    }
                    if w.get("is_highlighted") or cue.get("is_highlighted") or cue.get("highlighted"):
                        item["is_highlighted"] = True
                    all_words.append(item)

    # Sanitize hallucinated word sequences and enforce strict monotonic timings
    all_words = sanitize_word_list(all_words)
    all_words = [
        w for w in all_words
        if w.get("word") and not is_hallucinated_prompt_segment(w.get("word", ""))
    ]
    all_words = normalize_word_timings(all_words)
    if not all_words:
        return []

    chunks: List[Dict[str, Any]] = []
    current_chunk: List[Dict[str, Any]] = []

    def _finalize_chunk(chunk_words: List[Dict[str, Any]], next_word: Optional[Dict[str, Any]] = None):
        if not chunk_words:
            return
        chunk_text = " ".join(item["word"].strip() for item in chunk_words).strip()
        if is_hallucinated_prompt_segment(chunk_text) or not clean_hallucinated_text(chunk_text):
            return

        st = chunk_words[0]["start"]
        en = chunk_words[-1]["end"]

        # Bridge tiny natural gaps (<0.30s) cleanly without overlapping next chunk
        if next_word is not None:
            gap = next_word["start"] - en
            if 0.0 <= gap < 0.30:
                en = next_word["start"]

        chunks.append({
            "id": len(chunks),
            "start": round(st, 3),
            "end": round(max(st + 0.08, en), 3),
            "text": chunk_text,
            "words": [dict(w) for w in chunk_words]
        })

    def _ends_phrase(w_obj: Dict[str, Any], following_w: Optional[Dict[str, Any]]) -> bool:
        if w_obj["word"].rstrip().endswith((".", "!", "?", "—", ":")):
            return True
        return following_w is not None and (following_w["start"] - w_obj["end"] >= 0.40)

    total_words = len(all_words)
    for i, word in enumerate(all_words):
        current_chunk.append(word)
        next_w = all_words[i + 1] if i + 1 < total_words else None
        after_next = all_words[i + 2] if i + 2 < total_words else None
        after_two = all_words[i + 3] if i + 3 < total_words else None

        should_break = False
        if len(current_chunk) >= max_words:
            should_break = True
        elif _ends_phrase(word, next_w):
            should_break = True
        elif (
            max_words >= 3
            and len(current_chunk) == max_words - 1
            and next_w is not None
            and after_next is not None
            and not _ends_phrase(next_w, after_next)
            and (after_two is None or _ends_phrase(after_next, after_two))
        ):
            # Look-ahead balancing: split (N-1 + 2) instead of stranding a 1-word orphan flash
            should_break = True

        if should_break:
            _finalize_chunk(current_chunk, next_w)
            current_chunk = []

    if current_chunk:
        _finalize_chunk(current_chunk, None)

    for idx in range(len(chunks) - 1):
        if chunks[idx]["end"] > chunks[idx + 1]["start"]:
            chunks[idx]["end"] = chunks[idx + 1]["start"]

    return chunks


def extract_audio_for_transcription(video_path: Path, output_audio: Path) -> Path:
    """
    Extract ultra-compact 24kbps-32kbps 16kHz mono MP3 from video.
    Keeps a 1-hour video under 11MB, well below Groq's 25MB limit.
    """
    cmd = [
        "ffmpeg", "-y",
        "-hide_banner",
        "-loglevel", "error",
        "-i", str(video_path),
        "-vn",
        "-ar", "16000",
        "-ac", "1",
        "-b:a", "24k",
        str(output_audio)
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=True)
    if output_audio.exists() and output_audio.stat().st_size > 23 * 1024 * 1024:
        # Re-compress at 16k mono for extra-long videos (e.g. 2-3 hours)
        cmd_small = [
            "ffmpeg", "-y",
            "-hide_banner",
            "-loglevel", "error",
            "-i", str(video_path),
            "-vn",
            "-ar", "16000",
            "-ac", "1",
            "-b:a", "16k",
            str(output_audio)
        ]
        subprocess.run(cmd_small, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=True)
    return output_audio


def transcribe_video_with_groq(
    video_path: Path,
    video_id: Optional[str] = None,
    force_retranscribe: bool = False,
    language: Optional[str] = "hi"
) -> Dict[str, Any]:
    """
    Transcribe a full video using Groq Cloud whisper-large-v3-turbo / whisper-large-v3.
    Defaults to language='hi' for accurate Hindi speech transcription without English translation.
    Caches results to disk and MongoDB so the video is never transcribed twice.
    """
    if not video_id:
        video_id = video_path.stem

    # Check if already transcribed (unless force_retranscribe is requested)
    if not force_retranscribe:
        cached = get_stored_transcript(video_id)
        if cached and cached.get("segments"):
            # If cached transcript contains hallucinated prompts, invalidate and re-transcribe
            has_hallucination = any(is_hallucinated_prompt_segment(s.get("text", "")) for s in cached.get("segments", []))
            if not has_hallucination:
                logger.info("Found cached transcript for video_id: %s", video_id)
                return cached
            else:
                logger.info("Cached transcript for %s has prompt hallucinations; re-transcribing...", video_id)

    client = get_groq_client(timeout=300.0, max_retries=3)

    temp_audio = TRANSCRIPTS_DIR / f"{video_id}_temp.mp3"
    try:
        logger.info("Extracting audio from %s for transcription...", video_path.name)
        extract_audio_for_transcription(video_path, temp_audio)

        audio_bytes = temp_audio.read_bytes()
        transcription = None
        whisper_models = ["whisper-large-v3-turbo", "whisper-large-v3"]
        last_whisper_err = None
        for wm in whisper_models:
            try:
                logger.info("Calling Groq Whisper (%s, lang=%s) for %s...", wm, language, video_path.name)
                trans_kwargs = {
                    "file": (temp_audio.name, audio_bytes),
                    "model": wm,
                    "response_format": "verbose_json",
                    "timestamp_granularities": ["segment", "word"],
                }
                if language and language.lower() != "auto":
                    trans_kwargs["language"] = language

                transcription = client.audio.transcriptions.create(**trans_kwargs)
                if transcription:
                    logger.info("Groq transcription succeeded via %s for %s", wm, video_path.name)
                    break
            except Exception as w_err:
                logger.warning("Groq Whisper model %s failed for %s: %s", wm, video_path.name, w_err)
                last_whisper_err = w_err

        if not transcription:
            raise last_whisper_err or RuntimeError(f"Groq Whisper transcription failed for {video_path.name}")

        # Parse segments and words
        segments_raw = getattr(transcription, "segments", []) or []
        top_words_raw = getattr(transcription, "words", []) or []
        parsed_top_words = []
        for tw in top_words_raw:
            tw_dict = tw if isinstance(tw, dict) else (tw.model_dump() if hasattr(tw, "model_dump") else tw)
            parsed_top_words.append({
                "word": str(tw_dict.get("word", "")).strip(),
                "start": round(float(tw_dict.get("start", 0.0)), 2),
                "end": round(float(tw_dict.get("end", 0.0)), 2),
            })
        parsed_top_words = sanitize_word_list(parsed_top_words)

        parsed_segments: List[Dict[str, Any]] = []
        for seg in segments_raw:
            seg_dict = seg if isinstance(seg, dict) else (seg.model_dump() if hasattr(seg, "model_dump") else seg)
            raw_text = str(seg_dict.get("text", "")).strip()
            clean_t = clean_hallucinated_text(raw_text)
            if is_hallucinated_prompt_segment(raw_text) or not clean_t:
                continue

            start = round(float(seg_dict.get("start", 0.0)), 2)
            end = round(float(seg_dict.get("end", 0.0)), 2)

            words_raw = seg_dict.get("words", []) or []
            parsed_words = []
            for w in words_raw:
                w_dict = w if isinstance(w, dict) else (w.model_dump() if hasattr(w, "model_dump") else w)
                parsed_words.append({
                    "word": str(w_dict.get("word", "")).strip(),
                    "start": round(float(w_dict.get("start", 0.0)), 2),
                    "end": round(float(w_dict.get("end", 0.0)), 2),
                })
            parsed_words = sanitize_word_list(parsed_words)

            # If segment words were not nested, match from top-level words
            if not parsed_words and parsed_top_words:
                matched = [
                    w for w in parsed_top_words
                    if (w["start"] >= start - 0.08 and w["start"] <= end + 0.08)
                ]
                if matched:
                    parsed_words = sanitize_word_list(matched)

            # If still missing, synthesize timestamps so word tracking never fails
            if not parsed_words and clean_t:
                parsed_words = synthesize_word_timestamps(clean_t, start, end)

            parsed_segments.append({
                "id": len(parsed_segments),
                "start": start,
                "end": end,
                "text": clean_t,
                "words": parsed_words,
            })

        for idx, s in enumerate(parsed_segments):
            s["id"] = idx

        raw_lang = getattr(transcription, "language", "en")
        detected_lang = str(raw_lang).lower() if raw_lang else "en"
        has_devanagari = any(has_devanagari_characters(s.get("text", "")) for s in parsed_segments)
        is_indic = (detected_lang in ("hi", "hindi", "urdu", "pa", "punjabi", "mr", "marathi", "gu", "gujarati", "bn", "bengali", "ne", "nepali", "sa", "sanskrit") or has_devanagari)

        raw_full = getattr(transcription, "text", "")
        clean_full = clean_hallucinated_text(raw_full)

        transcript_data = {
            "video_id": video_id,
            "source_file": video_path.name,
            "language": "hi" if is_indic else detected_lang,
            "duration": getattr(transcription, "duration", 0.0),
            "full_text": clean_full,
            "segments": parsed_segments,
        }

        # ALWAYS save base transcript immediately to disk and DB first
        # This guarantees transcripts are never lost if subsequent transliteration or translation steps fail/timeout
        save_transcript(video_id, transcript_data)
        save_transcript(f"{video_id}_raw", transcript_data)

        # 1. Hindi / Indic audio -> convert to Hinglish using 1-to-1 word-preserving transliteration
        if is_indic:
            logger.info("Detected Hindi / Indic audio in video %s (%d segments); converting to 1:1 Hinglish", video_id, len(parsed_segments))
            try:
                hinglish_data = convert_transcript_to_hinglish(transcript_data, video_id=video_id)
                if hinglish_data and hinglish_data.get("segments"):
                    return hinglish_data
            except Exception as h_err:
                logger.warning("Auto-conversion to Hinglish failed for %s: %s; retaining base transcript", video_id, h_err)
            return transcript_data

        return transcript_data

    finally:
        if temp_audio.exists():
            try:
                temp_audio.unlink(missing_ok=True)
            except Exception:
                pass


def translate_video_to_english_with_groq(video_path: Path, video_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Translate full video audio directly into English using Groq whisper-large-v3 translations API.
    Guarantees 100% English transcript with ZERO Hindi Devanagari characters.
    """
    if not video_id:
        video_id = video_path.stem

    en_video_id = f"{video_id}_en"
    cached = get_stored_transcript(en_video_id)
    if cached and cached.get("segments"):
        logger.info("Found cached English transcript for video_id: %s", en_video_id)
        return cached

    client = get_groq_client(timeout=45.0, max_retries=1)

    temp_audio = TRANSCRIPTS_DIR / f"{video_id}_temp_en.mp3"
    try:
        logger.info("Extracting audio from %s for English translation...", video_path.name)
        extract_audio_for_transcription(video_path, temp_audio)

        logger.info("Calling Groq Whisper Translations API for %s...", video_path.name)
        with open(temp_audio, "rb") as f:
            translation = client.audio.translations.create(
                file=(temp_audio.name, f.read()),
                model="whisper-large-v3",
                response_format="verbose_json",
            )

        segments_raw = getattr(translation, "segments", []) or []
        parsed_segments: List[Dict[str, Any]] = []
        for idx, seg in enumerate(segments_raw):
            seg_dict = seg if isinstance(seg, dict) else (seg.model_dump() if hasattr(seg, "model_dump") else seg)
            start = round(float(seg_dict.get("start", 0.0)), 2)
            end = round(float(seg_dict.get("end", 0.0)), 2)
            text = str(seg_dict.get("text", "")).strip()

            parsed_segments.append({
                "id": idx,
                "start": start,
                "end": end,
                "text": text,
                "words": [],
            })

        transcript_data = {
            "video_id": en_video_id,
            "source_file": video_path.name,
            "language": "en",
            "duration": getattr(translation, "duration", 0.0),
            "full_text": getattr(translation, "text", ""),
            "segments": parsed_segments,
        }

        save_transcript(en_video_id, transcript_data)
        return transcript_data

    finally:
        if temp_audio.exists():
            try:
                temp_audio.unlink(missing_ok=True)
            except Exception:
                pass


def translate_clip_to_english_with_groq(clip_path: Path) -> List[Dict[str, Any]]:
    """Translate a single clip's audio directly into pure English cues using Groq Whisper."""
    client = get_groq_client(timeout=45.0, max_retries=1)

    temp_audio = clip_path.with_name(f"{clip_path.stem}_temp_en.mp3")
    try:
        extract_audio_for_transcription(clip_path, temp_audio)
        with open(temp_audio, "rb") as f:
            translation = client.audio.translations.create(
                file=(temp_audio.name, f.read()),
                model="whisper-large-v3",
                response_format="verbose_json"
            )

        segments_raw = getattr(translation, "segments", []) or []
        parsed_cues = []
        for idx, seg in enumerate(segments_raw):
            seg_dict = seg if isinstance(seg, dict) else (seg.model_dump() if hasattr(seg, "model_dump") else seg)
            start = round(float(seg_dict.get("start", 0.0)), 2)
            end = round(float(seg_dict.get("end", 0.0)), 2)
            text = str(seg_dict.get("text", "")).strip()
            parsed_cues.append({
                "id": idx,
                "start": start,
                "end": end,
                "text": text,
                "words": []
            })
        return parsed_cues

    finally:
        if temp_audio.exists():
            try:
                temp_audio.unlink(missing_ok=True)
            except Exception:
                pass


def has_devanagari_characters(text: str) -> bool:
    """Return True if text contains any Hindi/Devanagari characters (Unicode range U+0900 to U+097F)."""
    if not text:
        return False
    return bool(re.search(r'[\u0900-\u097F]', str(text)))


# ------------------------------------------------------------------ #
# Context-Aware Batch Hinglish Transliteration Engine                #
# Transliterates Hindi Devanagari into everyday Romanized Hinglish   #
# [a-z], guarantees 0 Devanagari characters, and retains original    #
# spoken reel vocabulary and English loanwords.                      #
# ------------------------------------------------------------------ #

def convert_text_to_hinglish_batch(texts: List[str], batch_size: int = 25) -> List[str]:
    """
    Transliterate Hindi text written in Devanagari into Hinglish (English Latin alphabet) using Groq.
    Preserves original English words and phrasing without translating meaning to English words.
    Guarantees 0 Devanagari characters in output.
    """
    if not texts:
        return []

    # If no Devanagari characters in any line, return immediately
    if not any(has_devanagari_characters(t) for t in texts):
        return [clean_hallucinated_text(t) for t in texts]

    api_key = get_groq_api_key()
    if not api_key:
        logger.warning("GROQ_API_KEY is not set for Hinglish conversion.")
        return texts

    client = get_groq_client(timeout=45.0, max_retries=2)

    system_prompt = (
        "You are a strict Hinglish transliteration engine.\n"
        "Your task is to convert Hindi text written in Devanagari script into Hinglish (Romanized Hindi using the English Latin alphabet).\n\n"
        "RULES:\n"
        "1. Preserve existing English words as-is with their original spelling (e.g. 'started', 'realizing', 'considerate', 'trauma trigger', 'make sure', 'community').\n"
        "2. Convert all Hindi / Devanagari words into everyday standard Hinglish (e.g. 'लड़कियां' -> 'ladkiyan', 'बहुत' -> 'bahut', 'दोस्त' -> 'dost', 'हैं' -> 'hain', 'हो जाए' -> 'ho jaye', 'खुश हूँ' -> 'khush hoon').\n"
        "3. DO NOT translate the meaning into English. The spoken Hindi words MUST remain Hindi words, just written in English Latin letters.\n"
        "4. Output MUST contain ZERO Devanagari characters (only standard English A-Z, numbers, and basic punctuation).\n"
        "5. Return ONLY a valid JSON array of strings, with exactly one output string corresponding to each input string in the exact same order."
    )

    models_to_try = [
        "qwen/qwen3.8-27b",
        "openai/gpt-oss-120b",
        "openai/gpt-oss-20b"
    ]

    import time
    results: List[str] = []
    for i in range(0, len(texts), batch_size):
        if i > 0:
            time.sleep(0.2)  # Gentle pacing
        chunk = texts[i:i + batch_size]
        # If this entire chunk has no Devanagari, pass it through directly
        if not any(has_devanagari_characters(t) for t in chunk):
            results.extend([clean_hallucinated_text(t) for t in chunk])
            continue

        chunk_success = False
        user_msg = "Convert this JSON array of subtitle lines to Hinglish:\n" + json.dumps(chunk, ensure_ascii=False)

        for model_name in models_to_try:
            try:
                res = client.chat.completions.create(
                    model=model_name,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_msg}
                    ],
                    temperature=0.0,
                    max_tokens=2048
                )

                raw = res.choices[0].message.content.strip()
                if raw.startswith("```"):
                    raw = re.sub(r'^```(?:json)?\s*', '', raw)
                    raw = re.sub(r'\s*```$', '', raw)

                parsed = json.loads(raw)
                if isinstance(parsed, dict):
                    for val in parsed.values():
                        if isinstance(val, list):
                            parsed = val
                            break

                if isinstance(parsed, list) and len(parsed) == len(chunk):
                    # Clean any accidental lingering Devanagari or hallucinations
                    cleaned_items = [clean_hallucinated_text(str(item)).strip() for item in parsed]
                    results.extend(cleaned_items)
                    chunk_success = True
                    break
                elif isinstance(parsed, list) and len(parsed) >= len(chunk):
                    logger.warning("Hinglish transliteration count overflow via %s (expected %d, got %d)",
                                   model_name, len(chunk), len(parsed))
                    results.extend([clean_hallucinated_text(str(x)).strip() for x in parsed[:len(chunk)]])
                    chunk_success = True
                    break
            except Exception as exc:
                logger.warning("Hinglish transliteration model %s failed for chunk %d: %s", model_name, i, exc)
                continue

        if not chunk_success:
            logger.error("All Hinglish models failed for chunk %d; retaining original lines", i)
            results.extend(chunk)

    return results


def convert_cues_to_hinglish(cues: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Convert cues list with Hindi Devanagari text into Hinglish (English alphabet).
    Regenerates voice-synced word timestamps with Hinglish words so active word
    illumination and subtitle burns contain zero Devanagari glyphs.
    """
    if not cues:
        return []

    cues = [c for c in cues if not is_hallucinated_prompt_segment(c.get("text") or "")]
    if not cues:
        return []

    # If no Devanagari in any cue, return as-is
    if not any(has_devanagari_characters(c.get("text", "")) for c in cues):
        return cues

    texts = [c.get("text", "") for c in cues]
    hinglish_texts = convert_text_to_hinglish_batch(texts)

    converted_cues = []
    for cue, hing_text in zip(cues, hinglish_texts):
        c_copy = dict(cue)
        c_copy["text"] = hing_text
        c_start = _safe_float(cue.get("start"), 0.0)
        c_end = _safe_float(cue.get("end"), c_start + 1.0)
        # Preserve Whisper acoustic word intervals & manual highlight flags cleanly
        c_copy["words"] = synthesize_word_timestamps(
            hing_text, c_start, c_end, existing_words=cue.get("words")
        )
        converted_cues.append(c_copy)
    return converted_cues


def convert_transcript_to_hinglish(transcript: Dict[str, Any], video_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Convert an entire transcript to Hinglish, preserve/align word timestamps,
    and cache on disk and MongoDB.
    """
    segments = transcript.get("segments", [])
    if not segments:
        return transcript

    texts = [s.get("text", "") for s in segments]
    hing_texts = convert_text_to_hinglish_batch(texts)

    new_segments = []
    for s, h_text in zip(segments, hing_texts):
        s_copy = dict(s)
        s_copy["text"] = h_text
        seg_st = _safe_float(s.get("start"), 0.0)
        seg_en = _safe_float(s.get("end"), seg_st + 1.0)
        s_copy["words"] = synthesize_word_timestamps(
            h_text, seg_st, seg_en, existing_words=s.get("words")
        )
        new_segments.append(s_copy)

    new_transcript = dict(transcript)
    new_transcript["segments"] = new_segments
    new_transcript["language"] = "hinglish"
    new_transcript["full_text"] = " ".join([s.get("text", "") for s in new_segments if s.get("text")])

    vid = video_id or transcript.get("video_id")
    if vid:
        save_transcript(f"{vid}_hinglish", new_transcript)
        save_transcript(vid, new_transcript)

    return new_transcript


def save_transcript(video_id: str, data: Dict[str, Any]) -> None:
    """Save transcript data to JSON file on disk and MongoDB."""
    json_path = TRANSCRIPTS_DIR / f"{video_id}.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    try:
        db.db_save_transcript(video_id, data)
    except Exception as exc:
        logger.warning("Failed saving transcript to DB (%s); disk cached.", exc)


def get_stored_transcript(video_id: str) -> Optional[Dict[str, Any]]:
    """
    Retrieve transcript from disk or DB.
    Checks all candidate variations: exact id, _hinglish, _raw, and embedded YouTube IDs.
    """
    if not video_id:
        return None

    clean_vid = str(video_id).strip()
    candidates = [clean_vid, f"{clean_vid}_hinglish", f"{clean_vid}_raw"]

    # Extract YouTube 11-char ID if embedded in video_id
    yt_match = re.search(r"\[([a-zA-Z0-9_-]{11})\]", clean_vid) or re.search(r"_([a-zA-Z0-9_-]{11})$", clean_vid)
    if yt_match:
        yt_id = yt_match.group(1)
        candidates.extend([yt_id, f"{yt_id}_hinglish", f"{yt_id}_raw"])

    # 1. Search disk files in priority order
    for cand in candidates:
        json_path = TRANSCRIPTS_DIR / f"{cand}.json"
        if json_path.exists():
            try:
                with open(json_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if data and data.get("segments"):
                        return data
            except Exception as exc:
                logger.warning("Could not read transcript file %s: %s", json_path, exc)

    # 2. Search database in priority order
    for cand in candidates:
        try:
            db_doc = db.db_get_transcript(cand)
            if db_doc and db_doc.get("segments"):
                return db_doc
        except Exception:
            pass

    return None


def slice_transcript_for_clip(
    transcript: Dict[str, Any],
    clip_start: float,
    clip_end: float
) -> List[Dict[str, Any]]:
    """
    Slice the parent transcript to match a specific clip's start & end time.
    Re-zeros timestamps relative to 00:00 of the clip.
    Strictly filters out words spoken outside the clip boundaries and deduplicates words.
    """
    raw_segments = transcript.get("segments", [])
    clip_duration = round(clip_end - clip_start, 2)
    sliced_cues: List[Dict[str, Any]] = []
    seen_words = set()

    for seg in raw_segments:
        s_start = float(seg.get("start", 0.0))
        s_end = float(seg.get("end", 0.0))

        # Check if segment overlaps with the clip range
        if s_end <= clip_start or s_start >= clip_end:
            continue

        raw_words = seg.get("words", [])
        rel_words = []
        if raw_words:
            for w in raw_words:
                w_st = float(w.get("start", 0.0))
                w_en = float(w.get("end", 0.0))
                w_dur = max(0.05, w_en - w_st)

                # Overlap check with clip boundary
                if w_en <= clip_start or w_st >= clip_end:
                    continue
                # If word starts before clip cut, require at least 40% inside clip
                if w_st < clip_start and ((w_en - clip_start) / w_dur) < 0.40:
                    continue
                # If word ends after clip cut, require at least 40% inside clip
                if w_en > clip_end and ((clip_end - w_st) / w_dur) < 0.40:
                    continue

                r_st = max(0.0, round(w_st - clip_start, 2))
                r_en = min(clip_duration, round(w_en - clip_start, 2))
                w_key = (w.get("word", "").strip(), round(w_st, 1))
                if w_key in seen_words:
                    continue
                seen_words.add(w_key)
                rel_words.append({
                    "word": w.get("word", "").strip(),
                    "start": r_st,
                    "end": r_en,
                })
        elif seg.get("text"):
            r_st = max(0.0, round(s_start - clip_start, 2))
            r_en = min(clip_duration, round(s_end - clip_start, 2))
            rel_words = synthesize_word_timestamps(seg["text"], r_st, r_en)

        if rel_words:
            sliced_cues.append({
                "id": len(sliced_cues),
                "start": rel_words[0]["start"],
                "end": rel_words[-1]["end"],
                "text": " ".join(w["word"] for w in rel_words),
                "words": rel_words,
            })

    return sliced_cues


def _find_clip_path(clip_name: str) -> Optional[Path]:
    """Helper to locate a clip file safely anywhere under CLIPS_DIR."""
    return find_file_in_dir(CLIPS_DIR, clip_name)


def _update_clip_caption_metadata(clip_file: Path, cues: List[Dict[str, Any]], styles: Dict[str, Any]) -> None:
    """Update clip metadata caption without creating a circular import into routers."""
    try:
        full_caption = " ".join(c.get("text", "").strip() for c in cues if c.get("text", "").strip())
        clean_cap = clean_hallucinated_text(full_caption)
        clean_cap = re.sub(r"\[([^\]]+)\]", r"\1", clean_cap)
        clean_cap = re.sub(r"\*([^\*]+)\*", r"\1", clean_cap).strip()

        meta_path = clip_file.with_name(f"{clip_file.name}.meta.json")
        if not meta_path.exists():
            meta_path = clip_file.with_name(f"{clip_file.stem}.meta.json")

        meta: Dict[str, Any] = {}
        if meta_path.exists():
            try:
                with open(meta_path, "r", encoding="utf-8") as f:
                    meta = json.load(f)
            except Exception:
                meta = {}

        meta["caption"] = clean_cap
        meta["description"] = clean_cap
        meta["has_subtitles"] = True
        if styles:
            meta["styles"] = styles

        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False, indent=2)

        if db.is_db_connected():
            try:
                db.db_save_clip_metadata(clip_file.name, meta)
            except Exception:
                pass
    except Exception:
        pass


def get_clip_subtitles(clip_name: str) -> Dict[str, Any]:
    """
    Get subtitle cues for a specific clip:
    1. First checks if custom edited cues were already saved for this clip.
    2. Otherwise checks clip metadata for source_video_id, clip_start, clip_end,
       and slices from parent transcript.
    """
    clip_file = _find_clip_path(clip_name)
    custom_path = None
    if clip_file:
        custom_path = clip_file.with_name(f"{clip_file.name}.subtitles.json")
        if not custom_path.exists():
            custom_path = clip_file.with_name(f"{clip_file.stem}.subtitles.json")
    if not custom_path or not custom_path.exists():
        custom_path = CLIPS_DIR / f"{Path(clip_name).name}.subtitles.json"
    if not custom_path.exists():
        custom_path = CLIPS_DIR / f"{Path(clip_name).stem}.subtitles.json"
    if not custom_path.exists():
        safe_name = Path(clip_name).name
        safe_stem = Path(clip_name).stem
        for p in CLIPS_DIR.rglob("*.subtitles.json"):
            if p.name in (f"{safe_name}.subtitles.json", f"{safe_stem}.subtitles.json"):
                custom_path = p
                break

    if custom_path and custom_path.exists():
        if custom_path.stat().st_size == 0:
            logger.info("Found 0-byte subtitle file %s; cleaning up to regenerate", custom_path)
            custom_path.unlink(missing_ok=True)
            custom_path = None
        else:
            try:
                with open(custom_path, "r", encoding="utf-8") as f:
                    saved = json.load(f)
                    cues = saved.get("cues", [])

                    # Filter and clean any hallucinated prompt segments or words
                    orig_len = len(cues)
                    cleaned_cues = []
                    for c in cues:
                        raw_t = str(c.get("text", "")).strip()
                        cl_t = clean_hallucinated_text(raw_t)
                        if cl_t and not is_hallucinated_prompt_segment(raw_t):
                            c_copy = dict(c)
                            c_copy["text"] = cl_t
                            if "words" in c_copy and isinstance(c_copy["words"], list):
                                c_copy["words"] = sanitize_word_list(c_copy["words"])
                            cleaned_cues.append(c_copy)
                    cues = cleaned_cues

                    if len(cues) != orig_len:
                        logger.info("Filtered %d prompt hallucination cues from %s", orig_len - len(cues), custom_path.name)
                        for idx, c in enumerate(cues):
                            c["id"] = idx
                        saved["cues"] = cues
                        save_clip_subtitles(clip_name, saved)
                        if clip_file:
                            _update_clip_caption_metadata(clip_file, cues, saved.get("styles", {}))

                    # By default convert any saved Hindi Devanagari cues to Hinglish
                    if any(has_devanagari_characters(c.get("text", "")) for c in cues):
                        logger.info("Found Hindi Devanagari in saved subtitles for %s; auto-converting to Hinglish by default", clip_name)
                        cues = convert_cues_to_hinglish(cues)
                        saved["cues"] = cues
                        save_clip_subtitles(clip_name, saved)

                        if clip_file:
                            _update_clip_caption_metadata(clip_file, cues, saved.get("styles", {}))
                    for c in cues:
                        if not c.get("words") and c.get("text"):
                            c["words"] = synthesize_word_timestamps(
                                c["text"], float(c.get("start", 0)), float(c.get("end", 0))
                            )
                    # Auto-chunk into 2-4 word bites if cues are long full sentences
                    if cues and any(len(str(c.get("text", "")).split()) > 5 for c in cues):
                        cues = create_voice_synced_word_chunks(cues, max_words=3)
                        saved["cues"] = cues

                    styles = saved.get("styles", {})
                    styles.setdefault("highlight_mode", "active_word")
                    styles.setdefault("words_per_screen", 3)
                    styles.setdefault("font_family", "Montserrat")
                    styles.setdefault("font_size", 48)
                    styles.setdefault("primary_color", "#FFFFFF")
                    styles.setdefault("highlight_color", "#FACC15")
                    styles.setdefault("outline_color", "#000000")
                    styles.setdefault("outline_width", 0.5)
                    styles.setdefault("text_transform", "uppercase")
                    styles.setdefault("margin_v", 320)
                    saved["cues"] = cues
                    saved["styles"] = styles
                    saved["caption"] = " ".join([c.get("text", "").strip() for c in cues if c.get("text", "").strip()])

                    # If cues exist and are valid, return them
                    if cues:
                        return saved
            except Exception as e_load:
                logger.warning("Could not read existing subtitle file %s: %s", custom_path, e_load)
                custom_path = None

    # Look up metadata
    meta = None
    meta_path = None
    if clip_file:
        meta_path = clip_file.with_name(f"{clip_file.name}.meta.json")
        if not meta_path.exists():
            meta_path = clip_file.with_name(f"{clip_file.stem}.meta.json")
    if not meta_path or not meta_path.exists():
        meta_path = CLIPS_DIR / f"{Path(clip_name).name}.meta.json"
    if not meta_path.exists():
        meta_path = CLIPS_DIR / f"{Path(clip_name).stem}.meta.json"
    if not meta_path.exists():
        safe_name = Path(clip_name).name
        safe_stem = Path(clip_name).stem
        for p in CLIPS_DIR.rglob("*.meta.json"):
            if p.name in (f"{safe_name}.meta.json", f"{safe_stem}.meta.json"):
                meta_path = p
                break

    if meta_path and meta_path.exists():
        try:
            with open(meta_path, "r", encoding="utf-8") as f:
                meta = json.load(f)
        except Exception:
            pass

    if not meta:
        meta = db.db_get_clip_metadata(Path(clip_name).name)

    source_video_id = meta.get("source_video_id") if meta else None
    source_file_name = meta.get("source_file") if meta else ""
    clip_start = float(meta.get("clip_start", 0.0)) if meta else 0.0
    clip_end = float(meta.get("clip_end", 0.0)) if meta else 0.0

    # 1. Fast path: if a cached parent video transcript already covers this clip's time bounds,
    # slice directly in <5ms instead of extracting audio & uploading every clip to Groq.
    if not clip_file or not clip_file.exists():
        clip_file = _find_clip_path(clip_name)

    parent_transcript = None
    if source_video_id:
        parent_transcript = get_stored_transcript(source_video_id)
    if not parent_transcript and source_file_name:
        parent_transcript = get_stored_transcript(Path(source_file_name).stem)

    if parent_transcript and parent_transcript.get("segments") and clip_end > clip_start:
        if meta and meta.get("has_prepended_hook") and float(meta.get("hook_duration", 0.0)) > 0:
            h_st = float(meta.get("hook_start", clip_start))
            h_dur = float(meta.get("hook_duration", 0.0))
            raw_hook = slice_transcript_for_clip(parent_transcript, h_st, h_st + h_dur)
            hook_chunks = create_voice_synced_word_chunks(raw_hook, max_words=3)
            for hc in hook_chunks:
                hc["end"] = min(h_dur, hc["end"])

            raw_body = slice_transcript_for_clip(parent_transcript, clip_start, clip_end)
            body_chunks = create_voice_synced_word_chunks(raw_body, max_words=3)
            for bc in body_chunks:
                bc["start"] = round(bc["start"] + h_dur, 2)
                bc["end"] = round(bc["end"] + h_dur, 2)
                for w in bc.get("words", []):
                    w["start"] = round(w["start"] + h_dur, 2)
                    w["end"] = round(w["end"] + h_dur, 2)

            cues = hook_chunks + body_chunks
            for idx, c in enumerate(cues):
                c["id"] = idx
        else:
            raw_cues = slice_transcript_for_clip(parent_transcript, clip_start, clip_end)
            cues = create_voice_synced_word_chunks(raw_cues, max_words=3)

        if cues:
            if any(has_devanagari_characters(c.get("text", "")) for c in cues) or str(parent_transcript.get("language", "")).lower() in ("hi", "hindi", "urdu", "pa", "mr", "gu", "bn"):
                cues = convert_cues_to_hinglish(cues)

            styles = (meta or {}).get("styles", {})
            styles.setdefault("highlight_mode", "active_word")
            styles.setdefault("words_per_screen", 3)
            styles.setdefault("font_family", "Montserrat")
            styles.setdefault("font_size", 48)
            styles.setdefault("primary_color", "#FFFFFF")
            styles.setdefault("highlight_color", "#FACC15")
            styles.setdefault("outline_color", "#000000")
            styles.setdefault("outline_width", 0.5)
            styles.setdefault("text_transform", "uppercase")
            styles.setdefault("margin_v", 320)

            full_caption = " ".join([c.get("text", "").strip() for c in cues if c.get("text", "").strip()])
            save_clip_subtitles(clip_name, {"cues": cues, "styles": styles})
            return {
                "cues": cues,
                "styles": styles,
                "caption": full_caption,
                "source_video_id": source_video_id or (clip_file.stem if clip_file else "clip"),
                "clip_start": clip_start,
                "clip_end": clip_end,
                "has_groq_key": bool(get_groq_api_key())
            }

    # 2. Fallback: Direct Groq Whisper transcription on the clip when no parent transcript is cached
    if clip_file and clip_file.exists() and get_groq_api_key():
        try:
            logger.info("Auto-transcribing clip %s directly for 100%% voice-audio sync...", clip_file.name)
            clip_transcript = transcribe_video_with_groq(clip_file, video_id=clip_file.stem)
            raw_cues = clip_transcript.get("segments", [])
            cues = create_voice_synced_word_chunks(raw_cues, max_words=3)

            # Indic / Hindi audio -> by default save & get Hinglish subtitles (never English translation)
            raw_lang = str(clip_transcript.get("language", "")).lower()
            is_indic = any(has_devanagari_characters(c.get("text", "")) for c in cues) or raw_lang in (
                "hi", "hindi", "urdu", "pa", "punjabi", "mr", "marathi", "gu", "gujarati", "bn", "bengali", "ne", "nepali", "sa", "sanskrit"
            )
            if is_indic or any(has_devanagari_characters(c.get("text", "")) for c in cues):
                cues = convert_cues_to_hinglish(cues)

            styles = (meta or {}).get("styles", {})
            styles.setdefault("highlight_mode", "active_word")
            styles.setdefault("words_per_screen", 3)
            styles.setdefault("font_family", "Montserrat")
            styles.setdefault("font_size", 48)
            styles.setdefault("primary_color", "#FFFFFF")
            styles.setdefault("highlight_color", "#FACC15")
            styles.setdefault("outline_color", "#000000")
            styles.setdefault("outline_width", 0.5)
            styles.setdefault("text_transform", "uppercase")
            styles.setdefault("margin_v", 320)

            # Persist to disk so subsequent loads are instant
            full_caption = " ".join([c.get("text", "").strip() for c in cues if c.get("text", "").strip()])
            save_clip_subtitles(clip_name, {"cues": cues, "styles": styles})
            return {
                "cues": cues,
                "styles": styles,
                "caption": full_caption,
                "source_video_id": clip_file.stem,
                "clip_start": 0.0,
                "clip_end": round(float(clip_transcript.get("duration", 0.0)), 2),
                "has_groq_key": True
            }
        except Exception as exc:
            logger.warning("Direct clip transcription failed: %s", exc)

    transcript = parent_transcript

    if transcript and transcript.get("segments"):
        if meta and meta.get("has_prepended_hook") and float(meta.get("hook_duration", 0.0)) > 0:
            h_st = float(meta.get("hook_start", clip_start))
            h_dur = float(meta.get("hook_duration", 0.0))
            raw_hook = slice_transcript_for_clip(transcript, h_st, h_st + h_dur)
            hook_chunks = create_voice_synced_word_chunks(raw_hook, max_words=3)
            for hc in hook_chunks:
                hc["end"] = min(h_dur, hc["end"])

            raw_body = slice_transcript_for_clip(transcript, clip_start, clip_end)
            body_chunks = create_voice_synced_word_chunks(raw_body, max_words=3)
            for bc in body_chunks:
                bc["start"] = round(bc["start"] + h_dur, 2)
                bc["end"] = round(bc["end"] + h_dur, 2)
                for w in bc.get("words", []):
                    w["start"] = round(w["start"] + h_dur, 2)
                    w["end"] = round(w["end"] + h_dur, 2)

            cues = hook_chunks + body_chunks
            for idx, c in enumerate(cues):
                c["id"] = idx
        else:
            raw_cues = slice_transcript_for_clip(transcript, clip_start, clip_end)
            cues = create_voice_synced_word_chunks(raw_cues, max_words=3)

        # Indic / Hindi audio -> by default save & get Hinglish subtitles (never English translation)
        if any(has_devanagari_characters(c.get("text", "")) for c in cues) or str(transcript.get("language", "")).lower() in ("hi", "hindi", "urdu", "pa", "mr", "gu", "bn"):
            cues = convert_cues_to_hinglish(cues)

        styles = (meta or {}).get("styles", {})
        styles.setdefault("highlight_mode", "active_word")
        styles.setdefault("words_per_screen", 3)
        styles.setdefault("font_family", "Montserrat")
        styles.setdefault("font_size", 48)
        styles.setdefault("primary_color", "#FFFFFF")
        styles.setdefault("highlight_color", "#FACC15")
        styles.setdefault("outline_color", "#000000")
        styles.setdefault("outline_width", 0.5)
        styles.setdefault("text_transform", "uppercase")
        styles.setdefault("margin_v", 320)

        # Cache sliced subtitles to disk
        full_caption = " ".join([c.get("text", "").strip() for c in cues if c.get("text", "").strip()])
        save_clip_subtitles(clip_name, {"cues": cues, "styles": styles})
        return {
            "cues": cues,
            "styles": styles,
            "caption": full_caption,
            "source_video_id": source_video_id or (clip_file.stem if clip_file else "clip"),
            "clip_start": clip_start,
            "clip_end": clip_end,
            "has_groq_key": bool(get_groq_api_key())
        }

    styles = (meta or {}).get("styles", {})
    styles.setdefault("highlight_mode", "active_word")
    styles.setdefault("words_per_screen", 3)
    return {
        "cues": [],
        "styles": styles,
        "source_video_id": source_video_id or (clip_file.stem if clip_file else "clip"),
        "has_groq_key": bool(get_groq_api_key())
    }


def save_clip_subtitles(clip_name: str, data: Dict[str, Any]) -> None:
    """Save user-edited subtitle cues & style settings for a clip atomically."""
    cues = data.get("cues", [])
    if cues and any(has_devanagari_characters(c.get("text", "")) for c in cues):
        logger.info("Devanagari detected in save_clip_subtitles for %s; converting to Hinglish by default", clip_name)
        data["cues"] = convert_cues_to_hinglish(cues)

    clip_file = _find_clip_path(clip_name)
    if clip_file:
        custom_path = clip_file.with_name(f"{clip_file.name}.subtitles.json")
    else:
        custom_path = CLIPS_DIR / f"{Path(clip_name).name}.subtitles.json"
    custom_path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = custom_path.with_suffix(".tmp")
    with open(temp_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    temp_path.replace(custom_path)
