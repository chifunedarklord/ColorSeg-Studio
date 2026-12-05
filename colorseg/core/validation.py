"""Decode and validate projects completely before the live document is replaced."""
import base64
import json
import math
from pathlib import Path
import cv2
import numpy as np
from PySide6.QtGui import QImage
from .constants import METHODS
from .images import load_image


def bounded_int(value,low,high,name):
    if isinstance(value,bool) or not isinstance(value,int) or not low<=value<=high:
        raise ValueError(f'{name} phải là số nguyên từ {low} đến {high}.')
    return value


def validate_config(cfg):
    if not isinstance(cfg,dict):raise ValueError('Cấu hình thuật toán không hợp lệ.')
    for key,low,high in [('iterations',1,100),('k',2,20),('k_iterations',1,200),('refine_band',1,30)]:
        if key in cfg:bounded_int(cfg[key],low,high,key)
    for key,allowed in [('space',{'RGB','HSV','Lab'}),('initialization',{'K-Means++','Ngẫu nhiên'}),('channel',{'Grayscale','HSV · V','Lab · L'})]:
        if key in cfg and cfg[key] not in allowed:raise ValueError('Cấu hình '+key+' không hợp lệ.')
    for key in ['invert','auto_polarity']:
        if key in cfg and not isinstance(cfg[key],bool):raise ValueError('Cấu hình '+key+' không hợp lệ.')


def decode_mask(value,shape,binary=False):
    try:
        raw=base64.b64decode(value,validate=True)
        result=cv2.imdecode(np.frombuffer(raw,np.uint8),cv2.IMREAD_GRAYSCALE)
    except Exception as exc:raise ValueError('Không đọc được mặt nạ trong dự án.') from exc
    if result is None or result.shape!=shape:raise ValueError('Mặt nạ dự án không cùng kích thước ảnh.')
    if binary and not np.isin(result,[0,255]).all():raise ValueError('Mặt nạ phân đoạn phải là ảnh nhị phân 0/255.')
    return result


def validate_strokes(strokes):
    if not isinstance(strokes,list) or len(strokes)>200000:raise ValueError('Danh sách nét đánh dấu không hợp lệ.')
    for stroke in strokes:
        if not isinstance(stroke,list) or len(stroke)!=3:raise ValueError('Nét đánh dấu không hợp lệ.')
        kind,points,size=stroke
        if kind not in ['rectangle','polygon_fg','fg','bg','pfg','pbg','mask_fg','mask_bg','eraser']:raise ValueError('Loại công cụ không hợp lệ.')
        if kind=='polygon_fg' and len(points)<3:raise ValueError('Đa giác cần ít nhất 3 điểm.')
        bounded_int(size,1,120,'Cỡ bút')
        if not isinstance(points,list) or not points:raise ValueError('Nét đánh dấu không có tọa độ.')
        for point in points:
            if not isinstance(point,list) or len(point)!=2 or any(not isinstance(v,(int,float)) or not math.isfinite(v) or abs(v)>1e7 for v in point):raise ValueError('Tọa độ đánh dấu không hợp lệ.')


def validate_result(result,shape):
    if not isinstance(result,dict) or result.get('method') not in METHODS:raise ValueError('Kết quả thuật toán không hợp lệ.')
    seconds=result.get('seconds')
    if not isinstance(seconds,(int,float)) or not math.isfinite(seconds) or seconds<0:raise ValueError('Thời gian xử lý không hợp lệ.')
    validate_config(result.get('config',{}))
    if 'time' in result and not isinstance(result['time'],str):raise ValueError('Thời điểm lịch sử không hợp lệ.')
    if not isinstance(result.get('post_steps',[]),list) or not all(isinstance(v,str) for v in result.get('post_steps',[])):raise ValueError('Lịch sử hậu kỳ không hợp lệ.')
    info=result.get('info',{})
    if not isinstance(info,dict) or any(not isinstance(value,(str,int,float,bool)) or isinstance(value,float) and not math.isfinite(value) for value in info.values()):raise ValueError('Thông tin lần chạy trong dự án không hợp lệ.')
    if 'auto_method' in info:
        if info['auto_method'] not in ('otsu','kmeans','grabcut_rect') or not isinstance(info.get('auto_reason'),str):
            raise ValueError('Thông tin tự động chọn phương pháp không hợp lệ.')
    signature=result.get('input_signature')
    if signature is not None and (not isinstance(signature,str) or len(signature)!=64 or any(c not in '0123456789abcdef' for c in signature)):raise ValueError('Dấu vân tay đầu vào không hợp lệ.')
    for key in ['mask','post_mask','post_base_mask']:
        if key in result:decode_mask(result[key],shape,True)
    if 'mask' not in result or 'post_mask' not in result:raise ValueError('Dự án thiếu mặt nạ kết quả.')


def read_project(path):
    path=Path(path)
    if path.stat().st_size>256*1024*1024:raise ValueError('Tệp dự án vượt giới hạn 256 MB.')
    data=json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(data,dict) or data.get('version') not in (1,2):raise ValueError('Phiên bản dự án không được hỗ trợ.')
    if data.get('image_data'):
        try:image=QImage.fromData(base64.b64decode(data['image_data'],validate=True))
        except Exception as exc:raise ValueError('Dữ liệu ảnh dự án không hợp lệ.') from exc
    elif data.get('image'):image=load_image(data['image'])
    else:raise ValueError('Dự án không có ảnh đầu vào.')
    if image.isNull():raise ValueError('Không đọc được ảnh trong dự án.')
    if image.width()*image.height()>50_000_000:raise ValueError('Ảnh vượt giới hạn 50 triệu pixel.')
    if data.get('image') is not None and not isinstance(data['image'],str):raise ValueError('Đường dẫn ảnh không hợp lệ.')
    shape=(image.height(),image.width())
    bounded_int(data.get('iterations',10),1,100,'Số vòng lặp')
    bounded_int(data.get('clusters',5),2,20,'Số cụm')
    bounded_int(data.get('method_index',0),0,len(METHODS)-1,'Phương pháp')
    validate_config(data.get('settings',{}))
    evaluation=data.get('evaluation',{})
    if not isinstance(evaluation,dict) or not isinstance(evaluation.get('ignore_boundary',False),bool):raise ValueError('Cấu hình đánh giá không hợp lệ.')
    validate_strokes(data.get('strokes',[]))
    post=data.get('post_settings',{})
    if not isinstance(post,dict) or not isinstance(post.get('protect_seeds',True),bool):raise ValueError('Cấu hình hậu kỳ không hợp lệ.')
    if post.get('operation','Opening') not in ['Opening','Closing','Erosion','Dilation','Lấp lỗ','Median Filter','Gaussian Blur','Đường biên']:raise ValueError('Phép hậu kỳ không hợp lệ.')
    if post.get('shape','Ellipse') not in ['Ellipse','Rectangle','Cross']:raise ValueError('Hình kernel không hợp lệ.')
    for key,low,high in [('kernel_index',0,2),('iterations',1,20),('threshold',0,255)]:
        if key in post:bounded_int(post[key],low,high,key)
    if data.get('reference_data'):decode_mask(data['reference_data'],shape)
    if data.get('result'):validate_result(data['result'],shape)
    history=data.get('history',[])
    if not isinstance(history,list) or len(history)>12:raise ValueError('Lịch sử dự án không hợp lệ.')
    for item in history:
        validate_result(item,shape); validate_strokes(item.get('strokes',[]))
    return data,image
