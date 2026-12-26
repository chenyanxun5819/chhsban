"""
M9 步骤 8(d) 补充量测 - t_mark 阈值余裕验证

验证：用生成的答题纸（T060、T100），各4、5选项，
确保填充分数与 t_mark 阈值有合理的距离（余裕）。

注：这个测试用合成数据进行量测。真实扫描的量测需要在手填卡验证时进行。
"""

import sys
import logging
from pathlib import Path

repo_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(repo_root / "core"))
sys.path.insert(0, str(repo_root / "tools"))

import numpy as np
from omr_core.pipeline import load_config
from make_synthetic import render_blank_sheet, draw_mark
from sheetgen.layout import TemplatePresets

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format='%(message)s')


def render_filled_bubbles(layout, fill_count_per_question=1):
    """
    Render a sheet with filled bubbles (standardly filled).
    
    Args:
        layout: LayoutConfig
        fill_count_per_question: How many bubbles per question to fill (default 1)
    
    Returns:
        image: np.ndarray (grayscale, 300 DPI)
    """
    # 生成空白答题纸
    image = render_blank_sheet(layout, dpi=300)
    
    # 对前 20 题进行标准填充（第一个选项）
    for q_idx in range(min(20, len(layout.questions))):
        question = layout.questions[q_idx]
        if question.bubbles:
            bubble = question.bubbles[0]  # 第一个选项
            # draw_mark 参数: image, cx_mm, cy_mm, radius_mm, fill_ratio, mark_type, dpi
            # fill_ratio: 1.0 = 100% filled (completely black)
            draw_mark(image, bubble.cx, bubble.cy, bubble.r, 
                     fill_ratio=1.0, mark_type='fill', dpi=300)
    
    return image


def measure_filled_color_in_image(image: np.ndarray, layout) -> dict:
    """
    Measure filled bubble area color and calculate fill score.
    
    Returns: dict with mean, min, max, std gray levels and estimated fill score
    """
    mm_to_px = 300 / 25.4
    
    gray_values = []
    
    # Sample from first 10 questions' first bubbles (测量填充部分)
    for q_idx in range(min(10, len(layout.questions))):
        q_layout = layout.questions[q_idx]
        if not q_layout.bubbles:
            continue
        
        bubble = q_layout.bubbles[0]
        cx_mm = bubble.cx
        cy_mm = bubble.cy
        r_mm = bubble.r
        
        # Convert to pixels
        cx_px = int(cx_mm * mm_to_px)
        cy_px = int(cy_mm * mm_to_px)
        r_px = int(r_mm * mm_to_px)
        
        # Sample within circle (内部填充区域)
        y_start = max(0, cy_px - r_px + 2)  # Leave 2px margin
        y_end = min(image.shape[0], cy_px + r_px - 2)
        x_start = max(0, cx_px - r_px + 2)
        x_end = min(image.shape[1], cx_px + r_px - 2)
        
        if y_start < y_end and x_start < x_end:
            # Extract gray values from the filled region
            region = image[y_start:y_end, x_start:x_end].copy()
            # Only take darker values (filled area)
            gray_values.extend(region[region < 150].tolist())
    
    if not gray_values:
        return {
            'mean': None,
            'min': None,
            'max': None,
            'std': None,
            'count': 0,
            'estimated_fill_score': None,
        }
    
    gray_array = np.array(gray_values, dtype=np.float32)
    mean_gray = float(np.mean(gray_array))
    
    # 计算填充分数（0-1，1 = 完全填充）
    # 假设空白为 220–255，完全填充为 0–100
    # fill_score = (255 - mean_gray) / 255
    fill_score = max(0, (255 - mean_gray) / 255) if mean_gray is not None else 0
    
    return {
        'mean': mean_gray,
        'min': float(np.min(gray_array)),
        'max': float(np.max(gray_array)),
        'std': float(np.std(gray_array)),
        'count': len(gray_values),
        'estimated_fill_score': fill_score,
    }


def test_mark_color_t060_4options():
    """T060 + 4 选项的填充气泡量测"""
    logger.info("=" * 60)
    logger.info("T060 (4 选项) - 填充气泡量测")
    logger.info("=" * 60)
    
    layout = TemplatePresets.T060_A4_v1(4, 5)
    config = load_config()
    
    # 生成填充答题纸
    image = render_filled_bubbles(layout)
    
    result = measure_filled_color_in_image(image, layout)
    
    logger.info(f"平均灰度: {result['mean']:.1f}")
    logger.info(f"范围: {result['min']:.1f} - {result['max']:.1f}")
    logger.info(f"标准差: {result['std']:.1f}")
    logger.info(f"估算填充分数: {result['estimated_fill_score']:.4f}")
    logger.info(f"样本数: {result['count']}")
    
    # 验证填充分数明显大于 t_mark (default 0.6)
    t_mark_threshold = config.get('t_mark', 0.6)
    if result['estimated_fill_score'] is not None:
        margin = result['estimated_fill_score'] - t_mark_threshold
        logger.info(f"相对 t_mark={t_mark_threshold:.3f} 的余裕: {margin:.4f} ({margin/t_mark_threshold*100:.1f}%)")
        
        assert result['estimated_fill_score'] > t_mark_threshold, (
            f"T060 4选项填充分数 {result['estimated_fill_score']:.4f} should be > t_mark {t_mark_threshold}"
        )


def test_mark_color_t060_5options():
    """T060 + 5 选项的填充气泡量测"""
    logger.info("=" * 60)
    logger.info("T060 (5 选项) - 填充气泡量测")
    logger.info("=" * 60)
    
    layout = TemplatePresets.T060_A4_v1(5, 5)
    config = load_config()
    
    # 生成填充答题纸
    image = render_filled_bubbles(layout)
    
    result = measure_filled_color_in_image(image, layout)
    
    logger.info(f"平均灰度: {result['mean']:.1f}")
    logger.info(f"范围: {result['min']:.1f} - {result['max']:.1f}")
    logger.info(f"标准差: {result['std']:.1f}")
    logger.info(f"估算填充分数: {result['estimated_fill_score']:.4f}")
    logger.info(f"样本数: {result['count']}")
    
    # 验证填充分数明显大于 t_mark (default 0.6)
    t_mark_threshold = config.get('t_mark', 0.6)
    if result['estimated_fill_score'] is not None:
        margin = result['estimated_fill_score'] - t_mark_threshold
        logger.info(f"相对 t_mark={t_mark_threshold:.3f} 的余裕: {margin:.4f} ({margin/t_mark_threshold*100:.1f}%)")
        
        assert result['estimated_fill_score'] > t_mark_threshold, (
            f"T060 5选项填充分数 {result['estimated_fill_score']:.4f} should be > t_mark {t_mark_threshold}"
        )


def test_mark_color_t100_4options():
    """T100 + 4 选项的填充气泡量测"""
    logger.info("=" * 60)
    logger.info("T100 (4 选项) - 填充气泡量测")
    logger.info("=" * 60)
    
    layout = TemplatePresets.T100_A4_v1(4, 5)
    config = load_config()
    
    # 生成填充答题纸
    image = render_filled_bubbles(layout)
    
    result = measure_filled_color_in_image(image, layout)
    
    logger.info(f"平均灰度: {result['mean']:.1f}")
    logger.info(f"范围: {result['min']:.1f} - {result['max']:.1f}")
    logger.info(f"标准差: {result['std']:.1f}")
    logger.info(f"估算填充分数: {result['estimated_fill_score']:.4f}")
    logger.info(f"样本数: {result['count']}")
    
    # 验证填充分数明显大于 t_mark (default 0.6)
    t_mark_threshold = config.get('t_mark', 0.6)
    if result['estimated_fill_score'] is not None:
        margin = result['estimated_fill_score'] - t_mark_threshold
        logger.info(f"相对 t_mark={t_mark_threshold:.3f} 的余裕: {margin:.4f} ({margin/t_mark_threshold*100:.1f}%)")
        
        assert result['estimated_fill_score'] > t_mark_threshold, (
            f"T100 4选项填充分数 {result['estimated_fill_score']:.4f} should be > t_mark {t_mark_threshold}"
        )


def test_mark_color_t100_5options():
    """T100 + 5 选项的填充气泡量测"""
    logger.info("=" * 60)
    logger.info("T100 (5 选项) - 填充气泡量测")
    logger.info("=" * 60)
    
    layout = TemplatePresets.T100_A4_v1(5, 5)
    config = load_config()
    
    # 生成填充答题纸
    image = render_filled_bubbles(layout)
    
    result = measure_filled_color_in_image(image, layout)
    
    logger.info(f"平均灰度: {result['mean']:.1f}")
    logger.info(f"范围: {result['min']:.1f} - {result['max']:.1f}")
    logger.info(f"标准差: {result['std']:.1f}")
    logger.info(f"估算填充分数: {result['estimated_fill_score']:.4f}")
    logger.info(f"样本数: {result['count']}")
    
    # 验证填充分数明显大于 t_mark (default 0.6)
    t_mark_threshold = config.get('t_mark', 0.6)
    if result['estimated_fill_score'] is not None:
        margin = result['estimated_fill_score'] - t_mark_threshold
        logger.info(f"相对 t_mark={t_mark_threshold:.3f} 的余裕: {margin:.4f} ({margin/t_mark_threshold*100:.1f}%)")
        
        assert result['estimated_fill_score'] > t_mark_threshold, (
            f"T100 5选项填充分数 {result['estimated_fill_score']:.4f} should be > t_mark {t_mark_threshold}"
        )


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-xvs"])
