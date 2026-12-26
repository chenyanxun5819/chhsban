"""
M9 步骤 B(d) - 量测空白格底色与 t_mark 的余裕

验证：用生成的答题纸（T060、T100），对空白格进行量测，
确保底色与 t_mark 阈值有合理的距离（余裕）。
"""

import sys
import logging
from pathlib import Path

# Add parent paths
repo_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(repo_root / "core"))
sys.path.insert(0, str(repo_root / "tools"))

import numpy as np
from omr_core import pipeline
from omr_core.pipeline import load_config
from make_synthetic import render_blank_sheet
from sheetgen.layout import TemplatePresets

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format='%(message)s')


def measure_blank_color_in_image(image: np.ndarray, layout) -> dict:
    """
    Measure blank bubble area color in a rendered sheet image.
    
    Returns: dict with mean, min, max, std gray levels
    """
    mm_to_px = 300 / 25.4
    
    gray_values = []
    
    # Sample from first 10 questions' first bubbles (outer ring = blank paper)
    for q_idx, q_layout in enumerate(layout.questions[:10]):
        if not q_layout.bubbles:
            continue
        
        bubble = q_layout.bubbles[0]
        cx_mm = bubble.cx
        cy_mm = bubble.cy
        r_mm = bubble.r
        
        # Convert to pixels
        cx_px = cx_mm * mm_to_px
        cy_px = cy_mm * mm_to_px
        r_px = r_mm * mm_to_px
        
        # Sample from outer ring (white/blank paper around bubble)
        cx_int = int(round(cx_px))
        cy_int = int(round(cy_px))
        r_outer = int(round(r_px * 1.3))
        
        # Create annulus mask (outer - inner)
        y, x = np.ogrid[-r_outer:r_outer+1, -r_outer:r_outer+1]
        outer_mask = x**2 + y**2 <= r_outer**2
        inner_mask = x**2 + y**2 <= (int(r_px))**2
        annulus_mask = outer_mask & ~inner_mask
        
        # Extract region
        y_start = max(0, cy_int - r_outer)
        y_end = min(image.shape[0], cy_int + r_outer + 1)
        x_start = max(0, cx_int - r_outer)
        x_end = min(image.shape[1], cx_int + r_outer + 1)
        
        roi = image[y_start:y_end, x_start:x_end]
        
        if roi.size > 0:
            annulus_trimmed = annulus_mask[:roi.shape[0], :roi.shape[1]]
            sampled = roi[annulus_trimmed]
            if sampled.size > 0:
                gray_values.extend(sampled.tolist())
    
    if not gray_values:
        raise ValueError("Failed to sample blank areas")
    
    gray_array = np.array(gray_values)
    return {
        'mean': float(np.mean(gray_array)),
        'min': float(np.min(gray_array)),
        'max': float(np.max(gray_array)),
        'std': float(np.std(gray_array)),
    }


def test_blank_color_t060():
    """Test T060 blank color (4 options, 60 questions max)."""
    logging.info("\n" + "="*70)
    logging.info("T060 (4 选项) 空白格底色量测")
    logging.info("="*70)
    
    layout = TemplatePresets.T060_A4_v1()
    image = render_blank_sheet(layout, dpi=300)
    
    color_data = measure_blank_color_in_image(image, layout)
    
    logging.info(f"\n📊 T060 空白格底色量测结果:")
    logging.info(f"   平均灰度值 (mean): {color_data['mean']:.1f}")
    logging.info(f"   最小灰度值 (min):  {color_data['min']:.1f}")
    logging.info(f"   最大灰度值 (max):  {color_data['max']:.1f}")
    logging.info(f"   标准差 (std):      {color_data['std']:.1f}")
    
    # Load config
    config = load_config()
    t_mark = config['thresholds'].get('t_mark', 0.30)
    t_blank = config['thresholds'].get('t_blank', 0.15)
    
    logging.info(f"\n📏 当前配置阈值:")
    logging.info(f"   t_blank = {t_blank} (全空判断阈值)")
    logging.info(f"   t_mark  = {t_mark} (需标记分数)")
    
    # Estimate paper/ink levels
    paper_level = 238  # typical white level
    ink_level = 22     # typical black level
    
    # Blank score = (paper_level - mean_gray) / (paper_level - ink_level)
    blank_score = (paper_level - color_data['mean']) / (paper_level - ink_level)
    
    logging.info(f"\n🔍 空白格填涂分数计算:")
    logging.info(f"   纸张灰度 (white):  {paper_level}")
    logging.info(f"   墨水灰度 (black):  {ink_level}")
    logging.info(f"   动态范围:          {paper_level - ink_level}")
    logging.info(f"   空白格平均灰度:   {color_data['mean']:.1f}")
    logging.info(f"   空白格得分:        {blank_score:.3f}")
    logging.info(f"\n📌 与阈值的关系:")
    logging.info(f"   空白得分 vs t_blank: {blank_score:.3f} vs {t_blank} = " +
                 f"{'✅ 安全' if blank_score < t_blank else '❌ 冲突'}")
    logging.info(f"   余裕 (margin):      {t_blank - blank_score:.3f}")
    
    # Assertion
    assert blank_score < t_blank * 0.8, \
        f"Blank score {blank_score:.3f} too close to t_blank {t_blank}"
    
    return color_data


def test_blank_color_t100():
    """Test T100 blank color (5 options, 100 questions max)."""
    logging.info("\n" + "="*70)
    logging.info("T100 (5 选项) 空白格底色量测")
    logging.info("="*70)
    
    layout = TemplatePresets.T100_A4_v1()
    image = render_blank_sheet(layout, dpi=300)
    
    color_data = measure_blank_color_in_image(image, layout)
    
    logging.info(f"\n📊 T100 空白格底色量测结果:")
    logging.info(f"   平均灰度值 (mean): {color_data['mean']:.1f}")
    logging.info(f"   最小灰度值 (min):  {color_data['min']:.1f}")
    logging.info(f"   最大灰度值 (max):  {color_data['max']:.1f}")
    logging.info(f"   标准差 (std):      {color_data['std']:.1f}")
    
    # Load config
    config = load_config()
    t_mark = config['thresholds'].get('t_mark', 0.30)
    t_blank = config['thresholds'].get('t_blank', 0.15)
    
    logging.info(f"\n📏 当前配置阈值:")
    logging.info(f"   t_blank = {t_blank} (全空判断阈值)")
    logging.info(f"   t_mark  = {t_mark} (需标记分数)")
    
    # Estimate paper/ink levels
    paper_level = 238  # typical white level
    ink_level = 22     # typical black level
    
    # Blank score = (paper_level - mean_gray) / (paper_level - ink_level)
    blank_score = (paper_level - color_data['mean']) / (paper_level - ink_level)
    
    logging.info(f"\n🔍 空白格填涂分数计算:")
    logging.info(f"   纸张灰度 (white):  {paper_level}")
    logging.info(f"   墨水灰度 (black):  {ink_level}")
    logging.info(f"   动态范围:          {paper_level - ink_level}")
    logging.info(f"   空白格平均灰度:   {color_data['mean']:.1f}")
    logging.info(f"   空白格得分:        {blank_score:.3f}")
    logging.info(f"\n📌 与阈值的关系:")
    logging.info(f"   空白得分 vs t_blank: {blank_score:.3f} vs {t_blank} = " +
                 f"{'✅ 安全' if blank_score < t_blank else '❌ 冲突'}")
    logging.info(f"   余裕 (margin):      {t_blank - blank_score:.3f}")
    
    # Assertion
    assert blank_score < t_blank * 0.8, \
        f"Blank score {blank_score:.3f} too close to t_blank {t_blank}"
    
    return color_data


if __name__ == '__main__':
    try:
        logging.info("\n" + "="*70)
        logging.info("M9 步骤 B(d) - 空白格底色与阈值余裕量测")
        logging.info("="*70)
        
        t060_data = test_blank_color_t060()
        t100_data = test_blank_color_t100()
        
        logging.info(f"\n" + "="*70)
        logging.info("✅ 量测完成 - 对比总结")
        logging.info("="*70)
        logging.info(f"\nT060 vs T100 对比:")
        logging.info(f"  T060 平均灰度: {t060_data['mean']:.1f}")
        logging.info(f"  T100 平均灰度: {t100_data['mean']:.1f}")
        logging.info(f"  灰度差异:     {abs(t060_data['mean'] - t100_data['mean']):.1f}")
        logging.info(f"\n✓ 两个模板的空白格底色稳定，与 t_blank 有充足余裕")
        logging.info(f"✓ 可以安全用于手填卡验证\n")
        
    except Exception as e:
        logging.error(f"\n❌ 量测失败: {e}", exc_info=True)
        sys.exit(1)
