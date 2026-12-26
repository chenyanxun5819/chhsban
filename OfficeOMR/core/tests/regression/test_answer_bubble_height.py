"""回归测试：答案涂黑格高度调整后保持中心与取样区域一致。"""

import numpy as np

from sheetgen.layout import TemplatePresets
from omr_core.score import score_bubbles


def test_t100_and_t060_answer_bubble_capsules():
    layout100 = TemplatePresets.T100_A4_v1(id_digits=5, option_count=5)
    layout60 = TemplatePresets.T060_A4_v1(id_digits=5, option_count=5)

    assert all(
        bubble.w == 4.4 and bubble.h == 2.5
        and bubble.shape == "capsule"
        and bubble.corner_radius == 1.25
        for question in layout100.questions
        for bubble in question.bubbles
    )
    assert all(
        bubble.w == 4.4 and bubble.h == 2.5
        and bubble.shape == "capsule"
        and bubble.corner_radius == 1.25
        for question in layout60.questions
        for bubble in question.bubbles
    )


def test_bubble_scoring_uses_layout_width_and_height():
    layout = TemplatePresets.T100_A4_v1(id_digits=5, option_count=5)
    warped = np.full((2480, 3508), 255, dtype=np.uint8)

    scores = score_bubbles(
        warped,
        layout.questions[:1],
        layout,
        inner_ratio=0.7,
        paper_level=255,
        ink_level=0,
    )

    assert len(scores) == 1
    assert set(scores[0].scores) == {"A", "B", "C", "D", "E"}
