"""Deterministic image-feature routing, without semantic recognition or GT."""
import cv2
import numpy as np
from .otsu import otsu
from .seeds import border_pixels


def choose_method(rgb):
    h,w=rgb.shape[:2]
    scale=min(1.,192/max(h,w))
    sample=cv2.resize(rgb,(max(3,round(w*scale)),max(3,round(h*scale))),interpolation=cv2.INTER_AREA)
    gray=cv2.cvtColor(sample,cv2.COLOR_RGB2GRAY)
    mask,threshold,_=otsu(gray)
    bright=mask>0;weight=float(bright.mean());variance=float(gray.var())
    separation=0.
    if 0<weight<1 and variance>0:
        separation=weight*(1-weight)*(float(gray[bright].mean())-float(gray[~bright].mean()))**2/variance
    edge=border_pixels(gray.shape)
    foreground=~bright if bright[edge].mean()>.5 else bright
    fraction=float(foreground.mean())
    # Strong bimodality and a consistent border support a brightness threshold.
    border_agreement=max(float(bright[edge].mean()),float((~bright)[edge].mean()))
    if separation>=.92 and .015<=fraction<=.75 and border_agreement>=.95:
        return 'otsu','Độ sáng tách thành hai nhóm rõ, vùng biên tương đối đồng nhất.',{}
    bins=(sample//32).reshape(-1,3)
    _,counts=np.unique(bins,axis=0,return_counts=True)
    counts=np.sort(counts)[::-1];coverage=float(counts[:6].sum()/counts.sum())
    chroma=float(np.mean(np.ptp(sample.astype(np.int16),axis=2)))
    if coverage>=.97 and 2<=len(counts)<=12 and chroma>=20:
        return 'kmeans','Ảnh có ít nhóm màu nổi bật; thử phân cụm màu.',{'k':min(6,max(2,len(counts))),'space':'Lab'}
    return 'grabcut_rect','Màu hoặc nền phức tạp; dùng GrabCut với vùng khoanh để phân đoạn.',{}
