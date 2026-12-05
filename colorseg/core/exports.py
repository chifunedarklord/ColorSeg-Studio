import csv
from pathlib import Path
from PySide6.QtWidgets import QMessageBox, QFileDialog, QInputDialog
from PySide6.QtGui import QImage, QPainter
from ..ui.widgets.save_dialog import choose_save_file
from ..core.constants import NAMES, SCORES, SCORE_LABELS
from ..core.images import array_image, cutout_image
from .storage import atomic_output


class ExportMixin:
    def export_result(self):self.export_image(False)


    def export_mask(self):self.export_image(True)


    def export_image(self,mask_only):
        if self.result is None:QMessageBox.information(self,'Chưa có kết quả','Chạy phân đoạn trước khi xuất ảnh.'); return
        path,kind=choose_save_file(self,'Xuất mặt nạ' if mask_only else 'Xuất ảnh tách nền','PNG (*.png)' if mask_only else 'PNG (*.png);;JPEG nền trắng (*.jpg)','mat-na.png' if mask_only else 'anh-tach-nen.png')
        if not path:return
        suffix='.jpg' if 'JPEG' in kind and not mask_only else '.png'
        if not path.lower().endswith(suffix):path+=suffix
        image=array_image(self.result['post_mask']) if mask_only else cutout_image(self.canvas.image,self.result['post_mask'])
        if suffix=='.jpg':
            background=QImage(image.size(),QImage.Format.Format_RGB888); background.fill(0xffffff); painter=QPainter(background); painter.drawImage(0,0,image); painter.end(); image=background
        try:
            with atomic_output(path) as temporary:
                if not image.save(str(temporary),None,95 if suffix=='.jpg' else -1):raise OSError('Không thể ghi ảnh vào vị trí đã chọn.')
            self.statusBar().showMessage('Đã xuất '+path)
        except OSError as e:QMessageBox.warning(self,'Không xuất được ảnh',str(e))


    def report_rows(self):
        if not self.result:return []
        return [{'image':Path(self.current_path).name if self.current_path else 'Ảnh trong dự án','method':NAMES[self.result['method']]+(' → '+NAMES[self.result['info']['auto_method']] if self.result.get('info',{}).get('auto_method') else ''),'region':'Theo lần chạy đã ghi nhận','seconds':self.result['seconds'],'status':('Cần phân đoạn lại · ' if self.result_is_stale() else '')+(' → '.join(self.result['post_steps']) or 'Chưa hậu kỳ'),**{k:self.current_metrics[k] if self.current_metrics else '' for k in SCORES}}]


    def export_report(self):self.export_rows(self.report_rows())


    def export_batch(self):self.export_rows(self.batch_rows)


    def export_rows(self,rows):
        if not rows:QMessageBox.information(self,'Chưa có kết quả','Hãy chạy xử lý hoặc thực nghiệm trước.'); return
        path,kind=choose_save_file(self,'Xuất báo cáo','Excel (*.xlsx);;CSV (*.csv);;PDF (*.pdf)','ket-qua-thuc-nghiem.xlsx')
        if not path:return
        suffix='.xlsx' if 'Excel' in kind else '.pdf' if 'PDF' in kind else '.csv'
        if not path.lower().endswith(suffix):path+=suffix
        keys=['image','method','region',*SCORES,'seconds','status']
        names={'image':'Ảnh','method':'Phương pháp (Algorithm)','region':'Vùng khởi tạo (Region)','seconds':'Thời gian (giây)','status':'Trạng thái',**SCORE_LABELS}
        headers=[names[k] for k in keys]
        try:
            with atomic_output(path) as temporary:
                if suffix=='.csv':
                    with open(temporary,'w',encoding='utf-8-sig',newline='') as f:
                        writer=csv.DictWriter(f,fieldnames=keys,extrasaction='ignore'); writer.writerow(dict(zip(keys,headers))); writer.writerows(rows)
                elif suffix=='.xlsx':
                    from openpyxl import Workbook
                    book=Workbook(); sheet=book.active; sheet.title='Thuc nghiem'; sheet.append(headers)
                    for row in rows:sheet.append([row.get(k,'') for k in keys])
                    sheet.freeze_panes='A2'; sheet.auto_filter.ref=sheet.dimensions
                    for cells in sheet.columns:sheet.column_dimensions[cells[0].column_letter].width=min(45,max(12,max(len(str(c.value or '')) for c in cells)+2))
                    book.save(temporary)
                else:
                    from reportlab.platypus import SimpleDocTemplate,Table,TableStyle,Paragraph,Spacer
                    from reportlab.lib import colors
                    from reportlab.lib.styles import getSampleStyleSheet
                    from reportlab.lib.pagesizes import A4,landscape
                    from reportlab.pdfbase import pdfmetrics
                    from reportlab.pdfbase.ttfonts import TTFont
                    from xml.sax.saxutils import escape
                    font='Helvetica'; font_path=Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')
                    if font_path.exists():pdfmetrics.registerFont(TTFont('ColorSeg',str(font_path))); font='ColorSeg'
                    styles=getSampleStyleSheet(); styles['Normal'].fontName=font; styles['Normal'].fontSize=6; styles['Normal'].leading=9
                    cells=[[Paragraph(escape(h),styles['Normal']) for h in headers]]+[[Paragraph(escape(f'{row.get(k,""):.4f}' if isinstance(row.get(k),float) else str(row.get(k,''))),styles['Normal']) for k in keys] for row in rows]
                    t=Table(cells,repeatRows=1,colWidths=[100,85,75,*([40]*6),45,210]); t.setStyle(TableStyle([('FONTNAME',(0,0),(-1,-1),font),('FONTSIZE',(0,0),(-1,-1),6),('BACKGROUND',(0,0),(-1,0),colors.HexColor('#dbe7f7')),('GRID',(0,0),(-1,-1),.3,colors.lightgrey),('VALIGN',(0,0),(-1,-1),'TOP')]))
                    SimpleDocTemplate(str(temporary),pagesize=landscape(A4),leftMargin=25,rightMargin=25).build([Paragraph('ColorSeg Studio — Báo cáo thực nghiệm',styles['Normal']),Spacer(1,12),t])
            self.statusBar().showMessage('Đã xuất báo cáo: '+path)
        except Exception as e:QMessageBox.warning(self,'Không xuất được báo cáo',str(e))



    def export_objects(self):
        if self.result is None:return
        directory=QFileDialog.getExistingDirectory(self,'Chọn thư mục xuất từng đối tượng')
        if not directory:return
        minimum,ok=QInputDialog.getInt(self,'Lọc đối tượng nhỏ','Diện tích tối thiểu (pixel):',25,1,100000000)
        if not ok:return
        import tempfile,shutil,json
        from datetime import datetime
        from .components import object_regions
        from ..algorithms import check_cancel
        root=Path(directory); original=self.canvas.image.copy(); source=self.current_path; mask=self.result['post_mask'].copy()
        def work(cancel,progress):
            temporary=Path(tempfile.mkdtemp(prefix='.colorseg-objects-',dir=root))
            target=root/('colorseg-objects-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
            records=[]
            try:
                for index,(bounds,area,component) in enumerate(object_regions(mask,minimum),1):
                    check_cancel(cancel); progress(f'Đang xuất đối tượng {index}')
                    x,y,width,height=bounds; filename=f'object-{index:03d}.png'
                    image=cutout_image(original.copy(x,y,width,height),component)
                    if not image.save(str(temporary/filename)):raise OSError('Không ghi được ảnh đối tượng.')
                    records.append({'file':filename,'bounds':list(bounds),'pixels':area})
                if not records:raise ValueError('Không có đối tượng đủ diện tích đã chọn.')
                check_cancel(cancel)
                (temporary/'objects.json').write_text(json.dumps({'source':source,'image_size':[original.width(),original.height()],'objects':records},ensure_ascii=False,indent=2),encoding='utf-8')
                temporary.rename(target)
                return len(records),target
            finally:
                if temporary.exists():shutil.rmtree(temporary)
        self.start_task(work,lambda result:self.statusBar().showMessage(f'Đã xuất {result[0]} đối tượng: {result[1]}'))
