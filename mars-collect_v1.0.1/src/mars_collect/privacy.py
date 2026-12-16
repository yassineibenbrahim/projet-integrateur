"""Pseudonymisation dès l'ingestion (RGPD).

Attention : un HMAC déterministe est une PSEUDONYMISATION, pas une anonymisation. Les résultats
restent des données personnelles au sens du RGPD. La clé ne doit jamais être versionnée.
"""
from __future__ import annotations

import hashlib
import hmac
import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timezone

MIN_KEY_LENGTH = 16

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_URL = re.compile(r"(?:https?://|www\.)[^\s<>\"']+", re.IGNORECASE)
_MENTION = re.compile(r"(?<![\w.@])@[\w.\-]{2,}")
# Téléphones : format français (0X XX XX XX XX) et international (+33 6 12 34 56 78).
_PHONE = re.compile(
    r"(?<![\w+])(?:\+\d{1,3}[\s.-]?\(?\d{1,4}\)?(?:[\s.-]?\d{2,4}){2,4}|0\d(?:[\s.-]?\d{2}){4})(?!\w)"
)


class PrivacyConfigError(ValueError):
    pass


class PrivacyGuard:
    def __init__(self, secret: str | None) -> None:
        if not secret or len(secret) < MIN_KEY_LENGTH:
            raise PrivacyConfigError(
                f"clé de pseudonymisation absente ou trop courte (minimum {MIN_KEY_LENGTH} caractères)"
            )
        self._key = secret.encode("utf-8")

    @classmethod
    def from_env(cls, env: Mapping[str, str], var: str = "MARS_ANONYMIZATION_SALT") -> "PrivacyGuard":
        try:
            return cls(env.get(var))
        except PrivacyConfigError as exc:
            raise PrivacyConfigError(f"{exc} : définir la variable d'environnement {var}") from None

    def pseudonymize(self, platform: str, raw_id: str | None) -> str | None:
        """HMAC-SHA256 par plateforme : stable dans une plateforme, non reliable entre plateformes.

        Les identifiants sont sensibles à la casse (les ID de chaînes YouTube le sont).
        """
        if raw_id is None:
            return None
        raw = str(raw_id).strip()
        if not raw:
            return None
        return "actor_" + self._mac(f"author:{platform}:{raw}")

    def item_ref(self, platform: str, ext_id: str) -> str:
        """Référence hachée d'un contenu (vidéo, commentaire...) : remplace l'identifiant externe,
        qui permettrait de retrouver le contenu et son auteur sur la plateforme."""
        return "ref_" + self._mac(f"item:{platform}:{ext_id}")

    def _mac(self, message: str) -> str:
        return hmac.new(self._key, message.encode("utf-8"), hashlib.sha256).hexdigest()[:20]

    @staticmethod
    def scrub_text(text: str) -> str:
        """Masque e-mails, URLs, mentions et téléphones. Les noms propres ne sont PAS détectés."""
        text = _EMAIL.sub("[EMAIL]", text)
        text = _URL.sub("[URL]", text)
        text = _MENTION.sub("[USER]", text)
        return _PHONE.sub("[PHONE]", text)

    def scrub_value(self, value):
        """Applique scrub_text récursivement (les métadonnées ne doivent pas fuiter de PII)."""
        if isinstance(value, str):
            return self.scrub_text(value)
        if isinstance(value, list):
            return [self.scrub_value(v) for v in value]
        if isinstance(value, dict):
            return {k: self.scrub_value(v) for k, v in value.items()}
        return value


COUNT_KEYS = {"view_count", "like_count", "comment_count", "reply_count"}
IDENTIFYING_KEYS = {"video_id"}  # redondant avec parent_id ; permettrait de retrouver la vidéo


def bucket_count(n):
    """Compteur -> tranche (les valeurs exactes aident à retrouver un contenu précis)."""
    if n is None:
        return None
    for limit, label in ((0, "0"), (1, "1"), (5, "2-5"), (20, "6-20"), (100, "21-100"), (1000, "101-1000")):
        if n <= limit:
            return label
    return "1000+"


@dataclass(frozen=True)
class PrivacyPolicy:
    """Réduction des quasi-identifiants. Défauts = protection maximale compatible avec l'analyse.

    id_policy        hashed : identifiants externes remplacés par un HMAC | clear : à éviter
    date_precision   day | exact
    coarse_counts    compteurs en tranches, durée de transcription arrondie à la minute
    """

    id_policy: str = "hashed"
    date_precision: str = "day"
    coarse_counts: bool = True

    def __post_init__(self) -> None:
        if self.id_policy not in {"hashed", "clear"}:
            raise ValueError(f"privacy.id_policy invalide: {self.id_policy!r} (hashed ou clear)")
        if self.date_precision not in {"day", "exact"}:
            raise ValueError(f"privacy.date_precision invalide: {self.date_precision!r} (day ou exact)")

    @classmethod
    def from_config(cls, cfg: dict | None) -> "PrivacyPolicy":
        cfg = cfg or {}
        unknown = set(cfg) - {"id_policy", "date_precision", "coarse_counts"}
        if unknown:
            raise ValueError(f"clés privacy inconnues: {sorted(unknown)}")
        return cls(**cfg)

    def doc_id(self, guard: "PrivacyGuard", platform: str, dtype: str, ext_id: str) -> str:
        ref = guard.item_ref(platform, ext_id) if self.id_policy == "hashed" else ext_id
        return f"{platform}:{dtype}:{ref}"

    def apply_date(self, dt: datetime | None) -> datetime | None:
        if dt is None or self.date_precision == "exact":
            return dt
        return dt.astimezone(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)

    def apply_metadata(self, md: dict) -> dict:
        out = dict(md)
        if self.id_policy == "hashed":
            for k in IDENTIFYING_KEYS:
                out.pop(k, None)
        if self.coarse_counts:
            for k in COUNT_KEYS & out.keys():
                out[k] = bucket_count(out[k])
            if out.get("duration_s") is not None:
                out["duration_s"] = round(out["duration_s"] / 60) * 60
        return out
