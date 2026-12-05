import cv2
import numpy as np


def seed_map(shape, strokes):
    """Latest rectangle is the ROI; subsequent brush values override seeds."""
    h,w = shape
    rectangle = None
    for kind,points,size in strokes:
        if kind=='rectangle' and len(points)>=2:
            x0,y0 = points[0]; x1,y1 = points[-1]
            left,right = sorted((int(x0),int(x1))); top,bottom = sorted((int(y0),int(y1)))
            left,right = max(0,left),min(w,right); top,bottom = max(0,top),min(h,bottom)
            if right-left>=2 and bottom-top>=2: rectangle = (left,top,right-left,bottom-top)
    seeds = np.full((h,w), cv2.GC_PR_BGD, np.uint8)
    if rectangle:
        x,y,rw,rh=rectangle; seeds[:]=cv2.GC_BGD; seeds[y:y+rh,x:x+rw]=cv2.GC_PR_FGD
    explicit = np.full((h,w), -1, np.int8)
    values={'bg':0,'fg':1,'polygon_fg':1,'pbg':2,'pfg':3,'mask_fg':1,'mask_bg':0}
    for kind,points,size in strokes:
        if (kind not in values and kind!='eraser') or not points:continue
        layer = np.zeros((h,w),np.uint8)
        pts = np.floor(points).astype(np.int32)
        if kind=='polygon_fg':
            if len(pts)>=3:
                cv2.fillPoly(layer,[pts],255)
                explicit[layer>0]=1
            continue
        cv2.circle(layer,tuple(pts[0]),max(0,int(size)//2),255,-1)
        if len(pts)>1:
            cv2.polylines(layer,[pts],False,255,max(1,int(size)),cv2.LINE_8)
            for point in pts[1:]:cv2.circle(layer,tuple(point),max(0,int(size)//2),255,-1)
        explicit[layer>0]=-1 if kind=='eraser' else values[kind]
    seeds[explicit>=0]=explicit[explicit>=0]
    return seeds, explicit, rectangle



def border_pixels(shape):
    h,w=shape; edge=np.zeros((h,w),bool); n=max(1,round(min(h,w)*.025))
    edge[:n]=True; edge[-n:]=True; edge[:,:n]=True; edge[:,-n:]=True
    return edge



def choose_clusters(labels, explicit):
    k=int(labels.max())+1
    positive=(explicit==1)|(explicit==3); negative=(explicit==0)|(explicit==2)
    if positive.any():
        positive_count=np.bincount(labels[positive],minlength=k).astype(float)/positive.sum()
        negative_count=np.bincount(labels[negative],minlength=k).astype(float)/max(1,negative.sum())
        selected=np.flatnonzero((positive_count>0)&(positive_count>=negative_count))
        return np.isin(labels,selected).astype(np.uint8)*255
    edges=border_pixels(labels.shape)
    counts=np.bincount(labels[edges],minlength=k)
    populations=np.bincount(labels.ravel(),minlength=k)
    border_fraction=counts/np.maximum(populations,1)
    background=int(np.argmax(counts))
    selected=[j for j in range(k) if j!=background and border_fraction[j] < .5]
    if negative.any():selected=[j for j in selected if np.mean(labels[negative]==j)<.5]
    return np.isin(labels,selected).astype(np.uint8)*255



def apply_explicit(mask, explicit):
    mask=mask.copy(); mask[explicit==1]=255; mask[explicit==0]=0
    return mask



def manual_edits(mask, strokes):
    """Apply only the dedicated binary-mask paint tools, in chronological order."""
    selected=[s for s in strokes if s[0] in ('mask_fg','mask_bg','eraser')]
    if not selected:return mask.copy()
    _,explicit,_=seed_map(mask.shape,selected)
    return apply_explicit(mask,explicit)
