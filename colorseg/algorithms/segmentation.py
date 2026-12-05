from time import perf_counter
import cv2
import numpy as np
from .common import check_cancel
from .kmeans import kmeans
from .otsu import otsu
from .grabcut import grabcut
from .seeds import seed_map, border_pixels, choose_clusters, apply_explicit
from .refinement import keep_seed_components


def segment(rgb, method='grabcut_rect', strokes=(), config=None, previous=None, cancel=None, progress=None):
    cfg=config or {}; start=perf_counter()
    if rgb.ndim!=3 or rgb.shape[2]!=3 or rgb.dtype!=np.uint8:raise ValueError('Ảnh phải có 3 kênh RGB 8-bit.')
    h,w=rgb.shape[:2]
    if previous is not None and previous.shape!=(h,w):raise ValueError('Mặt nạ trước đó không cùng kích thước ảnh.')
    if min(h,w)<3:raise ValueError('Ảnh phải có kích thước ít nhất 3 × 3.')
    if progress:progress('Chuẩn bị ảnh và vùng đánh dấu')
    check_cancel(cancel)
    if method=='auto':
        from .automatic import choose_method
        selected,reason,overrides=choose_method(rgb)
        automatic_strokes=list(strokes)
        _,labels,roi=seed_map((h,w),automatic_strokes)
        if np.any(labels>=0):
            selected='grabcut_rect';overrides={};reason='Có đánh dấu của bạn; dùng GrabCut để giữ hướng dẫn tiền cảnh/nền.'
        inferred_roi=False
        if selected=='grabcut_rect' and roi is None and not np.any(labels==1):
            left,top=max(1,int(w*.05)),max(1,int(h*.05))
            automatic_strokes.insert(0,('rectangle',[(left,top),(w-left,h-top)],1))
            inferred_roi=True
        if progress:progress('Tự động chọn: '+selected+' · '+reason)
        result=segment(rgb,selected,automatic_strokes,{**cfg,**overrides},previous,cancel,progress)
        result['info'].update(auto_method=selected,auto_reason=reason,auto_roi=inferred_roi)
        for key,value in overrides.items():result['info']['auto_'+key]=value
        result['method']='auto';result['config']=dict(cfg);result['seconds']=perf_counter()-start
        return result
    seeds,explicit,rect=seed_map((h,w),strokes)
    info={}; mask=None
    if method=='painted_region':
        if not np.any(explicit==1):
            raise ValueError('Hãy tô xanh (F) phần ảnh cần giữ. Chế độ này chỉ giữ đúng vùng tô xanh chắc chắn.')
        mask=np.where(explicit==1,255,0).astype(np.uint8)
        info['selection']='Chỉ giữ vùng tô xanh, không tự mở rộng'
    if method in ('kmeans','hybrid_kmeans'):
        labels,palette,inertia=kmeans(rgb,int(cfg.get('k',5)),cfg.get('space','RGB'),int(cfg.get('k_iterations',60)),cfg.get('initialization','K-Means++'),cancel,progress)
        mask=choose_clusters(labels,explicit)
        info.update(labels=labels,palette=palette,inertia=inertia,cluster_image=palette[labels])
    elif method in ('otsu','hybrid_otsu'):
        channel=cfg.get('channel','Grayscale')
        gray=(cv2.cvtColor(rgb,cv2.COLOR_RGB2HSV)[...,2] if channel=='HSV · V' else cv2.cvtColor(rgb,cv2.COLOR_RGB2LAB)[...,0] if channel=='Lab · L' else cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY))
        mask,threshold,hist=otsu(gray); info.update(threshold=threshold,histogram=hist)
        if cfg.get('invert',False):mask=255-mask
        elif cfg.get('auto_polarity',True):
            known=(explicit==0)|(explicit==1)
            if known.any():
                agreement=np.mean((mask[known]>0)==(explicit[known]==1))
                if agreement<.5:mask=255-mask
            elif np.mean(mask[border_pixels(mask.shape)]>0)>.5:mask=255-mask
    if method.startswith('grabcut') or method.startswith('hybrid'):
        if method=='grabcut_rect' and rect is None:
            if not np.any(explicit==1):
                raise ValueError('Hãy khoanh vùng đối tượng hoặc đánh dấu tiền cảnh trước khi chạy. Ứng dụng không tự cắt vùng biên ảnh.')
            info['initialization']='Khởi tạo bằng nét tiền cảnh và nền'
        if method=='grabcut_interactive':
            if previous is not None:
                seeds=np.where(previous>0,3,2).astype(np.uint8)
            elif rect is None and not np.any(explicit==1):
                raise ValueError('Hãy khoanh vùng hoặc đánh dấu tiền cảnh trước khi chạy GrabCut tương tác.')
        if method in ('grabcut_rect','grabcut_interactive') and rect is None and previous is None and np.any(explicit==1):
            # A soft envelope expands the foreground training region around user strokes.
            # It never forces the outside or the image border to background.
            ys,xs=np.where(explicit==1)
            mx=max(4,int(w*.1),int((xs.max()-xs.min())*.25)); my=max(4,int(h*.1),int((ys.max()-ys.min())*.25))
            x0,x1=max(0,int(xs.min())-mx),min(w,int(xs.max())+mx+1)
            y0,y1=max(0,int(ys.min())-my),min(h,int(ys.max())+my+1)
            # A broad stroke can make the padded bounding box cover the image.
            # In that case train foreground from the strokes themselves and
            # leave unpainted pixels as probable background (never hard BG).
            if h*w-(y1-y0)*(x1-x0)>=5:
                seeds[y0:y1,x0:x1]=3
                info['initialization']='Vùng tiền cảnh có khả năng quanh nét đánh dấu, không cắt ảnh'
            else:
                info['initialization']='Nét tiền cảnh và vùng chưa tô làm nền có khả năng'
        if mask is not None:
            seeds=np.where(mask>0,3,2).astype(np.uint8)
        if rect and method.startswith('hybrid'):
            x,y,rw,rh=rect; outside=np.ones((h,w),bool); outside[y:y+rh,x:x+rw]=False; seeds[outside]=0
        seeds[explicit>=0]=explicit[explicit>=0]
        if not np.any((seeds==1)|(seeds==3)) or not np.any((seeds==0)|(seeds==2)):
            raise ValueError('Cần có cả vùng tiền cảnh và nền. Hãy chỉnh vùng khoanh hoặc nét đánh dấu.')
        mask,details=grabcut(rgb,seeds,int(cfg.get('iterations',10)),cancel,progress); info.update(details)
    if mask is None:raise ValueError('Phương pháp không được hỗ trợ.')
    mask=apply_explicit(mask,explicit)
    # A rectangle limits the target region for automatic algorithms too.
    if rect and method in ('kmeans','otsu','hybrid_kmeans','hybrid_otsu'):
        roi=np.zeros((h,w),bool); x,y,rw,rh=rect; roi[y:y+rh,x:x+rw]=True; mask[~roi & (explicit!=1)]=0
    # Colour models can select other, disconnected objects of the same colour.
    # Hard foreground strokes identify which components the user wants to keep.
    # Do not guess a target when only a rectangle/probable labels are supplied.
    if np.any(explicit==1):
        mask,selection=keep_seed_components(mask,strokes,cancel)
        info.update(selection)
    check_cancel(cancel)
    return {'mask':mask,'method':method,'seconds':perf_counter()-start,'info':info,'config':dict(cfg)}

