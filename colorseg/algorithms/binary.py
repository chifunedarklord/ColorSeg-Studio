"""Binary morphology implemented with NumPy, without OpenCV morphology calls.

An erosion is an AND of shifted views; dilation is an OR. The neutral border
is True for erosion and False for dilation, matching OpenCV's default border.
Temporary storage is O(HW), independent of kernel area.
"""
import numpy as np
from .common import check_cancel


def element(kernel,shape='Ellipse'):
    if not isinstance(kernel,int) or kernel<1 or kernel%2==0:raise ValueError('Kernel phải là số lẻ dương.')
    radius=kernel//2
    if shape=='Rectangle':return np.ones((kernel,kernel),bool)
    if shape=='Cross':
        out=np.zeros((kernel,kernel),bool);out[radius,:]=True;out[:,radius]=True;return out
    if shape!='Ellipse':raise ValueError('Hình dạng kernel không hợp lệ.')
    out=np.zeros((kernel,kernel),bool)
    for y in range(kernel):
        half=int(np.rint(radius*np.sqrt(max(0.,1-((y-radius)/radius)**2)))) if radius else 0
        out[y,radius-half:radius+half+1]=True
    return out


def binary_morphology(mask,operation,kernel=3,iterations=1,shape='Ellipse',cancel=None):
    if np.asarray(mask).ndim!=2:raise ValueError('Mặt nạ phải có hai chiều.')
    if not isinstance(iterations,int) or iterations<1:raise ValueError('Số lần lặp phải là số nguyên dương.')
    offsets=np.argwhere(element(kernel,shape)); radius=kernel//2
    source=np.asarray(mask)>0
    def reduce(src,erosion):
        out=src.copy()
        for _ in range(iterations):
            check_cancel(cancel); padded=np.pad(out,radius,constant_values=erosion)
            result=np.full(src.shape,erosion,dtype=bool)
            for y,x in offsets:
                check_cancel(cancel); view=padded[y:y+src.shape[0],x:x+src.shape[1]]
                if erosion:np.logical_and(result,view,out=result)
                else:np.logical_or(result,view,out=result)
            out=result
        return out
    if operation=='Erosion':out=reduce(source,True)
    elif operation=='Dilation':out=reduce(source,False)
    elif operation=='Opening':out=reduce(reduce(source,True),False)
    elif operation=='Closing':out=reduce(reduce(source,False),True)
    elif operation=='Đường biên':out=reduce(source,False)&~reduce(source,True)
    else:raise ValueError('Phép toán hình thái không hợp lệ.')
    return out.astype(np.uint8)*255
