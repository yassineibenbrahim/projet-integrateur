"""Détecteur optionnel, compatible API OpenAI, jamais appelé par défaut.

Aucune URL distante n'est codée en dur. L'appel n'a lieu que si
`--detector llm` est passé et que DIMA_LLM_BASE_URL est défini.
"""

from __future__ import annotations

import json
import os
import re
from urllib.request import Request, urlopen

from dima_auto.models import Hit, Post, Technique


class LLMDetector:
    name = "llm"

    def __init__(self, base_url: str | None = None, model: str | None = None, api_key: str | None = None):
        self.base_url = (base_url or os.environ.get("DIMA_LLM_BASE_URL") or "").rstrip("/")
        self.model = model or os.environ.get("DIMA_LLM_MODEL") or "local"
        self.api_key = api_key if api_key is not None else os.environ.get("DIMA_LLM_API_KEY", "")
        if not self.base_url:
            raise SystemExit(
                "Détecteur LLM non activé : définir DIMA_LLM_BASE_URL "
                "(endpoint compatible OpenAI, idéalement local). "
                "Aucun service distant n'est contacté par défaut."
            )

    def detect(
        self,
        post: Post,
        catalog: dict[str, Technique],
        selected: list[str],
    ) -> tuple[list[Hit], list[Hit], str | None]:
        cards = []
        for tech_id in selected:
            technique = catalog[tech_id]
            cards.append(
                {
                    "id": technique.id,
                    "name": technique.name,
                    "phase": technique.phase,
                    "description": technique.description,
                }
            )
        prompt = {
            "message": post.text,
            "techniques": cards,
            "consigne": (
                "Repère uniquement une technique dont la définition correspond au procédé "
                "du message, pas une idéologie. evidence doit être une citation exacte "
                "du message. Si rien ne correspond, hits est une liste vide."
            ),
        }
        raw = self._complete(
            "Tu annotes des messages. Réponds seulement par un objet JSON "
            '{"hits":[{"id":"TExxxx","evidence":"...","confidence":0.0}]}. '
            "N'invente aucun identifiant.\n\n" + json.dumps(prompt, ensure_ascii=False)
        )
        payload = _parse_json_object(raw)
        hits: list[Hit] = []
        for item in payload.get("hits") or []:
            tech_id = str(item.get("id") or "")
            if tech_id not in selected or tech_id not in catalog:
                continue
            evidence = str(item.get("evidence") or "").strip()
            if not evidence or evidence not in post.text:
                continue
            try:
                confidence = float(item.get("confidence") or 0)
            except (TypeError, ValueError):
                confidence = 0.0
            confidence = max(0.0, min(1.0, confidence))
            if confidence < 0.5:
                continue
            technique = catalog[tech_id]
            start = post.text.find(evidence)
            hits.append(
                Hit(
                    id=technique.id,
                    name=technique.name,
                    phase=technique.phase,
                    tactic_id=technique.tactic_id,
                    tactic_name=technique.tactic_name,
                    evidence=evidence,
                    start=start,
                    end=start + len(evidence),
                    confidence=round(confidence, 3),
                    cues=[evidence],
                    kind="dima",
                )
            )
        return hits, [], None

    def _complete(self, user_prompt: str) -> str:
        url = self.base_url + "/chat/completions"
        body = json.dumps(
            {
                "model": self.model,
                "temperature": 0,
                "messages": [
                    {
                        "role": "system",
                        "content": "Tu réponds uniquement par du JSON valide.",
                    },
                    {"role": "user", "content": user_prompt},
                ],
            }
        ).encode("utf-8")
        headers = {"Content-Type": "application/json", "User-Agent": "dima-auto/0.1"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        request = Request(url, data=body, headers=headers, method="POST")
        with urlopen(request, timeout=60) as response:
            payload = json.loads(response.read().decode("utf-8"))
        return payload["choices"][0]["message"]["content"]


def _parse_json_object(raw: str) -> dict:
    match = re.search(r"\{.*\}", raw, re.DOTALL)
    if not match:
        return {"hits": []}
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError:
        return {"hits": []}
    return data if isinstance(data, dict) else {"hits": []}
