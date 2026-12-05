METHODS=['grabcut_rect','grabcut_interactive','kmeans','otsu','hybrid_kmeans','hybrid_otsu','painted_region','auto']

NAMES={'grabcut_rect':'GrabCut · Khoanh vùng','grabcut_interactive':'GrabCut · Tương tác','kmeans':'K-Means','otsu':'Otsu','hybrid_kmeans':'K-Means → GrabCut','hybrid_otsu':'Otsu → GrabCut','grabcut_post':'GrabCut + hậu kỳ'}
NAMES['painted_region']='Chỉ giữ vùng tô xanh'
NAMES['auto']='Tự động chọn'

SCORES=['IoU','Dice','Precision','Recall','Accuracy','F1']


SCORE_LABELS={
    'IoU':'Độ chồng khớp vùng (IoU)',
    'Dice':'Độ tương đồng mặt nạ (Dice)',
    'Precision':'Độ chính xác tiền cảnh (Precision)',
    'Recall':'Độ bao phủ tiền cảnh (Recall)',
    'Accuracy':'Tỷ lệ điểm ảnh đúng (Accuracy)',
    'F1':'Trung bình điều hòa (F1)',
}
SCORE_FORMULAS={
    'IoU':'TP / (TP + FP + FN)',
    'Dice':'2 × TP / (2 × TP + FP + FN)',
    'Precision':'TP / (TP + FP)',
    'Recall':'TP / (TP + FN)',
    'Accuracy':'(TP + TN) / (TP + FP + FN + TN)',
    'F1':'2 × TP / (2 × TP + FP + FN)',
}
