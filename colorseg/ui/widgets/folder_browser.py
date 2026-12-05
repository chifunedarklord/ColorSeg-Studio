from pathlib import Path
from PySide6.QtCore import QDir, Signal
from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel, QPushButton, QTreeView, QFileSystemModel


class FolderBrowser(QWidget):
    image_selected = Signal(str)
    browse_requested = Signal()

    def __init__(self):
        super().__init__()
        self.root_path=None
        self.setMinimumWidth(170)
        self.setMaximumWidth(300)
        layout=QVBoxLayout(self); layout.setContentsMargins(10,10,10,10)
        heading=QLabel('THƯ MỤC ẢNH'); heading.setStyleSheet('color:#9baac0; font-size:11px; font-weight:600;'); layout.addWidget(heading)
        choose=QPushButton('Chọn thư mục…'); choose.clicked.connect(self.browse_requested.emit); layout.addWidget(choose)
        self.root_label=QLabel('Chưa chọn thư mục'); self.root_label.setWordWrap(True); layout.addWidget(self.root_label)
        self.model=QFileSystemModel(self)
        self.model.setReadOnly(True)
        self.model.setFilter(QDir.Filter.AllDirs|QDir.Filter.Files|QDir.Filter.NoDotAndDotDot)
        self.model.setNameFilters(['*.png','*.jpg','*.jpeg','*.bmp','*.webp','*.tif','*.tiff'])
        self.model.setNameFilterDisables(False)
        self.tree=QTreeView(); self.tree.setModel(self.model); self.tree.setHeaderHidden(True)
        for column in range(1,4):self.tree.hideColumn(column)
        self.tree.setIndentation(16); self.tree.setAnimated(True); self.tree.setMinimumWidth(140)
        self.tree.setStyleSheet('QTreeView {background:#24262a; border:0;} QTreeView::item {padding:5px 0;} QTreeView::item:selected {background:#334863;}')
        self.tree.doubleClicked.connect(self.open_index); layout.addWidget(self.tree,1)
        layout.addWidget(QLabel('Nhấp đúp ảnh để mở'))

    def set_root(self,path,force=False):
        path=Path(path).resolve()
        if not force and self.root_path and path.is_relative_to(self.root_path):return
        self.root_path=path
        self.model.setRootPath(str(path)); self.tree.setRootIndex(self.model.index(str(path)))
        self.root_label.setText(path.name); self.root_label.setToolTip(str(path))

    def open_index(self,index):
        if not self.model.isDir(index):self.image_selected.emit(self.model.filePath(index))
