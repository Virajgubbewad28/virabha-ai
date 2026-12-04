"""
Batch YouTube Transcript Ingestion Pipeline for Virabha AI RAG.
Run once from backend/:
    PYTHONPATH=. python3 scripts/ingest_videos.py
"""

import json
import sys
from pathlib import Path
from typing import Any, Dict, List

from youtube_transcript_api import YouTubeTranscriptApi

from app.services.rag_engine import VECTOR_STORE_PATH, _embed_text_gemini

CURATED_VIDEOS = [
    {"video_id": "tqMLMUxN_PA", "title": "Relative Strength Swing Strategy (Vikas Agrawal)"},
    {"video_id": "26PmC6w_054", "title": "Equal-Weight Sector Stock Selection (Zerodha Ep. 43)"},
    {"video_id": "wQml7CVNcMU", "title": "What Is Swing Trading & 7 Methods (Zerodha Ep. 42)"},
    {"video_id": "ow6I1Rc_N7I", "title": "3-Step Near 52W High Setup (Vikas Agrawal)"},
    {"video_id": "1hkDYG-CyDo", "title": "Regime-Adaptive RS Strategy (Vikas Agrawal)"},
    {"video_id": "ns7-f86lH3U", "title": "6-Step 44 SMA Swing Masterclass (Siddharth Bhanushali)"},
    {"video_id": "qc_hP1Y-gFk", "title": "Stan Weinstein Stage Analysis (Vikas Agrawal)"},
    {"video_id": "E6pj6TV-Ftw", "title": "Trend-Following Breakout + 20 SMA Filter (Vijay Thakkar)"},
    {"video_id": "KFHUjWzuH0s", "title": "3-Hour Heikin Ashi Swing Strategy (Rajesh Jain / PhonePe)"},
]


def _fmt_ts(seconds: float) -> str:
    sec = int(seconds)
    m, s = divmod(sec, 60)
    h, m = divmod(m, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def _fetch_transcript_compat(video_id: str) -> List[Dict[str, Any]]:
    """Supports both youtube-transcript-api v1.x and v0.6.x across English & Hindi."""
    langs = ["en", "en-IN", "hi"]
    try:
        api = YouTubeTranscriptApi()
        if hasattr(api, "fetch"):
            fetched = api.fetch(video_id, languages=langs)
            return [{"text": s.text, "start": s.start} for s in fetched]
    except Exception:
        pass

    if hasattr(YouTubeTranscriptApi, "get_transcript"):
        return YouTubeTranscriptApi.get_transcript(video_id, languages=langs)
    return []


def chunk_transcript(video: Dict[str, str], items: List[Dict[str, Any]], max_chars: int = 900) -> List[Dict[str, Any]]:
    chunks: List[Dict[str, Any]] = []
    buf: List[str] = []
    start_sec = 0.0
    char_count = 0

    for entry in items:
        txt = str(entry.get("text", "")).replace("\n", " ").strip()
        if not txt:
            continue
        if not buf:
            start_sec = float(entry.get("start", 0.0))
        buf.append(txt)
        char_count += len(txt) + 1

        if char_count >= max_chars:
            joined = " ".join(buf)
            ts = _fmt_ts(start_sec)
            chunks.append(
                {
                    "id": f"{video['video_id']}_{len(chunks)}",
                    "title": video["title"],
                    "source": f"{video['title']} [{ts}]",
                    "timestamp": ts,
                    "url": f"https://youtu.be/{video['video_id']}?t={int(start_sec)}",
                    "text": joined,
                    "embedding": None,
                }
            )
            buf = buf[-2:]  # 2-snippet overlap for semantic continuity
            char_count = sum(len(x) for x in buf)

    if buf:
        ts = _fmt_ts(start_sec)
        chunks.append(
            {
                "id": f"{video['video_id']}_{len(chunks)}",
                "title": video["title"],
                "source": f"{video['title']} [{ts}]",
                "timestamp": ts,
                "url": f"https://youtu.be/{video['video_id']}?t={int(start_sec)}",
                "text": " ".join(buf),
                "embedding": None,
            }
        )
    return chunks


def main(use_gemini_embeddings: bool = True) -> None:
    VECTOR_STORE_PATH.parent.mkdir(parents=True, exist_ok=True)
    all_chunks: List[Dict[str, Any]] = []

    for v in CURATED_VIDEOS:
        print(f"Fetching transcript: {v['title']} ({v['video_id']})...")
        try:
            items = _fetch_transcript_compat(v["video_id"])
            chunks = chunk_transcript(v, items)
            print(f"  -> Extracted {len(chunks)} chunks")
            all_chunks.extend(chunks)
        except Exception as exc:
            print(f"  -> Skipped ({exc})")

    if use_gemini_embeddings and all_chunks:
        print(f"Computing Gemini embeddings for {len(all_chunks)} chunks (auto-fallback if quota hit)...")
        embedded = 0
        for ch in all_chunks:
            emb = _embed_text_gemini(ch["text"])
            if emb is None:
                print("  -> Embedding quota/network hit; saving TF-IDF compatible store.")
                for c in all_chunks:
                    c["embedding"] = None
                break
            ch["embedding"] = emb
            embedded += 1
        if embedded:
            print(f"  -> Embedded {embedded}/{len(all_chunks)} chunks.")

    VECTOR_STORE_PATH.write_text(json.dumps(all_chunks, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {len(all_chunks)} total video chunks to {VECTOR_STORE_PATH}")


if __name__ == "__main__":
    no_emb = "--tfidf-only" in sys.argv
    main(use_gemini_embeddings=not no_emb)