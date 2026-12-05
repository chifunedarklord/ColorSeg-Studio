import json
import sys
from pathlib import Path
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QAction, QPixmap
from PySide6.QtWidgets import QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QLabel, QToolButton, QButtonGroup, QComboBox, QSpinBox, QSlider, QSplitter, QTabWidget, QStackedWidget, QFormLayout, QFileDialog, QMessageBox, QTableWidgetItem, QScrollArea, QCheckBox, QMenu, QSizePolicy
from .experience import ExperienceMixin
from .widgets.flow import FlowLayout
from .widgets.canvas import Canvas
from .widgets.folder_browser import FolderBrowser
from .widgets.save_dialog import choose_save_file
from .icons import icon
from ..controllers.processing import ProcessingMixin
from .widgets.previews import Picture
from ..core.images import image_array, load_image
from ..core.storage import atomic_write, atomic_output
from ..core.validation import read_project
from ..core.constants import METHODS,NAMES
import cv2

from .theme import STYLE
from .helpers import label, button, column, table

class Window(ExperienceMixin, ProcessingMixin, QMainWindow):
    def __init__(self):
        super().__init__(); self.setWindowTitle('ColorSeg Studio — Phân đoạn ảnh màu[*]'); self.resize(1500,940)
        self.setMinimumSize(1000,700); self.current_path=None; self.project_path=None; self.dirty=False
        self.setup_processing()
        self.setAcceptDrops(True); self.canvas=Canvas(); self.canvas.open_requested.connect(self.open_image); self.canvas.changed.connect(self.mark_dirty)
        self.build_menu()
        root=QWidget(); outer=QVBoxLayout(root); outer.setContentsMargins(0,0,0,0); outer.setSpacing(0)
        top=QWidget(); tl=QHBoxLayout(top); tl.setContentsMargins(16,10,16,10)
        tl.addWidget(label('Cs', 'badge')); self.context_label=QLabel('Không gian xử lý'); self.context_label.setMinimumWidth(0); self.context_label.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Preferred); tl.addWidget(self.context_label,1)
        self.image_header_actions=QWidget(); actions=QHBoxLayout(self.image_header_actions); actions.setContentsMargins(0,0,0,0)
        actions.addWidget(button('Mở ảnh',self.open_image)); self.save_button=button('Lưu',self.save_project); actions.addWidget(self.save_button)
        self.export_button=QToolButton(); self.export_button.setText('Xuất'); self.export_button.setObjectName('primary'); self.export_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        export_menu=QMenu(self.export_button)
        for title,callback in [('Ảnh tách nền (PNG / JPEG)',self.export_result),('Từng đối tượng riêng',self.export_objects),('Mặt nạ PNG',self.export_mask),('Báo cáo ảnh hiện tại',self.export_report)]:export_menu.addAction(title,callback)
        self.batch_export_action=export_menu.addAction('Báo cáo hàng loạt (CSV / Excel / PDF)',self.export_batch); self.batch_export_action.setVisible(False)
        self.export_button.setMenu(export_menu); actions.addWidget(self.export_button)
        tl.addWidget(self.image_header_actions); outer.addWidget(top)
        body=QSplitter(Qt.Orientation.Horizontal); outer.addWidget(body,1)
        nav,nl=column(8); nav.setObjectName('navigationRail'); nav.setFixedWidth(64); nl.setSpacing(8)
        self.pages=QStackedWidget(); self.nav_buttons=[None]*8
        names=['Không gian xử lý','Đánh giá','So sánh','Lịch sử dự án','Thực nghiệm hàng loạt','Cài đặt','Thông tin đề tài','Phòng thuật toán']
        self.nav_group=QButtonGroup(self); self.nav_group.setExclusive(True)
        icons=['workspace','metrics','compare','history','batch','settings','info','lab']
        for i in [0,7,1,2,3,4,5,6]:
            name=names[i]
            if i==5: nl.addStretch()
            b=QToolButton(); b.setObjectName('navIcon'); b.setIcon(icon(icons[i])); b.setIconSize(QSize(23,23)); b.setFixedSize(46,46)
            b.setToolTip(name); b.setAccessibleName(name); b.setToolTipDuration(5000); b.setCheckable(True); self.nav_group.addButton(b)
            b.clicked.connect(lambda checked=False,idx=i:self.navigate(idx)); self.nav_buttons[i]=b; nl.addWidget(b)
        body.addWidget(nav); body.addWidget(self.pages); body.setStretchFactor(1,1); body.setCollapsible(0,False)
        self.pages.addWidget(self.workspace())
        self.pages.addWidget(self.evaluation()); self.pages.addWidget(self.comparison())
        self.pages.addWidget(self.history()); self.pages.addWidget(self.batch()); self.pages.addWidget(self.settings()); self.pages.addWidget(self.about()); self.pages.addWidget(self.algorithm_lab())
        self.setCentralWidget(root); self.statusBar().showMessage('Sẵn sàng  •  Bấm + để chọn ảnh')
        self.navigate(0)
        self.finish_processing()
        for widget in [self.iterations,self.clusters,self.lab_k_iterations,self.morph_iterations,self.blur_threshold]:widget.valueChanged.connect(lambda value:self.mark_dirty())
        for widget in [self.method_combo,self.lab_space,self.lab_init,self.lab_channel,self.morph_combo,self.kernel_combo,self.kernel_shape]:widget.currentIndexChanged.connect(lambda value:self.mark_dirty())
        for widget in [self.lab_invert,self.lab_auto,self.protect_seeds]:widget.toggled.connect(lambda value:self.mark_dirty())
        self.method_combo.currentIndexChanged.connect(self.update_parameter_visibility)
        self.update_parameter_visibility()
        self.setup_experience()


    def build_menu(self):
        menus={'Tệp':[('Mở ảnh…',self.open_image,'Ctrl+O'),('Mở thư mục…',self.choose_folder,None),('Mở dự án…',self.load_project,'Ctrl+Shift+O'),('Lưu dự án',self.save_project,'Ctrl+S'),('Lưu dự án thành…',lambda:self.save_project(save_as=True),None),('Xuất ảnh có đánh dấu…',self.export_annotation,'Ctrl+Shift+S')], 'Chỉnh sửa':[('Hoàn tác',self.canvas.undo,'Ctrl+Z'),('Làm lại',self.canvas.redo,'Ctrl+Shift+Z'),('Xóa đánh dấu',self.canvas.reset,None)],'Hiển thị':[('Vừa khung',self.fit_canvas,'Ctrl+0')], 'Trợ giúp':[('Thông tin đề tài',lambda:self.navigate(6),None)]}
        for title,items in menus.items():
            menu=self.menuBar().addMenu(title)
            for title,callback,shortcut in items:
                a=QAction(title,self); a.triggered.connect(callback)
                if shortcut:a.setShortcut(shortcut)
                menu.addAction(a)

    def navigate(self,i):
        self.pages.setCurrentIndex(i); self.nav_buttons[i].setChecked(True)
        if hasattr(self,'batch_context'):self.refresh_experience()

    def fit_canvas(self):
        if self.canvas.image.isNull():
            self.statusBar().showMessage('Mở ảnh trước khi đưa ảnh vừa khung.');return
        self.canvas.fit_image()
        self.statusBar().showMessage('Đã đưa toàn bộ ảnh vừa khung và về giữa vùng làm việc. Chỉ thay đổi cách xem ảnh.')

    def page(self,title,subtitle):
        content,l=column(20); l.addWidget(label(title,'title')); l.addWidget(label(subtitle,'muted'))
        scroll=QScrollArea(); scroll.setWidgetResizable(True); scroll.setWidget(content)
        return scroll,l


    def workspace(self):
        w,l=column(0)
        bar=QWidget(); self.processing_toolbar=bar; bl=FlowLayout(bar)
        self.method_combo=QComboBox(); self.method_combo.addItems(['GrabCut','GrabCut tương tác','K-Means','Otsu','K-Means + GrabCut','Otsu + GrabCut','Chỉ giữ vùng tô xanh','Tự động chọn']); self.method_combo.setCurrentIndex(METHODS.index('auto')); self.method_combo.setMaximumWidth(210); self.method_combo.setToolTip('Chỉ giữ vùng tô xanh: cắt đúng theo nét tô. GrabCut: tự tìm thêm vùng theo màu và đường biên.'); bl.addWidget(self.method_combo)
        self.segment_button=button('Phân đoạn',lambda:self.run_segmentation(),True); bl.addWidget(self.segment_button)
        self.canvas_view=QComboBox(); self.canvas_view.addItems(['Ảnh gốc','Mặt nạ','Sau hậu kỳ','Ảnh tách nền']); self.canvas_view.setMaximumWidth(150); self.canvas_view.currentIndexChanged.connect(self.set_canvas_view); bl.addWidget(self.canvas_view)

        self.brush_controls=QWidget(); brush_layout=QHBoxLayout(self.brush_controls); brush_layout.setContentsMargins(0,0,0,0); brush_layout.addWidget(label('Cỡ bút'))
        size=QSpinBox(); size.setRange(1,120); size.setValue(18); size.valueChanged.connect(lambda v:setattr(self.canvas,'brush_size',v)); brush_layout.addWidget(size); bl.addWidget(self.brush_controls)
        folder_toggle=QToolButton(); folder_toggle.setIcon(icon('dataset')); folder_toggle.setToolTip('Hiện / ẩn cây thư mục ảnh'); folder_toggle.setCheckable(True); folder_toggle.toggled.connect(lambda visible:self.folder_panel.setVisible(visible)); self.folder_toggle=folder_toggle; bl.addWidget(folder_toggle)
        toggle=QToolButton(); toggle.setIcon(icon('properties')); toggle.setIconSize(QSize(20,20)); toggle.setToolTip('Hiện / ẩn bảng thuộc tính'); toggle.setAccessibleName('Hiện / ẩn bảng thuộc tính'); toggle.setCheckable(True); self.properties_toggle=toggle; bl.addWidget(toggle)
        for name,tip,callback in [('undo','Hoàn tác · Ctrl+Z',self.canvas.undo),('redo','Làm lại · Ctrl+Shift+Z',self.canvas.redo),('fit','Vừa khung · Ctrl+0',self.fit_canvas)]:
            control=QToolButton(); control.setIcon(icon(name)); control.setToolTip(tip); control.clicked.connect(callback); bl.addWidget(control)
        l.addWidget(bar)
        self.workflow_hint=label('Khoanh vùng → Phân đoạn → Kiểm tra/Xuất','muted'); l.addWidget(self.workflow_hint)
        split=QSplitter(Qt.Orientation.Horizontal); self.workspace_split=split; l.addWidget(split,1)
        self.folder_panel=FolderBrowser(); self.folder_panel.image_selected.connect(self.set_image); self.folder_panel.browse_requested.connect(self.choose_folder); split.addWidget(self.folder_panel); self.folder_panel.hide()
        tools,tool_l=column(6); self.drawing_tools=tools; tools.setFixedWidth(54); self.tool_buttons={}; self.mask_tool_buttons=[]; self.advanced_tools=[]; group=QButtonGroup(tools); group.setExclusive(True)
        for text,kind,tip in [('▭','rectangle','Khoanh vùng hình chữ nhật'),('P','polygon_fg','Khoanh đa giác (P): bấm từng đỉnh, Enter hoặc bấm điểm đầu để khép; Backspace bỏ điểm, Esc hủy'),('F','fg','Tiền cảnh chắc chắn'),('B','bg','Nền chắc chắn'),('F?','pfg','Tiền cảnh có khả năng'),('B?','pbg','Nền có khả năng'),('E','eraser','Xóa nét đánh dấu tại vị trí con trỏ'),('✥','pan','Di chuyển ảnh'),('+','mask_fg','Sửa mặt nạ trực tiếp: thêm tiền cảnh (Shift+F)'),('−','mask_bg','Sửa mặt nạ trực tiếp: xóa tiền cảnh (Shift+B)')]:
            b=QToolButton(); b.setIcon(icon({'mask_fg':'fg','mask_bg':'bg'}.get(kind,kind), '#74cda2' if kind in ['fg','pfg'] else '#ed939b' if kind in ['bg','pbg'] else '#b9c1ce')); b.setIconSize(QSize(21,21)); b.setAccessibleName(tip); b.setFixedSize(38,36); b.setToolTip(tip); b.setCheckable(True); group.addButton(b); tool_l.addWidget(b)
            self.tool_buttons[kind]=b
            b.clicked.connect(lambda checked=False,k=kind:self.select_tool(k))
            if kind in ['mask_fg','mask_bg']:self.mask_tool_buttons.append(b); b.setEnabled(False)
            if kind in ['pfg','pbg']:self.advanced_tools.append(b); b.hide()
            if kind in ['fg','bg','eraser','pan','rectangle','polygon_fg']:
                b.setShortcut({'fg':'F','bg':'B','eraser':'E','pan':'H','rectangle':'M','polygon_fg':'P'}[kind])
            if kind in ['mask_fg','mask_bg']:b.setShortcut('Shift+F' if kind=='mask_fg' else 'Shift+B')
            if kind=='rectangle':b.setChecked(True)
        advanced=QToolButton(); advanced.setText('···'); advanced.setToolTip('Thêm công cụ đánh dấu'); advanced.setCheckable(True); advanced.toggled.connect(lambda show:[b.setVisible(show) for b in self.advanced_tools]); tool_l.addWidget(advanced)
        tool_l.addStretch(); split.addWidget(tools)
        center,cc=column(0); self.document_label=label('  Không gian xử lý · Chưa mở ảnh','muted'); cc.addWidget(self.document_label)
        cc.addWidget(self.canvas,1)
        footer=QWidget(); self.canvas_footer=footer; fl=QHBoxLayout(footer); self.zoom_label=label('100%'); self.canvas.zoom_changed.connect(lambda v:self.zoom_label.setText(f'{v}%')); fl.addWidget(self.zoom_label); fl.addStretch(); fl.addWidget(label('Cuộn để thu phóng  •  F: tiền cảnh  •  B: nền','muted')); cc.addWidget(footer)
        result_tabs=QTabWidget(); result_tabs.setMaximumHeight(185); self.result_tabs=result_tabs; self.result_views=[]
        original=QLabel('Chưa mở ảnh'); original.setAlignment(Qt.AlignmentFlag.AlignCenter); self.original_preview=original
        result_tabs.addTab(original,'Ảnh gốc')
        for name in ['Mặt nạ thuật toán','Sau hậu kỳ','Kết quả cuối']:
            q=Picture(); self.result_views.append(q); result_tabs.addTab(q,name)
        cc.addWidget(result_tabs); self.result_caption=label('Chưa có kết quả phân đoạn','muted'); cc.addWidget(self.result_caption); split.addWidget(center)
        right,rl=column(14); right.setMinimumWidth(240); right.setMaximumWidth(300)
        rl.addWidget(label('THUỘC TÍNH','section')); rl.addWidget(label('Phân đoạn đối tượng'))
        form=QFormLayout(); self.algorithm_form=form
        self.iterations=QSpinBox(); self.iterations.setRange(1,100); self.iterations.setValue(10); form.addRow('Số vòng lặp',self.iterations)
        self.clusters=QSpinBox(); self.clusters.setRange(2,20); self.clusters.setValue(5); form.addRow('Số cụm K',self.clusters); rl.addLayout(form)
        self.markers_toggle=QCheckBox('Hiện nét trên kết quả'); self.markers_toggle.toggled.connect(lambda visible:self.set_canvas_view(self.canvas_view.currentIndex())); rl.addWidget(self.markers_toggle)
        self.preview_toggle=QCheckBox('Hiện ảnh xem trước'); self.preview_toggle.toggled.connect(lambda visible:self.refresh_results()); rl.addWidget(self.preview_toggle)
        rl.addWidget(label('HIỂN THỊ ĐÁNH DẤU','section')); rl.addWidget(label('<span style="color:#74cda2">Tiền cảnh: nét xanh</span> · <span style="color:#ed939b">Nền: nét đỏ</span>'))
        slider=QSlider(Qt.Orientation.Horizontal); slider.setRange(10,100); slider.setValue(70); slider.valueChanged.connect(self.set_opacity); rl.addWidget(label('Độ đậm lớp đánh dấu')); rl.addWidget(slider)
        rl.addWidget(button('Xóa toàn bộ đánh dấu',self.clear_marks))
        rl.addWidget(label('XỬ LÝ HẬU KỲ','section')); morph=QComboBox(); self.morph_combo=morph; morph.addItems(['Opening','Closing','Erosion','Dilation','Lấp lỗ','Median Filter','Gaussian Blur','Đường biên']); rl.addWidget(morph)
        kernel=QComboBox(); self.kernel_combo=kernel; kernel.addItems(['Kernel 3 × 3','Kernel 5 × 5','Kernel 7 × 7']); rl.addWidget(kernel)
        self.kernel_shape=QComboBox(); self.kernel_shape.addItems(['Ellipse','Rectangle','Cross']); self.kernel_shape.setItemText(0,'Elip'); self.kernel_shape.setItemData(0,'Ellipse'); self.kernel_shape.setItemText(1,'Chữ nhật'); self.kernel_shape.setItemData(1,'Rectangle'); self.kernel_shape.setItemText(2,'Chữ thập'); self.kernel_shape.setItemData(2,'Cross'); rl.addWidget(self.kernel_shape)
        self.morph_iterations=QSpinBox(); self.morph_iterations.setRange(1,20); self.morph_iterations.setPrefix('Lặp: '); rl.addWidget(self.morph_iterations)
        self.blur_threshold=QSpinBox(); self.blur_threshold.setRange(0,255); self.blur_threshold.setValue(127); self.blur_threshold.setPrefix('Ngưỡng làm mượt: '); rl.addWidget(self.blur_threshold)
        self.protect_seeds=QCheckBox('Giữ nét chắc chắn (trừ đường biên)'); self.protect_seeds.setChecked(True); rl.addWidget(self.protect_seeds)
        apply=button('Áp dụng hậu kỳ',self.apply_morphology); self.apply_button=apply; apply.setEnabled(False); rl.addWidget(apply)
        rl.addWidget(button('Khôi phục mặt nạ gốc',self.reset_post))
        rl.addWidget(label('CHỈ SỐ ĐÁNH GIÁ','section')); self.metrics_summary=label('Chồng khớp vùng (IoU): —    Tương đồng mặt nạ (Dice): —','muted'); rl.addWidget(self.metrics_summary); rl.addWidget(button('Chọn mặt nạ chuẩn',self.pick_reference)); rl.addStretch()
        scroll=QScrollArea(); scroll.setWidgetResizable(True); scroll.setWidget(right); scroll.setMinimumWidth(250); split.addWidget(scroll); self.properties_panel=scroll; scroll.hide(); toggle.toggled.connect(scroll.setVisible); toggle.toggled.connect(lambda visible:self.toggle_panel('properties',visible)); folder_toggle.toggled.connect(lambda visible:self.toggle_panel('folder',visible)); split.setStretchFactor(2,1); split.setSizes([200,54,850,270]); return w

    def update_parameter_visibility(self):
        method=self.method_combo.currentIndex()
        self.algorithm_form.setRowVisible(0,method in [0,1,4,5])
        self.algorithm_form.setRowVisible(1,method in [2,4])

    def sync_image_controls(self):
        has_image=not self.canvas.image.isNull()
        for widget in [self.image_header_actions,self.processing_toolbar,self.drawing_tools,self.document_label]:
            widget.setVisible(has_image)
        self.properties_panel.setVisible(has_image and self.properties_toggle.isChecked())
        self.brush_controls.setVisible(has_image and self.canvas.tool not in ['rectangle','polygon_fg','pan'])
        self.export_button.setEnabled(self.result is not None)
        if hasattr(self,'batch_context'):self.refresh_experience()

    def select_tool(self,kind):
        self.canvas.cancel_active()
        self.canvas.tool=kind
        if kind in self.tool_buttons:self.tool_buttons[kind].setChecked(True)
        if kind=='polygon_fg':
            from ..core.constants import METHODS
            self.method_combo.setCurrentIndex(METHODS.index('painted_region'))
            self.statusBar().showMessage('Đa giác: bấm các đỉnh; Enter hoặc bấm điểm đầu để khép. Backspace bỏ điểm; Esc hủy.')
        self.brush_controls.setVisible(kind not in ['rectangle','polygon_fg','pan'])
        if kind in ['mask_fg','mask_bg'] and self.result:self.canvas_view.setCurrentIndex(3)
        elif kind!='pan':self.canvas_view.setCurrentIndex(0)
        self.refresh_experience()

    def set_opacity(self,v): self.canvas.opacity=v/100; self.canvas.update()




    def history(self):
        w,l=self.page('Lịch sử dự án','Lưu lại các bước đánh dấu và cấu hình của phiên làm việc.')
        row=QHBoxLayout(); row.addWidget(button('Mở dự án',self.load_project)); row.addWidget(button('Lưu dự án hiện tại',self.save_project)); row.addStretch(); l.addLayout(row)
        self.history_table=table(['Bước','Thao tác','Trạng thái'],[]); l.addWidget(self.history_table); l.addWidget(label('KẾT QUẢ ĐÃ CHẠY · Chọn dòng rồi Enter hoặc nút Khôi phục (tối đa 12 kết quả trong phiên ảnh hiện tại)','section')); self.runs_table=table(['Thời gian','Thuật toán','Giây','Hậu kỳ'],[]); self.runs_table.cellActivated.connect(self.restore_run); self.runs_table.itemSelectionChanged.connect(lambda:self.refresh_experience()); l.addWidget(self.runs_table); self.restore_button=button('Khôi phục kết quả đã chọn',lambda:self.restore_run(self.runs_table.currentRow(),0) if self.runs_table.currentRow()>=0 else None); l.addWidget(self.restore_button); return w

    def settings(self):
        w,l=self.page('Cài đặt','Điều chỉnh trải nghiệm làm việc trên máy tính Linux.')
        f=QFormLayout(); f.addRow('Giao diện',label('Tối · Lấy cảm hứng từ Photoshop CC')); f.addRow('Ngôn ngữ',label('Tiếng Việt'))
        size=QSpinBox(); size.setRange(10,18); size.setValue(12); size.valueChanged.connect(self.set_font_size); f.addRow('Cỡ chữ',size)
        l.addLayout(f); l.addWidget(label('Cỡ chữ áp dụng cho phiên hiện tại. Qt tự điều chỉnh theo tỉ lệ hiển thị của hệ điều hành.','muted')); l.addStretch(); return w

    def about(self):
        w,l=self.page('ColorSeg Studio','Đề tài: Phân đoạn ảnh màu bằng GrabCut')
        l.addWidget(label('Học phần: Xử lý ảnh và thị giác máy tính\n\nNền tảng: Python · PySide6\nThuật toán: K-Means và Otsu tự cài đặt; GrabCut từ OpenCV.\n\nPhiên bản 0.4 — Phân đoạn, hậu kỳ và thực nghiệm.'))
        l.addWidget(button('Hướng dẫn sử dụng · F1',self.show_help)); l.addWidget(label('Báo cáo: Mở đầu → Cơ sở lý thuyết → Xây dựng chương trình → Thực nghiệm → Kết luận → Phụ lục.','muted')); l.addStretch(); return w

    def mark_dirty(self):
        if self.canvas.image.isNull():return
        self.dirty=True; self.setWindowModified(True)
        if hasattr(self,'history_table'):
            t=self.history_table; t.setRowCount(len(self.canvas.strokes))
            names={'rectangle':'Khoanh vùng','polygon_fg':'Khoanh đa giác','fg':'Bút tiền cảnh','bg':'Bút nền','pfg':'Tiền cảnh có khả năng','pbg':'Nền có khả năng','mask_fg':'Sửa mặt nạ: thêm','mask_bg':'Sửa mặt nạ: xóa'}
            for i,s in enumerate(self.canvas.strokes):
                for c,value in enumerate([str(i+1),names.get(s[0],s[0]),'Đã đánh dấu']):t.setItem(i,c,QTableWidgetItem(value))

    def confirm_replace(self):
        if not self.dirty:return True
        answer=QMessageBox.question(self,'Lưu thay đổi?',
            'Bạn muốn lưu thay đổi trước khi tiếp tục?',
            QMessageBox.StandardButton.Save|QMessageBox.StandardButton.Discard|QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Save)
        if answer==QMessageBox.StandardButton.Save:return self.save_project()
        return answer==QMessageBox.StandardButton.Discard

    def choose_folder(self):
        if self.busy:return
        path=QFileDialog.getExistingDirectory(self,'Chọn thư mục chứa ảnh')
        if path:self.folder_panel.set_root(path,force=True); self.folder_toggle.setChecked(True); self.navigate(0)

    def set_folder(self,path):
        self.folder_panel.set_root(path)

    def open_image(self):
        path,_=QFileDialog.getOpenFileName(self,'Mở ảnh','','Ảnh (*.png *.jpg *.jpeg *.bmp *.webp)')
        if path:self.set_image(path)

    def set_image(self,path):
        if self.busy:return False
        try:image=load_image(path)
        except ValueError as e:QMessageBox.warning(self,'Không mở được ảnh',str(e)); return False
        if not self.confirm_replace():return False
        self.result=None; self.reference=None; self.canvas.image=image; self.canvas.sync_empty(); self.canvas.reset(); self.current_path=str(Path(path).resolve()); self.project_path=None; self.clear_processing(); self.dirty=False; self.setWindowModified(False)
        from ..algorithms.automatic import choose_method
        candidate,reason,_=choose_method(image_array(image.scaled(192,192,Qt.AspectRatioMode.KeepAspectRatio)))
        self.auto_hint=NAMES[candidate]+' · '+reason
        self.method_combo.setCurrentIndex(METHODS.index('auto'))
        self.document_label.setText(f'  {Path(path).name}  ·  {image.width()} × {image.height()}  ·  RGB')
        self.original_preview.setPixmap(QPixmap.fromImage(image).scaled(170,100,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation)); self.set_folder(Path(path).parent); self.navigate(0); self.statusBar().showMessage('Đã phân tích ảnh. Tự động chọn phương pháp khi bấm Phân đoạn; bạn vẫn có thể chọn thủ công.'); return True

    def clear_marks(self):
        if not self.canvas.strokes:return
        if QMessageBox.question(self,'Xóa đánh dấu','Xóa toàn bộ vùng và nét đánh dấu?',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No)==QMessageBox.StandardButton.Yes:self.canvas.reset()

    def save_project(self,save_as=False):
        if self.canvas.image.isNull():
            QMessageBox.information(self,'Chưa mở ảnh','Bấm + để chọn ảnh trước khi lưu dự án.'); return False
        path=self.project_path if not save_as else None
        if not path:
            path,_=choose_save_file(self,'Lưu dự án','Dự án ColorSeg (*.cseg)','du-an-colorseg.cseg')
        if not path:return False
        if not path.lower().endswith('.cseg'):path+='.cseg'
        try:
            data={'version':2,'image':self.current_path,'strokes':[[k,[[p.x(),p.y()] for p in points],size] for k,points,size in self.canvas.strokes],'iterations':self.iterations.value(),'clusters':self.clusters.value()}
            data.update(self.processing_payload())
            payload=json.dumps(data,ensure_ascii=False,allow_nan=False).encode('utf-8')
            if len(payload)>256*1024*1024:raise ValueError('Dự án vượt giới hạn 256 MB. Hãy giảm độ phân giải hoặc lịch sử trước khi lưu.')
            atomic_write(path,payload)
        except (OSError,ValueError,TypeError) as e:
            QMessageBox.warning(self,'Không lưu được',str(e)); return False
        self.project_path=str(Path(path).resolve()); self.dirty=False; self.setWindowModified(False)
        self.statusBar().showMessage('Đã lưu dự án: '+path); return True

    def load_project(self):
        if self.busy:return
        path,_=QFileDialog.getOpenFileName(self,'Mở dự án','','Dự án ColorSeg (*.cseg)')
        if not path:return
        try:
            from PySide6.QtCore import QPointF
            data,image=read_project(path)
            strokes=[(kind,[QPointF(x,y) for x,y in points],size) for kind,points,size in data.get('strokes',[])]
        except (OSError,ValueError,KeyError,TypeError) as e:
            QMessageBox.warning(self,'Không mở được dự án',str(e)); return
        if not self.confirm_replace():return
        self.result=None; self.reference=None; self.canvas.image=image; self.canvas.sync_empty(); self.canvas.reset()
        self.current_path=data.get('image'); self.clear_processing(); self.canvas.strokes=strokes
        self.iterations.setValue(data.get('iterations',10)); self.clusters.setValue(data.get('clusters',5))
        self.restore_processing(data); self.canvas.update(); self.mark_dirty()
        self.project_path=str(Path(path).resolve()); self.dirty=False; self.setWindowModified(False)
        self.document_label.setText(f'  {Path(path).stem}  ·  {image.width()} × {image.height()}')
        self.original_preview.setPixmap(QPixmap.fromImage(image).scaled(170,100,Qt.AspectRatioMode.KeepAspectRatio)); self.navigate(0)
        self.statusBar().showMessage('Đã mở dự án: '+Path(path).name)

    def export_annotation(self):
        if self.canvas.image.isNull():return
        path,_=choose_save_file(self,'Xuất bản xem trước có đánh dấu','Ảnh PNG (*.png)','anh-danh-dau.png')
        if path:
            if not path.lower().endswith('.png'):path+='.png'
            try:
                with atomic_output(path) as temporary:
                    if not self.canvas.grab().save(str(temporary)):raise OSError('Không thể ghi ảnh vào vị trí đã chọn.')
                self.statusBar().showMessage('Đã xuất bản xem trước canvas có đánh dấu.')
            except OSError as e:QMessageBox.warning(self,'Không xuất được',str(e))

    def pick_reference(self):
        if self.canvas.image.isNull():
            QMessageBox.information(self,'Chưa mở ảnh','Chọn ảnh đầu vào trước khi chọn mặt nạ tham chiếu.'); return
        path,_=QFileDialog.getOpenFileName(self,'Chọn mặt nạ tham chiếu','','Ảnh (*.png *.bmp *.jpg)')
        if not path:return
        try:image=load_image(path)
        except ValueError as e:QMessageBox.warning(self,'Mặt nạ không hợp lệ',str(e)); return
        if image.size()!=self.canvas.image.size():
            QMessageBox.warning(self,'Sai kích thước','Mặt nạ tham chiếu phải cùng kích thước ảnh đầu vào. Tham chiếu trước đó được giữ nguyên.'); return
        self.reference=cv2.cvtColor(image_array(image),cv2.COLOR_RGB2GRAY); self.update_metrics()
        self.reference_label.setText(f'{Path(path).name} · {image.width()} × {image.height()}'); self.mark_dirty(); self.refresh_experience()

    def import_dataset(self):
        path=QFileDialog.getExistingDirectory(self,'Chọn thư mục ảnh')
        if path:self.load_dataset(path)

    def load_dataset(self,path):
        try:paths=sorted(p for p in Path(path).iterdir() if p.suffix.lower() in ['.png','.jpg','.jpeg','.bmp','.webp','.tif','.tiff'])
        except OSError as e:QMessageBox.warning(self,'Không đọc được thư mục',str(e)); return
        self.dataset_table.setRowCount(0)
        for p in paths:
            try:image=load_image(p)
            except ValueError:continue
            r=self.dataset_table.rowCount(); self.dataset_table.insertRow(r)
            for c,value in enumerate([p.name,f'{image.width()} × {image.height()}',str(p),'Chưa chọn thư mục']):
                item=QTableWidgetItem(value); item.setToolTip(value); self.dataset_table.setItem(r,c,item)
        self.statusBar().showMessage(f'Đã nhập {self.dataset_table.rowCount()} ảnh.'); self.refresh_experience(); self.update_reference_links()

    def dataset_open(self,r,c):self.set_image(self.dataset_table.item(r,2).text())
    def dragEnterEvent(self,e):
        if e.mimeData().hasUrls():e.acceptProposedAction()
    def dropEvent(self,e):
        urls=e.mimeData().urls()
        if urls and urls[0].isLocalFile():self.set_image(urls[0].toLocalFile())
    def closeEvent(self,e):
        if self.busy:
            self.cancel_event.set(); self.statusBar().showMessage('Đang hủy xử lý. Đợi tác vụ dừng rồi đóng ứng dụng.'); e.ignore(); return
        if self.confirm_replace():e.accept()
        else:e.ignore()


def main():
    app=QApplication(sys.argv); app.setApplicationName('ColorSeg Studio'); app.setStyle('Fusion'); app.setStyleSheet(STYLE)
    window=Window(); window.show(); sys.exit(app.exec())

