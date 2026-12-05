"""OpenCV GrabCut optimization with cancellation between iterations."""
import cv2
import numpy as np
from .common import check_cancel


def grabcut(rgb,seeds,iterations=10,cancel=None,progress=None):
    foreground=(seeds==1)|(seeds==3)
    background=(seeds==0)|(seeds==2)
    if foreground.sum()<5 or background.sum()<5:
        raise ValueError('GrabCut cần ít nhất 5 pixel cho mỗi nhóm tiền cảnh và nền. Hãy khoanh vùng hoặc bổ sung nét đánh dấu.')
    if not 1<=iterations<=100:raise ValueError('Số vòng lặp GrabCut phải từ 1 đến 100.')
    bgr=cv2.cvtColor(rgb,cv2.COLOR_RGB2BGR)
    bg_model=np.zeros((1,65),np.float64); fg_model=np.zeros((1,65),np.float64)
    cv2.setRNGSeed(42)
    previous=None; stable=0; count=0
    for step in range(iterations):
        check_cancel(cancel)
        if progress:progress(f'GrabCut: vòng {step+1}/{iterations}')
        cv2.grabCut(bgr,seeds,None,bg_model,fg_model,1,cv2.GC_INIT_WITH_MASK if step==0 else cv2.GC_EVAL)
        count=step+1; binary=(seeds==1)|(seeds==3)
        stable=stable+1 if previous is not None and np.array_equal(binary,previous) else 0
        previous=binary.copy()
        if stable>=3:break
    check_cancel(cancel)
    return np.where((seeds==1)|(seeds==3),255,0).astype(np.uint8),{'actual_iterations':count,'stable_mask':stable>=3}
