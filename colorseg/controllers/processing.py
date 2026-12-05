from ..core.constants import SCORE_LABELS
from datetime import datetime
from pathlib import Path
from threading import Event
from time import perf_counter
from tempfile import TemporaryDirectory
import cv2
import numpy as np
from PySide6.QtCore import QThreadPool,QPointF
from PySide6.QtGui import QAction,QImage
from PySide6.QtWidgets import QPushButton, QProgressBar, QFileDialog, QMessageBox, QTableWidgetItem
from ..core.constants import METHODS, NAMES, SCORES
from ..core.images import image_array, array_image, read_rgb, cutout_image
from .workers import Task
from .precision import PrecisionMixin
from ..algorithms import segment, morphology, metrics, Cancelled, check_cancel
from ..algorithms.seeds import seed_map, apply_explicit, manual_edits
from ..ui.views.analysis import AnalysisViewsMixin
from ..core.project import ProjectStateMixin
from ..core.exports import ExportMixin


class ProcessingMixin(PrecisionMixin, AnalysisViewsMixin, ProjectStateMixin, ExportMixin):
    def setup_processing(self):
        self.result=None; self.reference=None; self.run_history=[]; self.batch_rows=[]; self.busy=False; self.reference_directory=None
        self.pool=QThreadPool(self); self.pool.setMaxThreadCount(1)


    def finish_processing(self):
        self.progress=QProgressBar(); self.progress.setMaximumWidth(160); self.progress.hide()
        self.cancel_button=QPushButton('Hủy xử lý'); self.cancel_button.hide(); self.cancel_button.clicked.connect(lambda:self.cancel_event.set())
        self.statusBar().addPermanentWidget(self.progress); self.statusBar().addPermanentWidget(self.cancel_button)
        menu=self.menuBar().actions()[0].menu()
        for title,callback in [('Xuất ảnh tách nền…',self.export_result),('Xuất từng đối tượng…',self.export_objects),('Xuất mặt nạ…',self.export_mask),('Xuất báo cáo…',self.export_report)]:
            a=QAction(title,self); a.triggered.connect(callback); menu.addAction(a)
        self.canvas.changed.connect(self.annotations_changed)
        self.canvas.active_changed.connect(self.preview_active_mask)
        self.statusBar().showMessage('Sẵn sàng • Bấm + hoặc dùng menu Tệp để chọn ảnh')
        self.refresh_results()


    def preview_active_mask(self):
        if not self.result:return
        active=self.canvas.active
        if active and active[0] in ('mask_fg','mask_bg'):
            kind,points,size=active
            mask=manual_edits(self.result['post_mask'],[(kind,[(p.x(),p.y()) for p in points],size)])
            self.canvas.display_image=cutout_image(self.canvas.image,mask)
            self.canvas.update()
        elif active is None:self.set_canvas_view(self.canvas_view.currentIndex())

    def annotations_changed(self):
        if self.result:
            self.result['post_mask']=manual_edits(self.result.get('post_base_mask',self.result['mask']),self.strokes_snapshot())
            self.refresh_results()
            self.statusBar().showMessage('Đã cập nhật mặt nạ. Nếu đổi nét đánh dấu thuật toán, bấm Phân đoạn để chạy lại.')
        self.refresh_experience()


    def start_task(self,fn,success):
        if self.busy:return
        self.busy=True; self.cancel_event=Event(); self.task=Task(fn,self.cancel_event); self.task_success=success
        self.task.signals.progress.connect(self.task_progress); self.task.signals.result.connect(self.task_result)
        self.task.signals.error.connect(self.task_error); self.task.signals.finished.connect(self.task_finished)
        self.centralWidget().setEnabled(False); self.menuBar().setEnabled(False); self.progress.setRange(0,0); self.progress.show(); self.cancel_button.show(); self.pool.start(self.task)


    def task_progress(self,text):self.statusBar().showMessage(text)


    def task_result(self,value):self.task_success(value)


    def task_error(self,text):
        self.statusBar().showMessage(text)
        if not text.startswith('Đã hủy'):QMessageBox.warning(self,'Không thể xử lý',text)


    def task_finished(self):
        self.busy=False; self.centralWidget().setEnabled(True); self.menuBar().setEnabled(True); self.progress.hide(); self.cancel_button.hide(); self.refresh_experience()


    def config(self):
        return {'iterations':self.iterations.value(),'k':self.clusters.value(),'k_iterations':self.lab_k_iterations.value(),'space':self.lab_space.currentText(),'initialization':self.lab_init.currentText(),'channel':self.lab_channel.currentText(),'invert':self.lab_invert.isChecked(),'auto_polarity':self.lab_auto.isChecked(),'refine_band':self.refine_band.value()}


    def strokes_snapshot(self):return [(k,[(p.x(),p.y()) for p in points],size) for k,points,size in self.canvas.strokes]


    def run_segmentation(self,method=None):
        if self.busy:return
        if self.canvas.image.isNull():
            self.open_image(); return
        method=method or METHODS[self.method_combo.currentIndex()]
        if method in METHODS:self.method_combo.setCurrentIndex(METHODS.index(method))
        rgb=image_array(self.canvas.image); strokes=self.strokes_snapshot(); cfg=self.config(); signature=self.input_signature()
        previous=self.result['post_mask'].copy() if self.result else None
        def work(cancel,progress):
            result=segment(rgb,method,strokes,cfg,previous,cancel,progress); result['input_signature']=signature; return result
        self.start_task(work,self.accept_result)


    def accept_result(self,result):
        self.result=result; self.result.setdefault('input_signature',self.input_signature()); self.result['post_base_mask']=result['mask'].copy(); self.result['post_mask']=manual_edits(result['mask'],self.strokes_snapshot()); self.result['post_steps']=[]
        self.store_run(); self.dirty=True; self.setWindowModified(True); self.canvas_view.setCurrentIndex(3); self.refresh_results()
        info=result['info']; details=f' • Ngưỡng Otsu: {info["threshold"]}' if 'threshold' in info else ''
        actual=NAMES[result['method']]+(' → '+NAMES[info['auto_method']] if info.get('auto_method') else '')
        self.statusBar().showMessage(f'{actual} hoàn thành trong {result["seconds"]:.3f}s{details}')
        if 'histogram' in info:self.lab_plot.set_values(info['histogram'],'Histogram • Ngưỡng Otsu: '+str(info['threshold']))
        elif 'inertia' in info:self.lab_plot.set_values(info['inertia'],'K-Means • Tổng bình phương khoảng cách toàn ảnh theo vòng lặp')
        elif result['method']=='painted_region':self.lab_plot.set_values([],'Chỉ giữ vùng tô xanh • Không chạy GrabCut')
        else:self.lab_plot.set_values([],'GrabCut • '+str(result['config']['iterations'])+' vòng lặp')
        if 'cluster_image' in info:self.lab_preview.set_image(array_image(info['cluster_image']))
        else:self.lab_preview.set_image(array_image(result['mask']))
        self.lab_status.setText(f'{NAMES[result["method"]]} • {result["seconds"]:.3f}s'+details)


    def store_run(self):
        if not hasattr(self,'runs_table'):return
        from copy import deepcopy
        snapshot=deepcopy({**self.result,'info':{k:v for k,v in self.result.get('info',{}).items() if k not in ['labels','cluster_image']}}); snapshot['time']=datetime.now().strftime('%H:%M:%S'); snapshot['strokes']=self.strokes_snapshot()
        self.run_history.append(snapshot)
        # Limit RAM usage: keep the latest 12 full-resolution snapshots.
        while len(self.run_history)>1 and (len(self.run_history)>12 or sum(sum(v.nbytes for v in item.values() if isinstance(v,np.ndarray)) for item in self.run_history)>128*1024*1024):self.run_history.pop(0)
        self.runs_table.setRowCount(len(self.run_history))
        for row,item in enumerate(self.run_history):
            for col,value in enumerate([item['time'],NAMES[item['method']],f'{item["seconds"]:.3f}s',', '.join(item.get('post_steps',[])) or 'Gốc']):self.runs_table.setItem(row,col,QTableWidgetItem(value))


    def restore_run(self,row,col):
        from copy import deepcopy
        from PySide6.QtCore import QPointF
        self.result=deepcopy(self.run_history[row])
        if 'strokes' in self.result:self.canvas.strokes=[(kind,[QPointF(x,y) for x,y in points],size) for kind,points,size in self.result['strokes']]; self.canvas.future.clear()
        cfg=self.result.get('config',{}); self.iterations.setValue(cfg.get('iterations',10)); self.clusters.setValue(cfg.get('k',5)); self.method_combo.setCurrentIndex(METHODS.index(self.result['method']))
        self.refine_band.setValue(cfg.get('refine_band',5)); self.lab_space.setCurrentText(cfg.get('space','RGB')); self.lab_init.setCurrentText(cfg.get('initialization','K-Means++')); self.lab_k_iterations.setValue(cfg.get('k_iterations',60)); self.lab_channel.setCurrentText(cfg.get('channel','Grayscale')); self.lab_invert.setChecked(cfg.get('invert',False)); self.lab_auto.setChecked(cfg.get('auto_polarity',True))
        self.refresh_results(); self.navigate(0)
        self.mark_dirty(); self.statusBar().showMessage('Đã khôi phục kết quả trong lịch sử của ảnh hiện tại.')


    def apply_morphology(self):
        if self.result is None:QMessageBox.information(self,'Chưa có mặt nạ','Hãy chạy phân đoạn trước khi xử lý hậu kỳ.'); return
        src=self.result['post_mask'].copy(); operation=self.morph_combo.currentText(); kernel=int(self.kernel_combo.currentText().split()[1]); count=self.morph_iterations.value(); shape=self.kernel_shape.currentData()
        # Capture all QWidget values on GUI thread, before worker starts.
        threshold=self.blur_threshold.value(); protect=self.protect_seeds.isChecked(); strokes=self.strokes_snapshot()
        def safe_work(cancel,progress):
            progress('Đang xử lý hậu kỳ: '+operation); check_cancel(cancel)
            result=morphology(src,operation,kernel,count,shape,threshold,cancel)
            if protect and operation!='Đường biên':
                _,explicit,_=seed_map(result.shape,strokes); result=apply_explicit(result,explicit)
            check_cancel(cancel); return result
        def done(mask):
            self.result['post_base_mask']=mask.copy(); self.result['post_mask']=manual_edits(mask,self.strokes_snapshot()); self.result['post_steps'].append(f'{operation} {kernel}×{kernel} ×{count}'); self.store_run(); self.refresh_results(); self.mark_dirty(); self.statusBar().showMessage('Đã áp dụng '+operation)
        self.start_task(safe_work,done)


    def reset_post(self):
        if self.result:self.result['post_base_mask']=self.result['mask'].copy(); self.result['post_mask']=manual_edits(self.result['mask'],self.strokes_snapshot()); self.result['post_steps']=[]; self.mark_dirty(); self.refresh_results()


    def refresh_results(self):
        self.sync_image_controls()
        original=self.canvas.image; self.result_tabs.setVisible(self.result is not None and self.preview_toggle.isChecked()); self.result_caption.setVisible(not original.isNull()); self.canvas_footer.setVisible(not original.isNull()); self.comparison_original.set_image(None if original.isNull() else original)
        self.eval_source_preview.set_image(None if original.isNull() else original)
        self.eval_result_preview.set_image(cutout_image(original,self.result['post_mask']) if self.result else None)
        if self.result:
            raw=self.result['mask']; post=self.result['post_mask']; final=cutout_image(original,post)
            images=[array_image(raw),array_image(post),final]
            for view,img in zip(self.result_views,images):view.set_image(img)
            for view,img in zip(self.comparison_views,[original,images[0],images[1],final]):view.set_image(img)
            self.before_after.picture=original; self.before_after.after=final; self.before_after.update()
            self.result_caption.setText(f'{NAMES[self.result["method"]]} • {self.result["seconds"]:.3f}s'+(' • '+' → '.join(self.result['post_steps']) if self.result['post_steps'] else ''))
        else:
            for view in self.result_views:view.set_image(None)
            for view in self.comparison_views[1:]:view.set_image(None)
            self.before_after.picture=None if original.isNull() else original; self.before_after.after=None; self.before_after.update()
            self.result_caption.setText('Chưa có kết quả phân đoạn')
        for tool in self.mask_tool_buttons:
            tool.setEnabled(self.result is not None); tool.setVisible(self.result is not None)
        self.apply_button.setEnabled(self.result is not None); self.update_metrics(); self.set_canvas_view(self.canvas_view.currentIndex()); self.refresh_experience()
        if self.result:
            self.lab_preview.set_image(array_image(self.result.get('info',{}).get('cluster_image',self.result['mask'])))
            self.lab_status.setText('Thuật toán thực sự đã chạy: '+NAMES[self.result['method']])
            info=self.result.get('info',{})
            if 'histogram' in info:self.lab_plot.set_values(info['histogram'],'Histogram Otsu · ngưỡng '+str(info['threshold']))
            elif 'inertia' in info:self.lab_plot.set_values(info['inertia'],'K-Means · Tổng bình phương khoảng cách')
            else:self.lab_plot.set_values([],'GrabCut · Không có biểu đồ hội tụ')


    def update_metrics(self):
        self.current_metrics=None
        if self.result is not None and self.reference is not None:
            try:self.current_metrics=metrics(self.result['post_mask'],self.reference,128 if self.ignore_boundary.isChecked() else None)
            except ValueError as e:self.eval_status.setText(str(e))
        for i,name in enumerate(SCORES):self.metrics_table.setItem(i,1,QTableWidgetItem(f'{self.current_metrics[name]:.6f} ({self.current_metrics[name]:.4%})' if self.current_metrics else '—'))
        self.metrics_summary.setText('   '.join(f'{SCORE_LABELS[name]}: {self.current_metrics[name]:.4%}' for name in ['IoU','Dice']) if self.current_metrics else 'Chồng khớp vùng (IoU): —    Tương đồng mặt nạ (Dice): —\nCần mặt nạ tham chiếu cùng kích thước.')
        self.eval_summary.setText(self.metrics_summary.text())
        self.accuracy_target.setText(('IoU hiện tại: '+f'{self.current_metrics["IoU"]:.4%}'+(' · Đạt mục tiêu ≥99%' if self.current_metrics['IoU']>=.99 else ' · Chưa đạt mục tiêu ≥99%')) if self.current_metrics else 'Mục tiêu IoU ≥99% · Chưa thể đánh giá khi thiếu kết quả hoặc tham chiếu.')
        if self.current_metrics:
            self.eval_status.setText('Đánh giá mặt nạ hiện tại • Trắng = tiền cảnh • Ngưỡng tham chiếu > 127')
            self.confusion.setText('    '.join(f'{dict(TP="Tiền cảnh đúng (TP)",FP="Tiền cảnh thừa (FP)",FN="Tiền cảnh thiếu (FN)",TN="Nền đúng (TN)")[k]}: {self.current_metrics[k]:,}' for k in ['TP','FP','FN','TN']))
            p=self.result['post_mask']>0; r=self.reference>127
            heat=np.zeros((*p.shape,3),np.uint8); heat[p&r]=(63,173,119); heat[p&~r]=(235,100,110); heat[~p&r]=(238,181,75)
            if self.ignore_boundary.isChecked():heat[self.reference==128]=(110,115,124)
            self.error_preview.set_image(array_image(heat))
            errors=self.current_metrics['FP']+self.current_metrics['FN']; total=self.current_metrics['Pixels']; self.error_count.setText(f'Sai khác: {errors:,} / {total:,} pixel hợp lệ ({100*errors/total:.6f}%)')
        else:
            if self.reference is None:self.eval_status.setText('Chọn mặt nạ tham chiếu để tính chỉ số.')
            elif self.result is None:self.eval_status.setText('Chạy phân đoạn để tính chỉ số với tham chiếu đã chọn.')
            self.confusion.setText('Tiền cảnh đúng (TP): — · Thừa (FP): — · Thiếu (FN): — · Nền đúng (TN): —'); self.error_preview.set_image(None); self.error_count.setText('Chưa có dữ liệu để kiểm tra sai khác từng pixel')


    def clear_processing(self):
        self.result=None; self.reference=None; self.run_history=[]
        if hasattr(self,'runs_table'):self.runs_table.setRowCount(0)
        self.reference_label.setText('Chưa có mặt nạ chuẩn độc lập để đối chiếu. Đây không phải ảnh đầu vào.')
        self.lab_preview.set_image(None); self.lab_plot.set_values([],'Chưa có dữ liệu'); self.lab_status.setText('Chọn thuật toán và chạy trên ảnh hiện tại.')
        self.canvas.display_image=None; self.canvas.tool='rectangle'; self.tool_buttons['rectangle'].setChecked(True); self.refresh_results()


    def pick_reference_directory(self):
        path=QFileDialog.getExistingDirectory(self,'Chọn thư mục mask tham chiếu')
        if path:self.reference_directory=Path(path); self.batch_reference_label.setText(path); self.refresh_experience(); self.update_reference_links()


    def run_batch(self):
        paths=[self.dataset_table.item(r,2).text() for r in range(self.dataset_table.rowCount())]
        selected=[key for key,c in self.batch_checks.items() if c.isChecked()]
        if not paths or not selected:QMessageBox.information(self,'Thiếu dữ liệu','Chọn thư mục ảnh và ít nhất một thuật toán.'); return
        ignore_value=128 if self.batch_ignore_boundary.isChecked() else None
        cfg=self.config(); post_operation=self.morph_combo.currentText(); post_kernel=int(self.kernel_combo.currentText().split()[1]); post_iterations=self.morph_iterations.value(); post_shape=self.kernel_shape.currentData(); post_threshold=self.blur_threshold.value(); protect=self.protect_seeds.isChecked(); strokes=self.strokes_snapshot(); variants=[('Trung tâm 90%',.05,.05,.95,.95)] if not self.batch_variants.isChecked() else [('Trung tâm 60%',.2,.2,.8,.8),('Trung tâm 80%',.1,.1,.9,.9),('Trung tâm 96%',.02,.02,.98,.98),('Lệch trái',.02,.15,.75,.9),('Lệch phải, vùng 40%',.35,.25,.75,.8)]
        refs={}
        if self.reference_directory:
            try:
                for path in sorted(self.reference_directory.iterdir()):
                    if path.suffix.lower() not in ['.png','.bmp','.jpg','.jpeg']:continue
                    key=path.stem.casefold()
                    if key in refs:raise ValueError('Có nhiều mặt nạ cùng tên: '+path.stem+'. Hãy giữ một tệp tham chiếu cho mỗi ảnh.')
                    refs[key]=path
            except (OSError,ValueError) as e:QMessageBox.warning(self,'Không đọc được tham chiếu',str(e)); return
        def work(cancel,progress):
            rows=[]; total=len(paths)*len(selected)*len(variants)
            for path_index,path in enumerate(paths):
                current_rgb=None
                for method in selected:
                    for name,x0,y0,x1,y1 in variants:
                        if cancel():return rows
                        progress(f'Thực nghiệm {len(rows)+1}/{total}: {Path(path).name} / {NAMES[method]} / {name}')
                        row={'image':Path(path).name,'method':NAMES[method],'region':name,'seconds':'','status':'OK',**{k:'' for k in SCORES}}
                        try:
                            if current_rgb is None:
                                current_rgb=read_rgb(path)
                                if not array_image(current_rgb).save(str(Path(preview_cache.name)/f'source-{path_index}.png')):raise OSError('Không lưu được ảnh xem trước.')
                            rgb=current_rgb; h,w=rgb.shape[:2]; strokes=[('rectangle',[(x0*w,y0*h),(x1*w,y1*h)],1)]
                            started=perf_counter(); result=segment(rgb,'grabcut_rect' if method=='grabcut_post' else method,strokes,cfg,cancel=cancel)
                            if method=='grabcut_post':result['mask']=morphology(result['mask'],post_operation,post_kernel,post_iterations,post_shape,post_threshold,cancel); result['seconds']=perf_counter()-started
                            row['seconds']=round(result['seconds'],4)
                            row['method_code']=result['method'];row['preview_config']=dict(result['config'])
                            row['preview_info']={k:v for k,v in result['info'].items() if isinstance(v,(str,int,float,bool))}
                            row['preview_strokes']=strokes;row['source_original']=str(Path(path).resolve())
                            if result['info'].get('auto_method'):row['method']=NAMES['auto']+' → '+NAMES[result['info']['auto_method']]
                            check_cancel(cancel)
                            mask_path=Path(preview_cache.name)/f'mask-{len(rows)}.png'
                            if not array_image(result['mask']).save(str(mask_path)):raise OSError('Không lưu được mặt nạ xem trước.')
                            row['preview_source']=str(Path(preview_cache.name)/f'source-{path_index}.png')
                            row['preview_mask']=str(mask_path)
                            if Path(path).stem.casefold() in refs:
                                reference=cv2.cvtColor(read_rgb(refs[Path(path).stem.casefold()]),cv2.COLOR_RGB2GRAY); row.update({k:v for k,v in metrics(result['mask'],reference,ignore_value).items() if k in SCORES})
                            else:row['status']='Không có tham chiếu'
                        except Cancelled:return rows
                        except Exception as e:row['status']=str(e)
                        rows.append(row)
            return rows
        def done(rows):
            if not rows and self.cancel_event.is_set():
                self.statusBar().showMessage('Đã hủy trước khi có kết quả mới; giữ nguyên bảng trước đó.'); return
            description=f'Kết quả đã chạy: {len(paths)} ảnh · {len(selected)} thuật toán · {len(rows)} lượt · Tham chiếu: '+(self.reference_directory.name if self.reference_directory else 'không có')
            self.batch_preview_cache=preview_cache
            self.show_batch_rows(rows,description)
            self.batch_results_context.setToolTip(str(self.reference_directory or 'Không có tham chiếu'))
            self.statusBar().showMessage(f'{"Đã dừng, giữ" if self.cancel_event.is_set() else "Hoàn tất"} {len(rows)} thực nghiệm. Nhấp đúp dòng để xem ảnh kết quả.')
        preview_cache=TemporaryDirectory(prefix='colorseg-batch-')
        self.start_task(work,done)


    def show_batch_rows(self,rows,description):
        self.batch_rows=rows; self.batch_table.setRowCount(len(rows))
        self.batch_results_context.setText(description); self.batch_settings_toggle.setChecked(False)
        keys=['image','method','region','IoU','Dice','seconds','status']
        for row,record in enumerate(rows):
            for col,key in enumerate(keys):
                value=record.get(key,'')
                text=f'{value:.4f}' if isinstance(value,float) else '—' if value=='' else 'Đã chạy' if key=='status' and value=='OK' else str(value)
                item=QTableWidgetItem(text); item.setToolTip(record.get('error',text) if key=='status' else text)
                self.batch_table.setItem(row,col,item)
        for index,record in enumerate(rows):
            if record.get('preview_mask'):
                self.batch_table.selectRow(index);break
        self.refresh_experience()

    def open_batch_preview(self,*args):
        row=self.batch_table.currentRow()
        if not 0<=row<len(self.batch_rows):return
        record=self.batch_rows[row]
        source_path=record.get('preview_source');mask_path=record.get('preview_mask')
        if not source_path or not mask_path:
            QMessageBox.information(self,'Chưa có ảnh kết quả','Lượt này chưa tạo được ảnh kết quả. Xem cột Trạng thái để biết nguyên nhân.');return
        source=QImage(source_path);mask_image=QImage(mask_path)
        if source.isNull() or mask_image.isNull() or source.size()!=mask_image.size():
            QMessageBox.warning(self,'Không mở được kết quả','Tệp xem trước đã bị di chuyển, xóa hoặc không hợp lệ. Hãy chạy lại lượt này.');return
        mask=cv2.cvtColor(image_array(mask_image),cv2.COLOR_RGB2GRAY)
        if not np.isin(mask,[0,255]).all():
            QMessageBox.warning(self,'Mặt nạ không hợp lệ','Kết quả phải là mặt nạ nhị phân 0/255. Phiên hiện tại được giữ nguyên.');return
        if not self.set_image(source_path):return
        original=record.get('source_original',source_path)
        self.current_path=original
        self.document_label.setText(f'  {record["image"]} · {source.width()} × {source.height()} · Kết quả hàng loạt')
        if Path(original).parent.is_dir():self.set_folder(Path(original).parent)
        self.canvas.strokes=[(kind,[QPointF(x,y) for x,y in points],size) for kind,points,size in record.get('preview_strokes',[])]
        cfg=record.get('preview_config',self.config())
        self.iterations.setValue(cfg.get('iterations',10));self.clusters.setValue(cfg.get('k',5))
        self.refine_band.setValue(cfg.get('refine_band',5));self.lab_space.setCurrentText(cfg.get('space','RGB'));self.lab_init.setCurrentText(cfg.get('initialization','K-Means++'));self.lab_k_iterations.setValue(cfg.get('k_iterations',60));self.lab_channel.setCurrentText(cfg.get('channel','Grayscale'));self.lab_invert.setChecked(cfg.get('invert',False));self.lab_auto.setChecked(cfg.get('auto_polarity',True))
        method=record.get('method_code','grabcut_rect')
        if method not in METHODS:method='grabcut_rect'
        self.method_combo.setCurrentIndex(METHODS.index(method))
        info={**record.get('preview_info',{}),'batch_method':record['method'],'batch_region':record['region']}
        self.accept_result({'mask':mask,'method':method,'seconds':float(record.get('seconds') or 0),'config':dict(cfg),'info':info,'input_signature':self.input_signature()})
        self.navigate(0)
        self.statusBar().showMessage('Đã mở kết quả đã chạy: '+record['image']+' · '+record['method']+' · '+record['region']+'. Có thể sửa mặt nạ và xuất ảnh.')


    def set_canvas_view(self,index):
        self.canvas.show_markers=index==0 or self.markers_toggle.isChecked()
        if not self.result or index==0:self.canvas.display_image=None
        elif index==1:self.canvas.display_image=array_image(self.result['mask'])
        elif index==2:self.canvas.display_image=array_image(self.result['post_mask'])
        else:self.canvas.display_image=cutout_image(self.canvas.image,self.result['post_mask'])
        self.canvas.update()

