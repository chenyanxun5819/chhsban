"""
M9 第 6 項測試：確認 load_layout_for_exam 動態生成的 layout 座標一致性
"""

import pytest
from sheetgen.layout import load_layout_for_exam


class TestM9Step6LayoutConsistency:
    """M9 第 6 項：確認 T060/T100 × 4/5 選項座標一致"""
    
    def test_load_layout_for_exam_T060_consistency(self):
        """T060-A4-v1 的 4 選與 5 選前 4 題座標一致"""
        layout_4opt = load_layout_for_exam("T060-A4-v1", option_count=4)
        layout_5opt = load_layout_for_exam("T060-A4-v1", option_count=5)
        
        # 驗證前 4 題的 bubbles 座標完全一致
        for q_idx in range(4):
            q4 = layout_4opt.questions[q_idx]
            q5 = layout_5opt.questions[q_idx]
            
            assert len(q4.bubbles) == 4, f"Q{q_idx+1}: 4 選應有 4 個 bubbles"
            assert len(q5.bubbles) == 5, f"Q{q_idx+1}: 5 選應有 5 個 bubbles"
            
            # 前 4 個 bubbles 的座標應完全一致
            for opt_idx in range(4):
                bubble4 = q4.bubbles[opt_idx]
                bubble5 = q5.bubbles[opt_idx]
                
                assert bubble4.cx == bubble5.cx, \
                    f"Q{q_idx+1} Opt{opt_idx}: cx 不一致 ({bubble4.cx} vs {bubble5.cx})"
                assert bubble4.cy == bubble5.cy, \
                    f"Q{q_idx+1} Opt{opt_idx}: cy 不一致 ({bubble4.cy} vs {bubble5.cy})"
                assert bubble4.r == bubble5.r, \
                    f"Q{q_idx+1} Opt{opt_idx}: r 不一致 ({bubble4.r} vs {bubble5.r})"
    
    def test_load_layout_for_exam_T100_consistency(self):
        """T100-A4-v1 的 4 選與 5 選前 4 題座標一致"""
        layout_4opt = load_layout_for_exam("T100-A4-v1", option_count=4)
        layout_5opt = load_layout_for_exam("T100-A4-v1", option_count=5)
        
        # 驗證前 4 題的 bubbles 座標完全一致
        for q_idx in range(4):
            q4 = layout_4opt.questions[q_idx]
            q5 = layout_5opt.questions[q_idx]
            
            assert len(q4.bubbles) == 4, f"Q{q_idx+1}: 4 選應有 4 個 bubbles"
            assert len(q5.bubbles) == 5, f"Q{q_idx+1}: 5 選應有 5 個 bubbles"
            
            # 前 4 個 bubbles 的座標應完全一致
            for opt_idx in range(4):
                bubble4 = q4.bubbles[opt_idx]
                bubble5 = q5.bubbles[opt_idx]
                
                assert bubble4.cx == bubble5.cx, \
                    f"Q{q_idx+1} Opt{opt_idx}: cx 不一致"
                assert bubble4.cy == bubble5.cy, \
                    f"Q{q_idx+1} Opt{opt_idx}: cy 不一致"
                assert bubble4.r == bubble5.r, \
                    f"Q{q_idx+1} Opt{opt_idx}: r 不一致"
    
    def test_load_layout_for_exam_score_box_present(self):
        """檢查 T060/T100 都有 scoreBox"""
        for template_id in ["T060-A4-v1", "T100-A4-v1"]:
            layout = load_layout_for_exam(template_id, option_count=5)
            assert layout.score_box is not None, f"{template_id}: score_box 不存在"
            assert "x" in layout.score_box, f"{template_id}: score_box 缺 x"
            assert "y" in layout.score_box, f"{template_id}: score_box 缺 y"
            assert "w" in layout.score_box, f"{template_id}: score_box 缺 w"
            assert "h" in layout.score_box, f"{template_id}: score_box 缺 h"
    
    def test_load_layout_for_exam_feedback_slot_present(self):
        """檢查每道題都有 feedbackSlot（回印格）"""
        for template_id in ["T060-A4-v1", "T100-A4-v1"]:
            layout = load_layout_for_exam(template_id, option_count=5)
            for q_idx, q in enumerate(layout.questions):
                assert q.feedback_slot is not None, \
                    f"{template_id} Q{q_idx+1}: feedback_slot 不存在"
                assert q.feedback_slot.get("x") is not None, \
                    f"{template_id} Q{q_idx+1}: feedback_slot 缺 x"
                assert q.feedback_slot.get("y") is not None, \
                    f"{template_id} Q{q_idx+1}: feedback_slot 缺 y"
                assert q.feedback_slot.get("w") is not None, \
                    f"{template_id} Q{q_idx+1}: feedback_slot 缺 w"
                assert q.feedback_slot.get("h") is not None, \
                    f"{template_id} Q{q_idx+1}: feedback_slot 缺 h"
    
    def test_load_layout_for_exam_different_id_digits(self):
        """測試不同學號位數"""
        for id_digits in [5, 6, 8, 12]:
            layout = load_layout_for_exam("T060-A4-v1", option_count=5, id_digits=id_digits)
            assert layout.id_digits == id_digits
            assert len(layout.id_columns) == id_digits
    
    def test_load_layout_for_exam_invalid_template(self):
        """測試無效的 template_id"""
        with pytest.raises(ValueError):
            load_layout_for_exam("Invalid-Template", option_count=5)
    
    def test_load_layout_for_exam_invalid_option_count(self):
        """測試無效的 option_count"""
        with pytest.raises(ValueError):
            load_layout_for_exam("T060-A4-v1", option_count=3)
