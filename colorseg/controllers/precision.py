"""Precision tools and reproducible topic-27 experiments, on background workers."""
from pathlib import Path
from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QFileDialog,QMessageBox
from ..core.images import image_array
from ..core.experiments import experiment_bundle,REGIONS,CENTRAL_REGION
from ..algorithms.refinement import refine_boundary,keep_seed_components


class PrecisionMixin:
    def refine_current_boundary(self):
        if self.busy or self.result is None:return
        rgb=image_array(self.canvas.image);previous=self.result['post_mask'].copy()
        cfg=self.config();strokes=self.strokes_snapshot();band=self.refine_band.value();signature=self.input_signature()
        self.method_combo.setCurrentIndex(1)
        def work(cancel,progress):
            result=refine_boundary(rgb,previous,strokes,cfg,band,cancel,progress)
            result['input_signature']=signature;return result
        self.start_task(work,self.accept_result)

    def clean_seed_components(self):
        if self.busy or self.result is None:return
        source=self.result['post_mask'].copy();strokes=self.strokes_snapshot()
        def work(cancel,progress):
            progress('Giữ các vùng được đánh dấu tiền cảnh');return keep_seed_components(source,strokes,cancel)
        def done(value):
            mask,info=value;self.result['post_base_mask']=mask.copy();self.result['post_mask']=mask
            self.result['post_steps'].append(f"Giữ {info['kept_components']} vùng có nét tiền cảnh; bỏ {info['removed_components']} vùng rời")
            self.store_run();self.mark_dirty();self.refresh_results()
            self.statusBar().showMessage('Đã lọc vùng rời. Khôi phục kết quả trước trong Lịch sử nếu mất chi tiết.')
        self.start_task(work,done)

    def run_topic27_experiment(self):
        if self.busy:return
        paths=[self.dataset_table.item(row,2).text() for row in range(self.dataset_table.rowCount())]
        if not paths:
            self.navigate(4);self.statusBar().showMessage('Chọn thư mục ảnh ở trang Thực nghiệm hàng loạt trước khi khảo sát đề 27.');return
        directory=QFileDialog.getExistingDirectory(self,'Chọn nơi lưu thư mục minh chứng đề 27')
        if not directory:return
        cfg=self.config();refs=self.reference_directory;refine=self.experiment_refine.isChecked();band=self.refine_band.value()
        ignore=128 if self.batch_ignore_boundary.isChecked() else None
        regions=list(REGIONS) if self.batch_variants.isChecked() else [CENTRAL_REGION]
        def work(cancel,progress):return experiment_bundle(directory,paths,cfg,refs,refine,band,cancel,progress,ignore,regions=regions)
        def done(value):
            target,payload=value;self.last_experiment_path=target; self.open_experiment_button.setEnabled(True)
            labels={'raw':'Gốc','opening':'Opening','closing':'Closing','boundary':'Tinh chỉnh biên'}
            rows=[{**row,'method':'GrabCut / '+labels[row['stage']],'region':row['region']+' '+str(row['roi'])} for row in payload['runs']]
            for row in rows:
                if row.get('source_file') and row.get('mask_file'):
                    row['preview_source']=str(target/row['source_file'])
                    row['preview_mask']=str(target/row['mask_file'])
                    row['preview_config']=dict(payload['config']);row['method_code']='grabcut_rect'
                    x,y,rw,rh=row['roi'];row['preview_strokes']=[('rectangle',[(x,y),(x+rw,y+rh)],1)]
                    row['source_original']=next((source['image'] for source in payload['sources'] if Path(source['image']).name==row['image']),row['preview_source'])
            self.show_batch_rows(rows,f'Khảo sát đề 27 · {len(paths)} ảnh · {len(rows)} kết quả · '+target.name)
            self.batch_results_context.setToolTip(str(target))
            self.experiment_status.setText('Đã lưu '+str(target)+'\n'+' · '.join(f"{r['stage']}: {r['passed_99']}/{r['scored']} lượt đạt IoU99%" for r in payload['summary']))
            self.statusBar().showMessage('Đã lưu CSV, JSON, ảnh tách nền, mặt nạ và ảnh vùng khởi tạo: '+str(target))
        self.start_task(work,done)

    def open_experiment_directory(self):
        path=getattr(self,'last_experiment_path',None)
        if not path or not Path(path).is_dir():
            QMessageBox.information(self,'Không tìm thấy minh chứng','Thư mục đã được di chuyển hoặc chưa có lượt khảo sát.');return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(path).resolve())))
