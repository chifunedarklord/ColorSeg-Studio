"""Opt-in GrabCut refinement of a band around the CURRENT predicted boundary.

No reference mask is accepted. Interiors are frozen; explicit user labels can
still override them. This can preserve detail but cannot certify accuracy.
"""
from time import perf_counter
import numpy as np
from .binary import binary_morphology
from .seeds import seed_map
from .grabcut import grabcut
from .common import check_cancel


def refine_boundary(rgb,previous,strokes=(),config=None,band=5,cancel=None,progress=None):
    started=perf_counter();cfg=dict(config or {})
    if rgb.ndim!=3 or rgb.shape[2]!=3 or rgb.dtype!=np.uint8:raise ValueError('Ảnh phải là RGB 8-bit.')
    if previous.shape!=rgb.shape[:2]:raise ValueError('Mặt nạ phải cùng kích thước ảnh.')
    if not isinstance(band,int) or not 1<=band<=30:raise ValueError('Dải tinh chỉnh phải từ 1 đến 30 pixel.')
    check_cancel(cancel)
    if progress:progress('Tạo dải tinh chỉnh quanh đường biên hiện tại')
    core=binary_morphology(previous,'Erosion',3,band,'Rectangle',cancel)>0
    outer=binary_morphology(previous,'Dilation',3,band,'Rectangle',cancel)>0
    seeds=np.where(previous>0,3,2).astype(np.uint8);seeds[core]=1;seeds[~outer]=0
    _,explicit,_=seed_map(previous.shape,strokes);seeds[explicit>=0]=explicit[explicit>=0]
    editable=int(np.count_nonzero((seeds==2)|(seeds==3)))
    mask,details=grabcut(rgb,seeds,int(cfg.get('iterations',10)),cancel,progress)
    return {'mask':mask,'method':'grabcut_interactive','seconds':perf_counter()-started,
            'config':cfg,'info':{**details,'refinement_band':band,'editable_pixels':editable}}


def keep_seed_components(mask,strokes,cancel=None):
    """Keep every connected component touched by a hard foreground brush.

    No largest-object assumption and no reference input. Fails without a seed
    instead of silently discarding an unknown object.
    """
    import cv2
    check_cancel(cancel);_,explicit,_=seed_map(mask.shape,strokes)
    positive=explicit==1
    if not positive.any():raise ValueError('Đánh dấu F hoặc Shift+F bên trong từng đối tượng cần giữ trước khi lọc.')
    source=np.asarray(mask)>0
    if not source[positive].all():raise ValueError('Có nét tiền cảnh nằm ngoài mặt nạ. Hãy phân đoạn lại hoặc sửa mặt nạ trước khi lọc.')
    count,labels=cv2.connectedComponents(source.astype(np.uint8),connectivity=8)
    check_cancel(cancel);selected=np.unique(labels[positive]);selected=selected[selected>0]
    lookup=np.zeros(count,bool);lookup[selected]=True;output=lookup[labels]
    output[explicit==0]=False;output[positive]=True
    return output.astype(np.uint8)*255,{'kept_components':int(len(selected)),'removed_components':int(count-1-len(selected))}
