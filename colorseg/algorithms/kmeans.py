"""Full-resolution Lloyd K-Means with bounded working memory."""
import cv2
import numpy as np
from .common import check_cancel


def kmeans(rgb, k=5, space='RGB', iterations=60, initialization='K-Means++', cancel=None, progress=None):
    converted=cv2.cvtColor(rgb,{'HSV':cv2.COLOR_RGB2HSV,'Lab':cv2.COLOR_RGB2LAB}[space]) if space!='RGB' else rgb
    if space=='HSV':
        hsv=converted.astype(np.float32); theta=hsv[...,0]*(2*np.pi/180)
        converted=np.stack([np.cos(theta)*hsv[...,1],np.sin(theta)*hsv[...,1],hsv[...,2]],axis=-1)
    pixels=converted.reshape(-1,3).astype(np.float32)
    if not 2<=k<=min(20,len(pixels)):raise ValueError('Số cụm K phải từ 2 đến 20 và không vượt số pixel.')
    rng=np.random.default_rng(42)
    # Only initialization samples pixels; every Lloyd update uses ALL pixels.
    initial=pixels[rng.choice(len(pixels),min(65536,len(pixels)),replace=False)]
    if initialization=='Ngẫu nhiên':centers=initial[rng.choice(len(initial),k,replace=False)].copy()
    else:
        centers=[initial[rng.integers(len(initial))]]; closest=np.full(len(initial),np.inf)
        while len(centers)<k:
            check_cancel(cancel); closest=np.minimum(closest,((initial-centers[-1])**2).sum(axis=1))
            weights=closest.astype(np.float64); total=weights.sum()
            index=rng.choice(len(initial),p=weights/total) if total>0 else rng.integers(len(initial))
            centers.append(initial[index])
        centers=np.array(centers,np.float32)
    labels=np.empty(len(pixels),np.int32); inertia=[]
    for iteration in range(iterations):
        sums=np.zeros((k,3),np.float64); counts=np.zeros(k,np.int64); energy=0.
        for start in range(0,len(pixels),32768):
            check_cancel(cancel); block=pixels[start:start+32768]
            distances=((block[:,None,:]-centers[None,:,:])**2).sum(axis=2)
            assigned=distances.argmin(axis=1); labels[start:start+len(block)]=assigned
            energy+=float(distances[np.arange(len(block)),assigned].sum(dtype=np.float64))
            counts+=np.bincount(assigned,minlength=k)
            for channel in range(3):sums[:,channel]+=np.bincount(assigned,weights=block[:,channel],minlength=k)
        inertia.append(energy)
        updated=centers.copy(); nonempty=counts>0; updated[nonempty]=sums[nonempty]/counts[nonempty,None]
        if progress:progress(f'K-Means toàn bộ ảnh: vòng {iteration+1}/{iterations}')
        converged=np.max(np.abs(updated-centers))<=.01
        centers=updated
        if converged:break
    # Always assign once more using final centers, including iteration-limit termination.
    for start in range(0,len(pixels),32768):
        check_cancel(cancel); block=pixels[start:start+32768]
        labels[start:start+len(block)]=((block[:,None,:]-centers[None,:,:])**2).sum(axis=2).argmin(axis=1)
    labels=labels.reshape(rgb.shape[:2])
    palette=np.array([np.rint(rgb[labels==j].mean(axis=0)) if np.any(labels==j) else [0,0,0] for j in range(k)],np.uint8)
    return labels,palette,inertia
