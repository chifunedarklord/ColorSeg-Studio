"""Reproducible topic-27 ablations. References are read ONLY for scoring.

All conditions are retained, including errors and worsening postprocessing.
The whole bundle is published by renaming a temporary sibling directory.
"""
import csv
import hashlib
import json
import shutil
import tempfile
from datetime import datetime
from pathlib import Path
from time import perf_counter
import cv2
import numpy as np
from ..algorithms import segment,morphology,metrics,check_cancel,Cancelled
from ..algorithms.refinement import refine_boundary
from .images import read_rgb


REGIONS=[('Trung tâm 60%',.2,.2,.8,.8),('Trung tâm 80%',.1,.1,.9,.9),
         ('Trung tâm 96%',.02,.02,.98,.98),('Lệch trái',.02,.15,.75,.9),('Lệch phải, vùng 40%',.35,.25,.75,.8)]
CENTRAL_REGION=('Trung tâm 90%',.05,.05,.95,.95)


def reference_index(directory):
    result={}
    if not directory:return result
    for path in sorted(Path(directory).iterdir()):
        if path.suffix.lower() not in ('.png','.jpg','.jpeg','.bmp'):continue
        key=path.stem.casefold()
        if key in result:raise ValueError('Có nhiều tham chiếu cùng tên: '+path.stem)
        result[key]=path
    return result


def summarize(rows,target=.99):
    summaries=[]
    for stage in dict.fromkeys(r['stage'] for r in rows):
        group=[r for r in rows if r['stage']==stage]
        scored=[r for r in group if isinstance(r.get('IoU'),(int,float))]
        summaries.append({'stage':stage,'runs':len(group),'scored':len(scored),
            'failed':sum(r['status']=='Lỗi' for r in group),'passed_99':sum(r['IoU']>=target for r in scored),
            'mean_IoU':float(np.mean([r['IoU'] for r in scored])) if scored else None,
            'min_IoU':min((r['IoU'] for r in scored),default=None),
            'mean_Dice':float(np.mean([r['Dice'] for r in scored])) if scored else None})
    return summaries


def experiment_bundle(output_root,paths,config,reference_directory=None,refine=False,band=5,cancel=None,progress=None,ignore_value=None,regions=None):
    paths=[Path(p) for p in paths]
    if not paths:raise ValueError('Cần ít nhất một ảnh để khảo sát.')
    regions=list(REGIONS if regions is None else regions)
    if not regions or any(region not in [CENTRAL_REGION,*REGIONS] for region in regions):
        raise ValueError('Vùng khảo sát không hợp lệ.')
    refs=reference_index(reference_directory);cfg=dict(config)
    root=Path(output_root);root.mkdir(parents=True,exist_ok=True)
    temporary=Path(tempfile.mkdtemp(prefix='.colorseg-de27-',dir=root))
    target=root/('colorseg-de27-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
    rows=[];sources=[]
    def save(path,data):
        check_cancel(cancel)
        ok,buffer=cv2.imencode('.png',data,[cv2.IMWRITE_PNG_COMPRESSION,1])
        if not ok:raise OSError('Không mã hóa được minh chứng PNG.')
        path.write_bytes(buffer.tobytes())
    def record(result,reference,path,region,roi,stage,folder,seconds):
        mask=result['mask'];save(folder/(stage+'.png'),mask)
        cutout=cv2.cvtColor(rgb,cv2.COLOR_RGB2BGRA)
        cutout[...,3]=mask
        cutout_path=folder/(stage+'-ket-qua.png')
        save(cutout_path,cutout)
        row={'image':path.name,'method':'GrabCut','region':region,'roi':list(roi),'stage':stage,
             'seconds':seconds,'status':'Đã chạy','IoU':'','Dice':'','target_99':'Chưa đánh giá',
             'changed_pixels':int(np.count_nonzero(mask!=result.get('baseline',mask))),
             'mask_file':str((folder/(stage+'.png')).relative_to(temporary)),
             'source_file':str(source_snapshot.relative_to(temporary)),
             'cutout_file':str(cutout_path.relative_to(temporary))}
        if reference is not None:
            try:
                row.update(metrics(mask,reference,ignore_value));row['target_99']='Đạt' if row['IoU']>=.99 else 'Chưa đạt'
            except ValueError as exc:row['status']='Lỗi';row['error']=str(exc)
        else:row['status']='Không có tham chiếu'
        rows.append(row)
    try:
        for index,path in enumerate(paths):
            check_cancel(cancel);rgb=read_rgb(path);h,w=rgb.shape[:2]
            source_snapshot=temporary/f'{index+1:03d}'/'anh-goc.png'
            source_snapshot.parent.mkdir(parents=True,exist_ok=True)
            save(source_snapshot,cv2.cvtColor(rgb,cv2.COLOR_RGB2BGR))
            reference_path=refs.get(path.stem.casefold());reference=None
            if reference_path:
                # Evaluation protocol is explicit for this bundled iSeg/trimap experiment.
                reference=cv2.cvtColor(read_rgb(reference_path),cv2.COLOR_RGB2GRAY)
            sources.append({'image':str(path.resolve()),'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
                'reference':str(reference_path.resolve()) if reference_path else None,
                'reference_sha256':hashlib.sha256(reference_path.read_bytes()).hexdigest() if reference_path else None})
            for region_index,(name,x0,y0,x1,y1) in enumerate(regions):
                check_cancel(cancel)
                if progress:progress(f'Khảo sát đề 27: ảnh {index+1}/{len(paths)} · {name}')
                left,top,right,bottom=int(x0*w),int(y0*h),int(x1*w),int(y1*h)
                roi=(left,top,right-left,bottom-top);strokes=[('rectangle',[(left,top),(right,bottom)],1)]
                folder=temporary/f'{index+1:03d}'/f'roi-{region_index+1}';folder.mkdir(parents=True)
                overlay=cv2.cvtColor(rgb,cv2.COLOR_RGB2BGR);cv2.rectangle(overlay,(left,top),(right-1,bottom-1),(70,210,240),1);save(folder/'vung-khoi-tao.png',overlay)
                try:
                    def stage_progress(message):
                        if progress:progress(f'Ảnh {index+1}/{len(paths)} · Vùng {region_index+1}/{len(regions)} · {path.name} · {message}')
                    result=segment(rgb,'grabcut_rect',strokes,cfg,cancel=cancel,progress=stage_progress)
                except Cancelled:raise
                except Exception as exc:
                    check_cancel(cancel)
                    rows.append({'image':path.name,'method':'GrabCut','region':name,'roi':list(roi),
                        'stage':'raw','status':'Lỗi','error':str(exc),'IoU':'','Dice':'','target_99':'Chưa đánh giá'})
                    continue
                baseline=result['mask'];record(result,reference,path,name,roi,'raw',folder,result['seconds'])
                for stage,operation in [('opening','Opening'),('closing','Closing')]:
                    check_cancel(cancel);started=perf_counter();mask=morphology(baseline,operation,3,1,'Ellipse',cancel=cancel)
                    record({'mask':mask,'baseline':baseline},reference,path,name,roi,stage,folder,perf_counter()-started)
                if refine:
                    refined=refine_boundary(rgb,baseline,strokes,cfg,band,cancel,stage_progress)
                    record({**refined,'baseline':baseline},reference,path,name,roi,'boundary',folder,refined['seconds'])
        payload={'schema':2,'created':datetime.now().isoformat(),'target':{'metric':'IoU','threshold':.99,'scope':'từng ảnh và từng điều kiện'},
            'protocol':'Explicit image-relative rectangles recorded in regions, no reference-based initialization or parameter selection. Reference >127; ignore_value is recorded separately. Raw vs Opening3x3 and Closing3x3 independently. No selection of best score. Development data, not independent holdout.',
            'regions':[list(region) for region in regions],
            'postprocessing':{'kernel':3,'shape':'Ellipse','iterations':1,'implementation':'NumPy self-implemented'},
            'config':cfg,'refine':refine,'band':band,'timing':'raw/boundary: algorithm seconds; opening/closing: postprocessing seconds only',
            'ignore_value':ignore_value,'expected_raw_runs':len(paths)*len(regions),'versions':{'opencv':cv2.__version__,'numpy':np.__version__},'sources':sources,'summary':summarize(rows),'runs':rows}
        (temporary/'results.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
        columns=['image','method','region','roi','stage','IoU','Dice','Precision','Recall','Accuracy','seconds','changed_pixels','status','target_99','source_file','mask_file','cutout_file','error']
        with (temporary/'results.csv').open('w',encoding='utf-8-sig',newline='') as file:
            writer=csv.DictWriter(file,fieldnames=columns,extrasaction='ignore');writer.writeheader();writer.writerows(rows)
        lines=['# Khảo sát đề 27','',f'{len(paths)} ảnh × {len(regions)} vùng = {len(paths)*len(regions)} lượt GrabCut gốc. Vùng: '+', '.join(region[0] for region in regions)+'.','',
            'Trong mỗi thư mục roi: raw.png / opening.png / closing.png (và boundary.png nếu bật tinh chỉnh) là mặt nạ đen–trắng; các tệp *-ket-qua.png là ảnh màu tách nền trong suốt cùng kích thước ảnh gốc. vung-khoi-tao.png hiển thị vùng khoanh. Đường dẫn mask_file và cutout_file được ghi trong CSV/JSON.','',
            'Mục tiêu IoU ≥ 0.99 cho từng ảnh/điều kiện. Tham chiếu chỉ để chấm điểm; không tự chọn kết quả tốt nhất.','',
            '| Giai đoạn | Lượt | Có IoU | Đạt99% | IoU TB | IoU thấp nhất |','|---|---:|---:|---:|---:|---:|']
        for group in payload['summary']:
            mean='—' if group['mean_IoU'] is None else f"{group['mean_IoU']:.4f}"
            low='—' if group['min_IoU'] is None else f"{group['min_IoU']:.4f}"
            lines.append(f"| {group['stage']} | {group['runs']} | {group['scored']} | {group['passed_99']} | {mean} | {low} |")
        lines+=['','Vùng khởi tạo theo khung ảnh, không mặc định là sát đối tượng. Xem tọa độ ROI và PNG minh chứng. Hậu kỳ/tinh chỉnh có thể làm điểm giảm.','',
            'Không dùng Accuracy toàn ảnh thay cho IoU; không bảo đảm điểm học phần. Không có tham chiếu thì không kết luận đạt99%.']
        (temporary/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
        check_cancel(cancel);temporary.rename(target);return target,payload
    finally:
        if temporary.exists():shutil.rmtree(temporary)
