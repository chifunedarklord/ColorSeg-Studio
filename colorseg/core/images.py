import numpy as np
from PySide6.QtGui import QImage, QImageReader

def image_array(image):
    q=image.convertToFormat(QImage.Format.Format_RGB888)
    return np.frombuffer(q.constBits(),np.uint8).reshape(q.height(),q.bytesPerLine())[:,:q.width()*3].reshape(q.height(),q.width(),3).copy()


def array_image(array):
    array=np.ascontiguousarray(array,dtype=np.uint8)
    if array.ndim==2:return QImage(array.data,array.shape[1],array.shape[0],array.strides[0],QImage.Format.Format_Grayscale8).copy()
    return QImage(array.data,array.shape[1],array.shape[0],array.strides[0],QImage.Format.Format_RGBA8888 if array.shape[2]==4 else QImage.Format.Format_RGB888).copy()


def load_image(path):
    reader=QImageReader(str(path)); reader.setAutoTransform(True)
    size=reader.size()
    if size.width()*size.height()>50_000_000:raise ValueError('Ảnh vượt giới hạn 50 triệu pixel.')
    image=reader.read()
    if image.isNull():raise ValueError('Không đọc được ảnh: '+reader.errorString())
    return image


def read_rgb(path):
    return image_array(load_image(path))


def rgba(rgb,mask):return np.dstack((rgb,mask))



def cutout_image(image,mask):
    original=image.convertToFormat(QImage.Format.Format_RGBA8888)
    pixels=np.frombuffer(original.constBits(),np.uint8).reshape(original.height(),original.bytesPerLine())[:,:original.width()*4].reshape(original.height(),original.width(),4).copy()
    pixels[...,3]=((pixels[...,3].astype(np.uint16)*mask.astype(np.uint16))//255).astype(np.uint8)
    return array_image(pixels)
