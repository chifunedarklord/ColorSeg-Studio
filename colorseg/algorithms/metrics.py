import numpy as np


def metrics(prediction, reference, ignore_value=None):
    prediction=np.asarray(prediction); reference=np.asarray(reference)
    if prediction.ndim!=2 or reference.ndim!=2:raise ValueError('Mặt nạ đánh giá phải là mảng hai chiều.')
    if not np.isfinite(prediction).all() or not np.isfinite(reference).all():raise ValueError('Mặt nạ chứa giá trị không hữu hạn.')
    if prediction.shape!=reference.shape:raise ValueError('Mặt nạ tham chiếu phải cùng kích thước với ảnh đầu vào.')
    valid=np.ones(reference.shape,bool) if ignore_value is None else reference!=ignore_value
    if not valid.any():raise ValueError('Tham chiếu không có pixel hợp lệ để đánh giá.')
    p=(prediction>0)[valid]; r=(reference>127)[valid]
    tp=int(np.count_nonzero(p&r)); fp=int(np.count_nonzero(p&~r)); fn=int(np.count_nonzero(~p&r)); tn=int(np.count_nonzero(~p&~r))
    # Empty masks agree perfectly; undefined precision/recall use 1 only if both sets empty.
    both_empty=not p.any() and not r.any()
    precision=tp/(tp+fp) if tp+fp else float(both_empty)
    recall=tp/(tp+fn) if tp+fn else float(both_empty)
    return {'IoU':tp/(tp+fp+fn) if tp+fp+fn else 1.,'Dice':2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 1.,'Precision':precision,'Recall':recall,'Accuracy':(tp+tn)/p.size,'F1':2*precision*recall/(precision+recall) if precision+recall else 0.,'TP':tp,'FP':fp,'FN':fn,'TN':tn,'Pixels':int(valid.sum())}

