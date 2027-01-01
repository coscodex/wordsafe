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


@pytest.mark.parametrize("previous,line,following", [
    (
        "The variability increases at longer ranges, as shown in",
        "Table 3. This comparison reveals that the trend curve aligns with",
        "earlier measurements collected under the same conditions.",
    ),
    (
        "Scatter plots were created to inspect the trend and are shown in",
        "Figure 6. The average values decrease as distance increases. The",
        "standard deviations follow a similar trend across trials.",
    ),
])
def test_mid_paragraph_wrapped_reference_with_following_sentence_is_not_a_caption(
    previous, line, following
):
    blocks = [
        DocumentBlock(block_id="h", text="1. Introduction", page=1,
                      bbox=(50, 60, 200, 72), font_size=10, bold=True),
        DocumentBlock(block_id="a", text=previous, page=1,
                      bbox=(50, 100, 450, 110), font_size=10),
        DocumentBlock(block_id="b", text=line, page=1,
                      bbox=(50, 114, 450, 124), font_size=10),
        DocumentBlock(block_id="c", text=following, page=1,
                      bbox=(50, 128, 420, 138), font_size=10),
    ]
    assert understand_document(Document("x.pdf", "pdf", [], [], blocks=blocks)).captions == []


def test_multiline_real_caption_under_unfinished_line_is_kept_when_styled_or_colon():
    bold_caption_blocks = [
        DocumentBlock(block_id="h", text="1. Introduction", page=1,
                      bbox=(50, 60, 200, 72), font_size=10, bold=True),
        DocumentBlock(block_id="a", text="The diagram below summarizes the setup for", page=1,
                      bbox=(50, 100, 450, 110), font_size=10),
        DocumentBlock(block_id="b", text="Figure 2. Overview of the measurement setup used for", page=1,
                      bbox=(50, 114, 450, 124), font_size=9, bold=True),
        DocumentBlock(block_id="c", text="indoor testing.", page=1,
                      bbox=(50, 128, 150, 138), font_size=9),
    ]
    assert len(understand_document(Document("x.pdf", "pdf", [], [], blocks=bold_caption_blocks)).captions) == 1

    colon_caption_blocks = [
        DocumentBlock(block_id="h", text="1. Introduction", page=1,
                      bbox=(50, 60, 200, 72), font_size=10, bold=True),
        DocumentBlock(block_id="a", text="The measurements are summarized in", page=1,
                      bbox=(50, 100, 450, 110), font_size=10),
        DocumentBlock(block_id="b", text="Table 3: Summary of experimental measurements across", page=1,
                      bbox=(50, 114, 450, 124), font_size=10),
        DocumentBlock(block_id="c", text="all test distances.", page=1,
                      bbox=(50, 128, 180, 138), font_size=10),
    ]
    assert len(understand_document(Document("x.pdf", "pdf", [], [], blocks=colon_caption_blocks)).captions) == 1

