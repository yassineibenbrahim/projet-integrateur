"""Collecteur de transcriptions via la bibliothèque non officielle youtube-transcript-api.

Limites connues : endpoints internes non documentés (peuvent casser), blocage fréquent des IP de
fournisseurs cloud (exécuter en local), sous-titres automatiques peu fiables sur l'argot et les
termes codés. Aucun contournement de blocage (pas de proxy) : un blocage est un statut, pas une panne.
"""
from __future__ import annotations

import importlib.metadata
import time
from collections.abc import Callable, Iterator, Sequence

from ..base import Collector, RawRecord
from ..registry import register


class TranscriptUnavailable(Exception):
    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(code)
        self.code, self.detail = code, detail


def _library_version() -> str:
    try:
        return importlib.metadata.version("youtube-transcript-api")
    except importlib.metadata.PackageNotFoundError:
        return "non installée"


def default_fetcher(video_id: str, languages: Sequence[str], allow_generated: bool) -> dict:
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
        from youtube_transcript_api import _errors as errs
    except ImportError:
        raise TranscriptUnavailable("error", "youtube-transcript-api non installée") from None

    try:
        transcripts = YouTubeTranscriptApi().list(video_id)
        try:
            transcript = transcripts.find_manually_created_transcript(list(languages))
        except errs.NoTranscriptFound:
            if not allow_generated:
                raise
            transcript = transcripts.find_generated_transcript(list(languages))
        fetched = transcript.fetch()
    except errs.TranscriptsDisabled:
        raise TranscriptUnavailable("captions_disabled", "sous-titres désactivés") from None
    except errs.NoTranscriptFound:
        raise TranscriptUnavailable("no_captions", "pas de sous-titres dans les langues demandées") from None
    except (errs.VideoUnavailable, errs.VideoUnplayable, errs.InvalidVideoId):
        raise TranscriptUnavailable("not_found", "vidéo indisponible") from None
    except (errs.RequestBlocked, errs.IpBlocked):
        raise TranscriptUnavailable("blocked", "requête bloquée par YouTube (IP)") from None
    except errs.YouTubeTranscriptApiException as exc:
        raise TranscriptUnavailable("error", type(exc).__name__) from None

    snippets = list(fetched)
    return {
        "video_id": video_id,
        "language": transcript.language_code,
        "is_generated": transcript.is_generated,
        "text": " ".join(s.text.strip() for s in snippets if s.text.strip()),
        "segments": len(snippets),
        "duration_s": round(snippets[-1].start + snippets[-1].duration) if snippets else 0,
    }


@register
class YouTubeTranscriptCollector(Collector):
    name = "youtube_transcript"
    platform = "youtube"
    capabilities = frozenset({"transcripts"})

    def __init__(
        self,
        languages: Sequence[str] = ("fr", "en"),
        allow_generated: bool = True,
        delay_seconds: float = 1.0,
        fetcher: Callable[[str, Sequence[str], bool], dict] = default_fetcher,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        super().__init__()
        self.languages, self.allow_generated = tuple(languages), allow_generated
        self.delay_seconds, self._fetcher, self._sleep = delay_seconds, fetcher, sleep
        self.tool_version = _library_version()
        self._calls = 0

    def collect(self, target: str) -> Iterator[RawRecord]:
        if self._calls:
            self._sleep(self.delay_seconds)  # politesse : pas de rafale de requêtes
        self._calls += 1
        try:
            data = self._fetcher(target, self.languages, self.allow_generated)
        except TranscriptUnavailable as exc:
            self.set_status(target, exc.code, exc.detail)
            return
        if not data.get("text", "").strip():
            self.set_status(target, "no_captions", "transcription vide")
            return
        kind = "automatique" if data.get("is_generated") else "manuel"
        self.set_status(target, "ok", f"sous-titres {kind} ({data.get('language')})")
        yield RawRecord("youtube", "transcript", target, data, self.name, self.tool_version)
