import pytest

from app.models import Document, DocumentBlock
from app.understanding import understand_document


def _captions(previous, line, top=114):
    blocks = [
        DocumentBlock(block_id="h", text="1. Introduction", page=1,
                      bbox=(50, 60, 200, 72), font_size=10, bold=True),
        DocumentBlock(block_id="a", text=previous, page=1,
                      bbox=(50, 100, 290, 110), font_size=10),
        DocumentBlock(block_id="b", text=line, page=1,
                      bbox=(50, top, 100, top + 10), font_size=10),
    ]
    return understand_document(Document("x.pdf", "pdf", [], [], blocks=blocks)).captions


@pytest.mark.parametrize("line", ["Fig. 1.", "Table 8."])
def test_wrapped_sentence_ending_is_not_a_caption(line):
    assert _captions("The research process is shown in", line) == []


@pytest.mark.parametrize("previous,line,top", [
    ("This ends a sentence.", "Table 8.", 114),
    ("The results are listed in", "Table 8", 114),
    ("The results are listed in", "Fig. 1. Design process", 114),
    ("The results are listed in", "Table 8.", 150),
])
def test_real_captions_are_kept(previous, line, top):
    assert len(_captions(previous, line, top)) == 1
