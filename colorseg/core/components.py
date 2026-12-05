"""Connected-object extraction without resizing or changing foreground colors."""
import cv2
import numpy as np


def object_regions(mask,min_area=25):
    count,labels,stats,_=cv2.connectedComponentsWithStats((mask>0).astype(np.uint8),8)
    for index in range(1,count):
        x,y,width,height,area=map(int,stats[index])
        if area>=min_area:
            yield (x,y,width,height),area,(labels[y:y+height,x:x+width]==index).astype(np.uint8)*255
