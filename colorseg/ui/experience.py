"""Shared task context, readiness, adaptive panels and local task help."""
import json
import hashlib
from pathlib import Path
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QTextCursor
from PySide6.QtWidgets import QLabel, QDialog, QVBoxLayout, QTextBrowser, QDialogButtonBox, QToolButton, QApplication, QHeaderView, QFormLayout, QLineEdit, QTableWidgetItem, QTreeWidgetItem
from ..core.constants import METHODS, NAMES


class ExperienceMixin:
    def setup_experience(self):
        self.context_label.setText('Không gian xử lý')
        help_menu=self.menuBar().actions()[-1].menu()
        action=QAction('Hướng dẫn thao tác và phím tắt',self)
        action.setShortcut('F1'); action.triggered.connect(self.show_help); help_menu.insertAction(help_menu.actions()[0],action)
        action=QAction('Phân đoạn ảnh hiện tại',self); action.setShortcut('Ctrl+Return')
        action.triggered.connect(lambda:self.segment_button.click()); self.addAction(action)
        for i in range(len(self.nav_buttons)):
            action=QAction(self.nav_buttons[i].toolTip(),self); action.setShortcut(f'Alt+{i+1}')
            action.triggered.connect(lambda checked=False,index=i:self.navigate(index)); self.addAction(action)
        for control in self.findChildren(QToolButton):
            if not control.accessibleName():control.setAccessibleName(control.toolTip() or control.text())
        for widget in [self.iterations,self.clusters,self.lab_k_iterations,self.refine_band]:widget.valueChanged.connect(self.refresh_experience)
        for widget in [self.method_combo,self.lab_space,self.lab_init,self.lab_channel]:widget.currentIndexChanged.connect(self.refresh_experience)
        for widget in [self.lab_auto,self.lab_invert]:widget.toggled.connect(self.refresh_experience)
        for check in self.batch_checks.values():check.toggled.connect(self.refresh_experience)
        self.batch_variants.toggled.connect(self.refresh_experience)
        self.experiment_refine.toggled.connect(self.refresh_experience)
        self.refine_band.valueChanged.connect(self.mark_dirty)
        self.morph_combo.currentIndexChanged.connect(self.refresh_post_controls)
        self.dataset_table.model().rowsInserted.connect(self.refresh_experience)
        self.dataset_table.model().rowsRemoved.connect(self.refresh_experience)
        for table in [self.dataset_table,self.batch_table]:
            table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
            for col in range(table.columnCount()):table.setColumnWidth(col,(200 if col==0 else 230 if col==1 else 165) if col<3 else 100)
            table.setColumnWidth(table.columnCount()-1,180)
            table.horizontalHeader().setStretchLastSection(True)
        for form in self.findChildren(QFormLayout):
            form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
            for row in range(form.rowCount()):
                caption=form.itemAt(row,QFormLayout.ItemRole.LabelRole); field=form.itemAt(row,QFormLayout.ItemRole.FieldRole)
                if caption and field and isinstance(caption.widget(),QLabel) and field.widget():caption.widget().setBuddy(field.widget())
        self.rebuild_batch_input_tree(); self.refresh_post_controls(); self.resize_tables(); self.refresh_experience()

    def set_font_size(self,value):
        from .theme import STYLE
        QApplication.instance().setStyleSheet(STYLE+f'QWidget {{font-size:{value}px;}}')
        QTimer.singleShot(0,self.resize_tables)

    def resize_tables(self):
        for table in [self.metrics_table,self.history_table,self.runs_table,self.dataset_table,self.batch_table]:
            height=max(30,table.fontMetrics().height()+16)
            table.verticalHeader().setDefaultSectionSize(height)
            table.horizontalHeader().setMinimumHeight(height+6)
            table.setMinimumHeight(height*4+height+12)
        self.metrics_table.setMinimumHeight(self.metrics_table.verticalHeader().defaultSectionSize()*6+self.metrics_table.horizontalHeader().height()+12)
        self.adapt_panels()

    def input_signature(self):
        # Direct mask painting changes the output immediately, not algorithm seeds.
        strokes=[s for s in self.strokes_snapshot() if s[0] not in ('mask_fg','mask_bg')]
        return hashlib.sha256(json.dumps([strokes,self.config()],sort_keys=True).encode('utf-8')).hexdigest()

    def result_is_stale(self):
        return bool(self.result and self.result.get('input_signature') and
                    (self.result['input_signature']!=self.input_signature() or
                     self.result['method']!=METHODS[self.method_combo.currentIndex()]))

    def can_segment(self,method):
        if self.canvas.image.isNull():return False
        if method in ('auto','kmeans','otsu','hybrid_kmeans','hybrid_otsu'):return True
        if method=='grabcut_interactive' and self.result:return True
        for kind,points,size in self.canvas.strokes:
            if kind in ('fg','mask_fg','polygon_fg') and points:return True
            if method!='painted_region' and kind=='rectangle' and len(points)>=2:
                a,b=points[0],points[-1]
                if abs(int(a.x())-int(b.x()))>=2 and abs(int(a.y())-int(b.y()))>=2:return True
        return False

    def refresh_experience(self,*args):
        if not hasattr(self,'workflow_hint'):return
        loaded=not self.canvas.image.isNull(); stale=self.result_is_stale()
        self.save_button.setEnabled(loaded)
        self.reference_button.setEnabled(loaded); self.eval_export_button.setEnabled(self.result is not None); self.eval_open_button.setVisible(self.result is None)
        index=self.pages.currentIndex()
        name=self.nav_buttons[index].toolTip()
        source=Path(self.current_path).name if self.current_path else 'Ảnh trong dự án'
        self.context_label.setText(name+(' · '+source if loaded else ''))
        self.context_label.setToolTip((self.current_path or '')+'\n'+name)
        self.image_header_actions.setVisible(loaded or index==4 and bool(self.batch_rows))
        ready=self.can_segment(METHODS[self.method_combo.currentIndex()])
        self.segment_button.setEnabled(ready)
        self.segment_button.setToolTip('Phân đoạn · Ctrl+Enter' if ready else 'Khoanh vùng (M) hoặc đánh dấu tiền cảnh (F) trước khi phân đoạn')
        if not self.result:hint='Khoanh vùng đối tượng (M) hoặc đánh dấu tiền cảnh (F) → Phân đoạn (Ctrl+Enter)'
        elif stale:hint='Cần phân đoạn lại: đánh dấu hoặc thiết lập đã đổi. Kết quả và chỉ số bên dưới thuộc lần chạy trước.'
        else:hint='Đã có kết quả · Kiểm tra đường biên, sửa mặt nạ bằng Shift+F / Shift+B → Xuất kết quả'
        if METHODS[self.method_combo.currentIndex()]=='painted_region':
            hint='Tô xanh (F) phần cần giữ → Phân đoạn (Ctrl+Enter). Chỉ giữ đúng nét tô; phần còn lại trong suốt.'+(' Cần phân đoạn lại.' if stale else '')
        if METHODS[self.method_combo.currentIndex()]=='auto':
            hint='Tự động: '+getattr(self,'auto_hint','Phân tích màu và độ sáng khi chạy')+' → Phân đoạn (Ctrl+Enter). Có thể chọn thủ công.'
            if self.result and self.result.get('info',{}).get('auto_method'):
                info=self.result['info'];hint='Đã tự chọn '+NAMES[info['auto_method']]+' · '+info['auto_reason']+(' Vùng trung tâm 90% được tạo tự động; kiểm tra vật sát mép ảnh.' if info.get('auto_roi') else '')+(' Cần phân đoạn lại.' if stale else '')
        if self.canvas.tool=='polygon_fg':
            hint='Đa giác (P): bấm từng đỉnh → Enter hoặc bấm điểm đầu để khép → Phân đoạn. Backspace: bỏ điểm; Esc: hủy.'
        self.workflow_hint.setText(hint); self.workflow_hint.setVisible(loaded)
        if self.result:
            r=self.result
            provenance=f'Kết quả đã chạy: {source} · {NAMES[r["method"]]} · {r["seconds"]:.3f}s'
            if r.get('info',{}).get('auto_method'):provenance+=' → '+NAMES[r['info']['auto_method']]
            if r.get('info',{}).get('refinement_band'):provenance+=f' · Tinh chỉnh biên {r["info"]["refinement_band"]} px'
            if stale:provenance+=' · Cần phân đoạn lại'
            if not r.get('input_signature'):provenance+=' · Phiên cũ: chưa xác minh thiết lập'
        else:provenance='Chưa có kết quả · Mở ảnh và chạy phân đoạn tại Không gian xử lý'
        for label in self.result_contexts:label.setText(provenance)
        for method,control in self.lab_run_buttons.items():
            target=method if method!='grabcut' else ['grabcut_rect','grabcut_interactive','hybrid_kmeans','hybrid_otsu'][self.lab_grab_mode.currentIndex()]
            control.setEnabled(self.can_segment(target))
            control.setToolTip('Chạy trên ảnh hiện tại' if control.isEnabled() else 'Mở ảnh, khoanh vùng hoặc đánh dấu tiền cảnh tại Không gian xử lý')
        count=self.dataset_table.rowCount(); selected=sum(c.isChecked() for c in self.batch_checks.values())
        selected_row=self.batch_table.currentRow()
        can_preview=0<=selected_row<len(self.batch_rows) and bool(self.batch_rows[selected_row].get('preview_mask'))
        self.batch_preview_button.setEnabled(can_preview)
        self.batch_run_button.setEnabled(bool(count and selected)); self.batch_export_button.setEnabled(bool(self.batch_rows))
        self.batch_context.setText(f'{count} ảnh · {selected} thuật toán · {len(self.batch_rows)} kết quả đã chạy'+(' · Chưa có tham chiếu: không tính IoU/Dice' if not self.reference_directory else ' · Có thư mục tham chiếu'))
        self.export_button.setText('Xuất hàng loạt' if index==4 else 'Xuất kết quả')
        self.export_button.setEnabled(bool(self.batch_rows) if index==4 else self.result is not None)
        for action in self.export_button.menu().actions():action.setVisible(index!=4)
        self.batch_export_action.setVisible(index==4)
        self.boundary_button.setEnabled(self.result is not None); self.seed_cleanup_button.setEnabled(self.result is not None); self.topic27_button.setEnabled(count>0)
        regions=5 if self.batch_variants.isChecked() else 1
        runs=count*regions
        self.experiment_plan.setText(f'Minh chứng riêng GrabCut: {count} ảnh × {regions} vùng = {runs} lượt GrabCut gốc'+(f' + {runs} lượt tinh chỉnh biên' if self.experiment_refine.isChecked() else '')+'. Opening/Closing dùng lại mặt nạ gốc; không dùng các ô chọn phương pháp ở trên.')
        self.batch_run_button.setToolTip(f'Chạy riêng {selected} phương pháp × {count} ảnh × {regions} vùng = {count*selected*regions} lượt để so sánh; không tự kết hợp kết quả. Tinh chỉnh biên chỉ áp dụng cho minh chứng GrabCut.')
        self.restore_button.setEnabled(self.runs_table.currentRow()>=0)
        self.dataset_open_button.setEnabled(self.dataset_table.currentRow()>=0)
        self.adapt_panels()

    def update_reference_links(self):
        refs={}
        if self.reference_directory:
            try:
                for path in self.reference_directory.iterdir():
                    if path.suffix.lower() in ('.png','.bmp','.jpg','.jpeg'):refs.setdefault(path.stem.casefold(),[]).append(path.name)
            except OSError:
                refs=None
        for row in range(self.dataset_table.rowCount()):
            key=Path(self.dataset_table.item(row,0).text()).stem.casefold()
            matches=refs.get(key,[]) if refs is not None else []
            text=('Không đọc được thư mục' if refs is None else 'Chưa chọn thư mục' if not self.reference_directory else 'Không tìm thấy' if not matches else 'Trùng tên: cần kiểm tra' if len(matches)>1 else matches[0])
            item=QTableWidgetItem(text); item.setToolTip(text); self.dataset_table.setItem(row,3,item)
        self.rebuild_batch_input_tree()

    def rebuild_batch_input_tree(self):
        tree=self.batch_input_tree
        from .icons import icon
        expanded={tree.topLevelItem(0).child(i).toolTip(0) for i in range(tree.topLevelItem(0).childCount()) if tree.topLevelItem(0).child(i).isExpanded()} if tree.topLevelItemCount() else set()
        tree.clear()
        count=self.dataset_table.rowCount()
        root=QTreeWidgetItem(tree,[f'Ảnh đầu vào ({count})'])
        root.setIcon(0,icon('dataset'))
        root.setToolTip(0,'Chọn thư mục ảnh trên thanh công cụ để thay danh sách.')
        for row in range(count):
            source=self.dataset_table.item(row,2).text()
            image=QTreeWidgetItem(root,[self.dataset_table.item(row,0).text()])
            image.setIcon(0,icon('workspace'))
            image.setData(0,Qt.ItemDataRole.UserRole,row);image.setToolTip(0,source)
            reference=self.dataset_table.item(row,3).text()
            mask=QTreeWidgetItem(image,['Mặt nạ: '+reference])
            mask.setIcon(0,icon('rectangle'))
            mask.setToolTip(0,str(self.reference_directory/reference) if self.reference_directory and reference not in ('Không tìm thấy','Chưa chọn thư mục','Trùng tên: cần kiểm tra','Không đọc được thư mục') else reference)
            image.setExpanded(source in expanded)
        root.setExpanded(True)
        if not count:QTreeWidgetItem(root,['Chưa chọn thư mục ảnh'])

    def select_batch_tree_item(self):
        item=self.batch_input_tree.currentItem()
        row=item.data(0,Qt.ItemDataRole.UserRole) if item else None
        if isinstance(row,int):self.dataset_table.selectRow(row)
        else:self.dataset_table.clearSelection();self.dataset_table.setCurrentCell(-1,-1)
        self.refresh_experience()

    def open_batch_tree_item(self,item,column):
        row=item.data(0,Qt.ItemDataRole.UserRole)
        if isinstance(row,int):self.dataset_open(row,0)

    def refresh_post_controls(self,*args):
        op=self.morph_combo.currentText()
        self.blur_threshold.setVisible(op=='Gaussian Blur')
        self.kernel_shape.setVisible(op in ('Opening','Closing','Erosion','Dilation','Đường biên'))
        self.kernel_combo.setVisible(op!='Lấp lỗ'); self.morph_iterations.setVisible(op!='Lấp lỗ')

    def toggle_panel(self,name,visible):
        if visible and self.width()<1200:
            other=self.folder_toggle if name=='properties' else self.properties_toggle
            other.setChecked(False)
        self.adapt_panels()

    def adapt_panels(self):
        if not hasattr(self,'workspace_split'):return
        compact=self.width()<1200
        if compact and self.folder_toggle.isChecked() and self.properties_toggle.isChecked():
            self.folder_toggle.setChecked(False)
        if compact and self.properties_toggle.isChecked() and self.preview_toggle.isChecked():
            self.preview_toggle.setChecked(False)
        if hasattr(self,'compare_grid'):
            panels=self.comparison_panels if self.compare_mode.currentIndex()==1 else [self.comparison_panels[0],self.comparison_panels[3]]
            for panel in self.comparison_panels:self.compare_grid.removeWidget(panel)
            for i,panel in enumerate(panels):self.compare_grid.addWidget(panel,i//2,i%2)

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,'batch_context'):QTimer.singleShot(0,self.adapt_panels)

    def show_help(self):
        dialog=QDialog(self); dialog.setWindowTitle('Hướng dẫn ColorSeg Studio'); dialog.resize(700,560)
        layout=QVBoxLayout(dialog); browser=QTextBrowser(); browser.setOpenExternalLinks(False)
        browser.setHtml('''<h2>Từ ảnh gốc đến kết quả</h2>
<p><b>1. Mở ảnh:</b> dấu + hoặc Ctrl+O. Mở thư mục từ menu Tệp để duyệt cây ảnh.</p>
<p><b>2. Chọn đối tượng:</b> M khoanh vùng; F đánh dấu phần cần giữ; B đánh dấu nền. GrabCut cần vùng hoặc nét tiền cảnh. K-Means/Otsu có thể chạy toàn ảnh.</p>
<p><b>3. Phân đoạn:</b> Ctrl+Enter. Có thể Hủy xử lý; kết quả trước được giữ nếu lỗi. Đổi nét hoặc cấu hình thì chạy lại. Bút Shift+F/Shift+B sửa trực tiếp mặt nạ hiện tại.</p>
<p><b>4. Kiểm tra:</b> cuộn để phóng, H di chuyển, Ctrl+0 vừa khung. So sánh ảnh gốc và mặt nạ; hậu kỳ trong Thuộc tính. Ctrl+Z hoàn tác, Ctrl+Shift+Z làm lại.</p>
<p><b>5. Đánh giá:</b> chọn mặt nạ tham chiếu độc lập, cùng kích thước: trắng là đối tượng, đen là nền. IoU = giao/hợp; Dice = 2×giao/tổng diện tích. Cả hai từ 0 đến 1, càng cao càng tốt. Không có tham chiếu thì không có chỉ số. Chỉ bỏ qua xám128 khi bộ dữ liệu quy định vùng biên không chắc chắn.</p>
<p><b>6. Lưu và xuất:</b> Ctrl+S lưu dự án để sửa tiếp. Xuất PNG giữ nền trong suốt; JPEG dùng nền trắng. Xuất báo cáo ảnh hiện tại khác với Xuất hàng loạt trên trang thực nghiệm.</p>
<h3>Thực nghiệm hàng loạt</h3><p>Vào Thực nghiệm hàng loạt, chọn thư mục ảnh và thư mục mặt nạ chuẩn với tên tệp trùng tên ảnh. Chọn thuật toán rồi chạy. “Đã chạy” chỉ là tác vụ thành công, không phải ảnh được phân đoạn hoàn hảo. Đổi thư mục ảnh không xóa báo cáo đã chạy trước.</p>
<h3>Tinh chỉnh và mục tiêu99%</h3><p>Phòng thuật toán → GrabCut/Hybrid: Tinh chỉnh đường biên để chỉ tối ưu dải gần ranh giới; Giữ các vùng có nét tiền cảnh để bỏ vùng rời không được đánh dấu. Đánh dấu F trong mỗi đối tượng cần giữ. Các bước có thể làm điểm giảm; quay lại Lịch sử nếu cần. Trang Đánh giá báo đạt/chưa đạt IoU99% khi có tham chiếu độc lập. Thực nghiệm hàng loạt có nút Khảo sát đề27 lưu ảnh vùng khoanh, mặt nạ, CSV và JSON.</p><h3>Phím tắt</h3><p>F1 trợ giúp · Alt+1…9 chuyển trang · M khoanh vùng · F/B tiền cảnh/nền · E tẩy nét · H di chuyển · Shift+F/B sửa mặt nạ · Ctrl+Enter phân đoạn · Ctrl+S lưu.</p>
<p>Ảnh và dữ liệu được xử lý cục bộ. Kết quả cần được kiểm tra; ứng dụng không bảo đảm đúng mọi pixel.</p>''')
        search=QLineEdit(); search.setPlaceholderText('Tìm trong hướng dẫn…'); search.setAccessibleName('Tìm trong hướng dẫn'); search.textChanged.connect(lambda text:browser.moveCursor(QTextCursor.MoveOperation.Start)); search.returnPressed.connect(lambda:browser.find(search.text())); layout.addWidget(search); layout.addWidget(browser); buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Close); buttons.rejected.connect(dialog.reject); layout.addWidget(buttons); dialog.exec()
