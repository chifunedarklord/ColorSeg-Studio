import cv2
import numpy as np
from .binary import binary_morphology
from .common import check_cancel


def morphology(mask, operation='Opening', kernel=3, iterations=1, shape='Ellipse', threshold=127,cancel=None):
    if kernel<1 or kernel%2==0:raise ValueError('Kernel phải là số lẻ dương.')
    src=(mask>0).astype(np.uint8)*255
    check_cancel(cancel)
    if operation in ('Opening','Closing','Erosion','Dilation','Đường biên'):
        return binary_morphology(src,operation,kernel,iterations,shape,cancel)
    if operation=='Lấp lỗ':
        padded=np.pad(src,1); flood=padded.copy(); cv2.floodFill(flood,None,(0,0),255)
        return (padded | cv2.bitwise_not(flood))[1:-1,1:-1]
    if operation=='Median Filter':
        for _ in range(iterations):
            check_cancel(cancel); src=cv2.medianBlur(src,kernel)
        return src
    if operation=='Gaussian Blur':
        for _ in range(iterations):
            check_cancel(cancel); src=cv2.GaussianBlur(src,(kernel,kernel),0)
        return (src>threshold).astype(np.uint8)*255
    raise ValueError('Phép toán hậu kỳ không hợp lệ.')

