from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from mars_collect.schema import Document


def make(**kw):
    base = dict(doc_id="youtube:comment:abc", source="youtube", type="comment", text="bonjour",
                collected_at=datetime.now(timezone.utc), tool="t", tool_version="1")
    return Document(**{**base, **kw})


def test_valid_document_defaults():
    d = make()
    assert d.schema_version == "1.0" and d.author_pseudo is None and d.metadata == {}


@pytest.mark.parametrize("kw", [
    {"text": "   "},
    {"doc_id": "pas-un-id"},
    {"doc_id": "youtube:comment:avec espace"},
    {"author_pseudo": "alice_raw"},
    {"type": "tweet"},
    {"inconnu": 1},
])
def test_invalid_documents_rejected(kw):
    with pytest.raises(ValidationError):
        make(**kw)
