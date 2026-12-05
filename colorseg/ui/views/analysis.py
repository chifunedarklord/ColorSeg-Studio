from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QComboBox, QSpinBox, QCheckBox, QFormLayout, QTabWidget, QSlider, QSplitter, QGridLayout, QWidget, QVBoxLayout, QTreeWidget, QToolButton
from ...core.constants import NAMES, SCORES, SCORE_LABELS, SCORE_FORMULAS
from ..widgets.previews import Picture, BeforeAfter, Plot
from ..widgets.flow import FlowLayout


class AnalysisViewsMixin:
    def algorithm_lab(self):
        from ..helpers import column,label,button
        w,l=self.page('Phòng thuật toán','Thiết lập thuật toán tại đây; kết quả chạy trên ảnh đang mở ở Không gian xử lý.')
        tabs=QTabWidget(); self.lab_tabs=tabs; self.lab_run_buttons={}; self.result_contexts=getattr(self,'result_contexts',[])
        p,pl=column(); f=QFormLayout()
        self.lab_clusters=QSpinBox(); self.lab_clusters.setRange(2,20); self.lab_clusters.setValue(self.clusters.value()); self.lab_clusters.valueChanged.connect(self.clusters.setValue); self.clusters.valueChanged.connect(self.lab_clusters.setValue); f.addRow('Số cụm K',self.lab_clusters)
        self.lab_space=QComboBox(); self.lab_space.addItems(['RGB','HSV','Lab']); f.addRow('Không gian màu',self.lab_space)
        self.lab_init=QComboBox(); self.lab_init.addItems(['K-Means++','Ngẫu nhiên']); f.addRow('Khởi tạo',self.lab_init)
        self.lab_k_iterations=QSpinBox(); self.lab_k_iterations.setRange(1,200); self.lab_k_iterations.setValue(60); f.addRow('Vòng lặp tối đa',self.lab_k_iterations)
        pl.addWidget(label('K-Means tự cài đặt: lấy mẫu toàn bộ pixel ảnh gốc để học tâm và gán cụm, tính theo khối để giới hạn RAM. Chọn số cụm K trong bảng thuộc tính. Dùng bút tiền cảnh để chọn cụm muốn giữ.','muted')); pl.addLayout(f); self.lab_run_buttons['kmeans']=button('Phân đoạn bằng K-Means',lambda:self.run_segmentation('kmeans'),True); pl.addWidget(self.lab_run_buttons['kmeans']); tabs.addTab(p,'K-Means')
        p,pl=column(); f=QFormLayout(); self.lab_channel=QComboBox(); self.lab_channel.addItems(['Grayscale','HSV · V','Lab · L']); f.addRow('Kênh ảnh',self.lab_channel)
        self.lab_invert=QCheckBox('Đảo mặt nạ'); self.lab_auto=QCheckBox('Tự chọn cực tính theo nền ở biên'); self.lab_auto.setChecked(True)
        pl.addLayout(f); pl.addWidget(self.lab_auto); pl.addWidget(self.lab_invert); self.lab_run_buttons['otsu']=button('Phân đoạn bằng Otsu',lambda:self.run_segmentation('otsu'),True); pl.addWidget(self.lab_run_buttons['otsu']); tabs.addTab(p,'Otsu')
        p,pl=column(); self.lab_iterations=QSpinBox(); self.lab_iterations.setRange(1,100); self.lab_iterations.setValue(self.iterations.value()); self.lab_iterations.setPrefix('Số vòng lặp: '); self.lab_iterations.valueChanged.connect(self.iterations.setValue); self.iterations.valueChanged.connect(self.lab_iterations.setValue); pl.addWidget(self.lab_iterations); pl.addWidget(label('GrabCut dùng OpenCV. Cần khoanh vùng hoặc đánh dấu đối tượng; không tự ép biên ảnh thành nền. Chế độ tương tác dùng mask trước đó và các nét chỉnh sửa.','muted'))
        self.lab_grab_mode=QComboBox(); self.lab_grab_mode.addItems([NAMES[m] for m in ['grabcut_rect','grabcut_interactive','hybrid_kmeans','hybrid_otsu']]); pl.addWidget(self.lab_grab_mode)
        self.lab_run_buttons['grabcut']=button('Phân đoạn bằng phương pháp đã chọn',lambda:self.run_segmentation(['grabcut_rect','grabcut_interactive','hybrid_kmeans','hybrid_otsu'][self.lab_grab_mode.currentIndex()]),True); pl.addWidget(self.lab_run_buttons['grabcut']); self.lab_grab_mode.currentIndexChanged.connect(self.refresh_experience); self.precision_tools(pl); tabs.addTab(p,'GrabCut / Hybrid')
        context=label('Kết quả lần chạy gần nhất','muted'); self.result_contexts.append(context); l.addWidget(context); l.addWidget(tabs); l.addWidget(button('Mở ảnh / đánh dấu tại Không gian xử lý',lambda:self.open_image() if self.canvas.image.isNull() else self.navigate(0))); self.lab_status=label('Chọn thuật toán và chạy trên ảnh hiện tại.','muted'); l.addWidget(self.lab_status)
        row=QSplitter(); self.lab_plot=Plot(); self.lab_preview=Picture(); self.lab_preview.setMinimumHeight(210); self.lab_plot.setMinimumHeight(210); row.addWidget(self.lab_plot); row.addWidget(self.lab_preview); l.addWidget(row,1); return w


    def precision_tools(self,layout):
        from ..helpers import label,button
        self.refine_band=QSpinBox()
        self.refine_band.setRange(1,30); self.refine_band.setValue(5)
        self.refine_band.setPrefix('Dải biên (pixel): ')
        self.refine_band.setAccessibleName('Độ rộng dải tinh chỉnh đường biên theo pixel')
        layout.addWidget(self.refine_band)
        self.boundary_button=button('Tinh chỉnh đường biên hiện tại',self.refine_current_boundary)
        layout.addWidget(self.boundary_button)
        layout.addWidget(label('Giữ vùng trong/ngoài dải biên, tối ưu lại vùng gần ranh giới. Nét chắc chắn có thể ghi đè. Có thể tăng hoặc giảm độ chính xác; so sánh trong Lịch sử.','muted'))
        self.seed_cleanup_button=button('Giữ các vùng có nét tiền cảnh',self.clean_seed_components)
        layout.addWidget(self.seed_cleanup_button)
        layout.addWidget(label('Đánh dấu F trong mỗi đối tượng cần giữ để loại các vùng rời khác. Không tự giữ riêng đối tượng lớn nhất.','muted'))


    def evaluation(self):
        from ..helpers import column,label,button,table
        w,l=self.page('Đánh giá độ chính xác','Tự dùng ảnh và kết quả hiện tại từ Không gian xử lý; không cần chọn lại ảnh.')
        context=label('Chưa có kết quả','muted'); self.result_contexts=getattr(self,'result_contexts',[]); self.result_contexts.append(context); l.addWidget(context)
        from ..metric_help import show_metric_help
        l.addWidget(button('Cách tính và so sánh chỉ số',lambda:show_metric_help(self)))
        self.eval_summary=label('Chồng khớp vùng (IoU): —    Tương đồng mặt nạ (Dice): —'); l.addWidget(self.eval_summary); self.accuracy_target=label('Mục tiêu IoU ≥99% · Chưa có dữ liệu','muted'); l.addWidget(self.accuracy_target)
        pair=QSplitter(); self.eval_source_preview=Picture(); self.eval_result_preview=Picture()
        for title,view in [('Ảnh đang xử lý',self.eval_source_preview),('Kết quả hiện tại',self.eval_result_preview)]:
            panel,pl=column(6); pl.addWidget(label(title)); view.setMinimumHeight(150); pl.addWidget(view); pair.addWidget(panel)
        pair.setMaximumHeight(260); l.addWidget(pair)
        self.reference_button=button('Chọn mặt nạ chuẩn để tính IoU/Dice',self.pick_reference); l.addWidget(self.reference_button); self.eval_open_button=button('Đến Không gian xử lý',lambda:self.navigate(0)); l.addWidget(self.eval_open_button); self.reference_label=label('Chưa có mặt nạ chuẩn độc lập để đối chiếu. Đây không phải ảnh đầu vào.','muted'); l.addWidget(self.reference_label)
        self.ignore_boundary=QCheckBox('Bỏ qua vùng biên không chắc chắn (mức xám 128)'); self.ignore_boundary.toggled.connect(lambda value:(self.update_metrics(),self.mark_dirty())); l.addWidget(self.ignore_boundary)
        self.metrics_table=table(['Chỉ số','Giá trị [0–1] và phần trăm','Công thức'],[[SCORE_LABELS[k],'—',SCORE_FORMULAS[k]] for k in SCORES]); self.metrics_table.verticalHeader().setMinimumSectionSize(20); self.metrics_table.verticalHeader().setDefaultSectionSize(22); self.metrics_table.horizontalHeader().setFixedHeight(36); self.metrics_table.setMinimumHeight(220); l.addWidget(self.metrics_table)
        self.confusion=label('Tiền cảnh đúng (TP): — · Thừa (FP): — · Thiếu (FN): — · Nền đúng (TN): —'); l.addWidget(self.confusion); self.error_count=label('Chưa có dữ liệu để kiểm tra sai khác từng pixel'); l.addWidget(self.error_count); self.error_preview=Picture(); self.error_preview.setMinimumHeight(130); l.addWidget(self.error_preview,1); l.addWidget(label('Bản đồ sai khác: xanh = tiền cảnh đúng · đỏ = thừa tiền cảnh · vàng = thiếu tiền cảnh','muted')); self.eval_status=label('Chọn mặt nạ tham chiếu để tính chỉ số.','muted'); l.addWidget(self.eval_status); self.eval_export_button=button('Xuất báo cáo ảnh hiện tại',self.export_report); l.addWidget(self.eval_export_button); return w


    def comparison(self):
        from ..helpers import column,label
        w,l=self.page('So sánh kết quả','Ảnh gốc / mặt nạ thuật toán / hậu kỳ / ảnh nền trong suốt')
        context=label('Chưa có kết quả','muted'); self.result_contexts=getattr(self,'result_contexts',[]); self.result_contexts.append(context); l.addWidget(context)
        modes=QComboBox(); self.compare_mode=modes; modes.addItems(['Hai ảnh cạnh nhau','Bốn ảnh · Lưới 2 × 2','Thanh kéo trước / sau']); l.addWidget(modes)
        self.compare_area=QWidget(); self.compare_grid=QGridLayout(self.compare_area); self.comparison_views=[]; self.comparison_panels=[]
        for name in ['Ảnh gốc','Mặt nạ thuật toán','Sau hậu kỳ','Kết quả cuối']:
            p,pl=column(6); pl.addWidget(label(name)); view=Picture(); pl.addWidget(view,1); view.setMinimumHeight(200); self.comparison_panels.append(p); self.compare_grid.addWidget(p,(len(self.comparison_panels)-1)//2,(len(self.comparison_panels)-1)%2); self.comparison_views.append(view)
        self.comparison_original=self.comparison_views[0]; l.addWidget(self.compare_area,1)
        self.before_after=BeforeAfter(); self.before_after.setMinimumHeight(300); self.before_after.setAccessibleName('Ảnh gốc bên trái, kết quả bên phải'); self.before_after.hide(); l.addWidget(self.before_after,1)
        slider=QSlider(Qt.Orientation.Horizontal); slider.setRange(0,100); slider.setValue(50); slider.setAccessibleName('Vị trí phân cách ảnh gốc bên trái và kết quả bên phải'); slider.setToolTip('Trái: ảnh gốc · Phải: kết quả'); slider.hide(); slider.valueChanged.connect(lambda v:self.set_comparison_position(v)); l.addWidget(slider)
        def change(index):
            self.compare_area.setVisible(index!=2); self.before_after.setVisible(index==2); slider.setVisible(index==2)
            self.comparison_panels[1].setVisible(index==1); self.comparison_panels[2].setVisible(index==1); self.adapt_panels()
        modes.currentIndexChanged.connect(change); change(0); return w


    def set_comparison_position(self,v):self.before_after.position=v/100; self.before_after.update()


    def batch(self):
        from ..helpers import column,label,button,table
        w,l=self.page('Thực nghiệm hàng loạt','Chạy trên tập đánh giá; chỉ tính IoU/Dice khi có mặt nạ tham chiếu độc lập cùng kích thước.')
        from ..metric_help import show_metric_help
        l.addWidget(button('Cách tính và so sánh chỉ số',lambda:show_metric_help(self)))
        self.batch_context=label('Chưa nhập ảnh','muted'); l.addWidget(self.batch_context)
        controls=QWidget(); row=FlowLayout(controls); self.batch_import_button=button('Chọn thư mục ảnh',self.import_dataset); row.addWidget(self.batch_import_button); row.addWidget(button('Chọn thư mục mặt nạ chuẩn',self.pick_reference_directory))
        self.batch_settings_toggle=button('Thiết lập thực nghiệm'); self.batch_settings_toggle.setCheckable(True); row.addWidget(self.batch_settings_toggle); l.addWidget(controls)
        self.batch_reference_label=label('Chưa có tham chiếu: vẫn chạy, để trống các chỉ số.','muted'); l.addWidget(self.batch_reference_label)
        from ..icons import icon
        self.batch_inputs_toggle=QToolButton(); self.batch_inputs_toggle.setText('Ảnh và mặt nạ'); self.batch_inputs_toggle.setIcon(icon('dataset')); self.batch_inputs_toggle.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon); self.batch_inputs_toggle.setToolTip('Hiện / ẩn cây ảnh và mặt nạ chuẩn'); self.batch_inputs_toggle.setAccessibleName('Hiện / ẩn cây ảnh và mặt nạ chuẩn'); self.batch_inputs_toggle.setCheckable(True); row.addWidget(self.batch_inputs_toggle)
        inputs,il=column(8); self.batch_inputs=inputs; inputs.hide(); self.batch_inputs_toggle.toggled.connect(inputs.setVisible)
        self.dataset_table=table(['Tên ảnh','Kích thước','Đường dẫn','Tham chiếu'],[]); self.dataset_table.setMaximumHeight(230); self.dataset_table.cellActivated.connect(self.dataset_open); self.dataset_table.itemSelectionChanged.connect(lambda:self.refresh_experience()); self.dataset_table.setParent(inputs); self.dataset_table.hide()
        inputs.setMinimumWidth(240); inputs.setMaximumWidth(340); il.addWidget(label('Ảnh và mặt nạ chuẩn','section'))
        self.batch_input_tree=QTreeWidget(); self.batch_input_tree.setHeaderHidden(True); self.batch_input_tree.setAccessibleName('Cây ảnh và mặt nạ chuẩn'); self.batch_input_tree.setMinimumHeight(220); self.batch_input_tree.setUniformRowHeights(True); self.batch_input_tree.itemSelectionChanged.connect(self.select_batch_tree_item); self.batch_input_tree.itemActivated.connect(self.open_batch_tree_item); il.addWidget(self.batch_input_tree,1)
        self.dataset_open_button=button('Mở ảnh đã chọn để chỉnh riêng',lambda:self.dataset_open(self.dataset_table.currentRow(),0) if self.dataset_table.currentRow()>=0 else None); il.addWidget(self.dataset_open_button)
        il.addWidget(label('Bung ảnh để xem mặt nạ ghép theo tên. Nhấp đúp ảnh để chỉnh riêng.','muted'))
        settings,sl=column(8); self.batch_settings=settings; settings.hide(); self.batch_settings_toggle.toggled.connect(settings.setVisible)
        self.batch_checks={}; grid=QGridLayout(); self.batch_grid=grid
        for group,title in enumerate(['Phương pháp cơ bản','Phương pháp kết hợp']):
            grid.addWidget(label(title,'section'),0,group)
        for col,keys in enumerate([['auto','grabcut_rect','kmeans','otsu'],['hybrid_kmeans','hybrid_otsu','grabcut_post']]):
            for index,key in enumerate(keys):
                c=QCheckBox(NAMES[key]); c.setChecked(key=='auto'); self.batch_checks[key]=c; grid.addWidget(c,index+1,col)
        sl.addLayout(grid); sl.addWidget(label('Tự động chọn: phân tích riêng từng ảnh để chọn Otsu, K-Means hoặc GrabCut. Có thể bỏ chọn để thử phương pháp thủ công. Không nhận dạng loại vật thể hay bảo đảm phương pháp tốt nhất.','muted'))
        self.batch_ignore_boundary=QCheckBox('Bỏ qua biên 128 trong mặt nạ tham chiếu'); sl.addWidget(self.batch_ignore_boundary)
        self.batch_variants=QCheckBox('Khảo sát 5 vùng khởi tạo thay vì vùng trung tâm 90%'); sl.addWidget(self.batch_variants)
        sl.addWidget(label('Khảo sát vùng trung tâm 60% / 80% / 96%, lệch trái và lệch phải. Vùng khởi tạo theo tỉ lệ ảnh, không biết trước đối tượng thực.','muted')); l.addWidget(settings)
        row=QHBoxLayout(); self.batch_run_button=button('Chạy thực nghiệm',self.run_batch,True); self.batch_export_button=button('Xuất báo cáo hàng loạt',self.export_batch); row.addWidget(self.batch_run_button); row.addWidget(self.batch_export_button); l.addLayout(row)
        self.batch_results_context=label('Chưa chạy thực nghiệm. Chọn thư mục ảnh ở trên; chọn thuật toán trong Thiết lập thực nghiệm.','muted'); l.addWidget(self.batch_results_context)
        self.batch_table=table(['Ảnh','Thuật toán','Vùng',SCORE_LABELS['IoU'],SCORE_LABELS['Dice'],'Thời gian (giây)','Trạng thái'],[]); self.batch_table.setMinimumHeight(260); self.batch_table.cellActivated.connect(self.open_batch_preview); self.batch_table.itemSelectionChanged.connect(self.refresh_experience); self.batch_results_split=QSplitter(); self.batch_results_split.addWidget(inputs); self.batch_results_split.addWidget(self.batch_table); self.batch_results_split.setStretchFactor(1,1); self.batch_results_split.setCollapsible(0,False); self.batch_results_split.setSizes([280,900]); l.addWidget(self.batch_results_split,1)
        self.batch_preview_button=button('Mở kết quả trong Không gian xử lý',self.open_batch_preview); self.batch_preview_button.setEnabled(False); preview_actions=QHBoxLayout(); preview_actions.addWidget(self.batch_preview_button); preview_actions.addStretch(); l.addLayout(preview_actions); l.addWidget(label('Chọn dòng rồi bấm Xem kết quả, Enter hoặc nhấp đúp để xem và chỉnh kết quả trong Không gian xử lý.','muted'))
        l.addWidget(label('Đã chạy = tác vụ thành công; độ chính xác cần xem IoU/Dice và kiểm tra mặt nạ.','muted')); self.experiment_refine=QCheckBox('Khảo sát thêm tinh chỉnh đường biên (tăng thời gian chạy)'); sl.addWidget(self.experiment_refine); self.topic27_button=button('Chạy GrabCut và lưu minh chứng',self.run_topic27_experiment); l.addWidget(self.topic27_button); self.open_experiment_button=button('Mở thư mục minh chứng đã lưu',self.open_experiment_directory); self.open_experiment_button.setEnabled(False); l.addWidget(self.open_experiment_button); self.experiment_plan=label('','muted'); l.addWidget(self.experiment_plan); self.experiment_status=label('Chưa lưu minh chứng. Chạy lại GrabCut; lưu ảnh tách nền PNG, mặt nạ, CSV và JSON.','muted'); l.addWidget(self.experiment_status); return w
