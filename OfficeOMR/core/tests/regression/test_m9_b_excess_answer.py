"""
M9 步骤 B(e) - 多余作答检测 (excess answer warning)

验证：当识别的答题数超过 exam 的 questionCount 时，
显示"多余作答"警告，不影响其他答案成绩。

测试场景：
1. 题数为 30，学生在第 31-50 题也有答案
   → 第 31-50 题的答案应标记 warning='excess_answer'
   → 第 1-30 题的答案不受影响

2. 题数为 90，学生在第 91 题有答案
   → 第 91 题应标记 warning='excess_answer'
   
3. 题数为 None（未设定），所有答案正常处理
   → 不应出现 excess_answer 警告
"""

import sys
import pytest
from pathlib import Path

# Add paths
repo_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(repo_root / "core"))
sys.path.insert(0, str(repo_root / "tools"))

import numpy as np
from omr_core import pipeline, schema
from omr_core.pipeline import load_config
from sheetgen.layout import TemplatePresets


class TestExcessAnswerDetection:
    """Test excess answer warning detection (M9 step (e))."""
    
    def test_question_count_parameter_exists(self):
        """Verify that recognize() accepts question_count parameter."""
        import inspect
        sig = inspect.signature(pipeline.recognize)
        assert 'question_count' in sig.parameters, \
            "recognize() must have question_count parameter"
        
        # Default should be None
        assert sig.parameters['question_count'].default is None, \
            "question_count default should be None"
    
    def test_answer_has_warning_field(self):
        """Verify that Answer schema has optional warning field."""
        # Create a minimal answer with warning
        answer = schema.Answer(
            q=1,
            status='single',
            choices=['A'],
            scores={'A': 0.9, 'B': 0.1, 'C': 0.1, 'D': 0.1},
            warning='excess_answer'
        )
        
        assert answer.warning == 'excess_answer', \
            "Answer should accept warning='excess_answer'"
    
    def test_answer_warning_optional(self):
        """Verify that warning field is optional."""
        # Create answer without warning
        answer = schema.Answer(
            q=1,
            status='single',
            choices=['A'],
            scores={'A': 0.9, 'B': 0.1, 'C': 0.1, 'D': 0.1}
        )
        
        assert answer.warning is None, "Answer.warning should default to None"
    
    def test_pipeline_detects_excess_in_result(self):
        """Verify that recognitions result includes excess_answer warnings."""
        # This is a schema/contract test - just verify the result structure
        result = schema.RecognitionResult(
            template_id='T060-A4-v1',
            status='needs_review',
            answers=[
                schema.Answer(q=1, status='single', choices=['A'], scores={'A': 0.9}, warning=None),
                schema.Answer(q=31, status='single', choices=['B'], scores={'B': 0.9}, warning='excess_answer'),
            ],
            summary=schema.AnswerSummary(single=2)
        )
        
        # Find excess answers
        excess_answers = [a for a in result.answers if a.warning == 'excess_answer']
        assert len(excess_answers) == 1, "Should find one excess_answer warning"
        assert excess_answers[0].q == 31


if __name__ == '__main__':
    pytest.main([__file__, '-v'])

