"""Consistent Save dialogs, independent of Linux desktop file portals."""
import re
from pathlib import Path
from PySide6.QtWidgets import QFileDialog, QLabel, QDialog, QLineEdit


class SaveFileDialog(QFileDialog):
    def __init__(self,parent,title,filters,filename,directory):
        super().__init__(parent)
        # Set before other properties: always use Qt's save UI, not a desktop portal.
        self.setOption(QFileDialog.Option.DontUseNativeDialog,True)
        self.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
        self.setFileMode(QFileDialog.FileMode.AnyFile)
        self.setOption(QFileDialog.Option.DontConfirmOverwrite,False)
        self.setWindowTitle(title)
        self.setNameFilters(filters.split(';;'))
        self.setDirectory(str(directory))
        self._extensions={}
        for name_filter in self.nameFilters():
            extensions=re.findall(r'\*\.([a-zA-Z0-9]+)',name_filter)
            if extensions:self._extensions[name_filter]='.'+extensions[0].lower()
        self.setLabelText(QFileDialog.DialogLabel.Accept,'Lưu')
        self.setLabelText(QFileDialog.DialogLabel.Reject,'Hủy')
        self.setLabelText(QFileDialog.DialogLabel.FileName,'Tên tệp:')
        self.setLabelText(QFileDialog.DialogLabel.FileType,'Định dạng:')
        self.setLabelText(QFileDialog.DialogLabel.LookIn,'Thư mục:')
        suffix=Path(filename).suffix.lower()
        initial=next((f for f,e in self._extensions.items() if e==suffix),self.nameFilters()[0])
        self.selectNameFilter(initial)
        self.setDefaultSuffix(self._extensions[initial].lstrip('.'))
        self.selectFile(filename)
        self.filterSelected.connect(self.update_extension)
        hint=QLabel('Chọn thư mục đích, nhập tên tệp rồi bấm Lưu.',self)
        hint.setWordWrap(True)
        self.layout().addWidget(hint,self.layout().rowCount(),0,1,self.layout().columnCount())
        self.resize(860,580)

    def update_extension(self,name_filter):
        extension=self._extensions[name_filter]
        files=self.selectedFiles()
        if files:
            path=Path(files[0])
            if not path.is_dir():
                name=path.name
                if path.suffix.lower() in self._extensions.values():name=path.stem+extension
                elif not path.suffix:name+=extension
                self.findChild(QLineEdit,'fileNameEdit').setText(name)
        self.setDefaultSuffix(extension.lstrip('.'))

    def accept(self):
        files=self.selectedFiles()
        if files:
            path=Path(files[0])
            if not path.is_dir():
                suffix=path.suffix.lower()
                # An explicitly typed supported extension determines the actual format.
                matching=next((f for f,e in self._extensions.items() if e==suffix),None)
                if matching:self.selectNameFilter(matching)
                else:path=Path(str(path)+self._extensions[self.selectedNameFilter()])
                # Normalize BEFORE Qt checks whether the final filename already exists.
                self.findChild(QLineEdit,'fileNameEdit').setText(str(path))
        super().accept()


def choose_save_file(parent,title,filters,filename):
    directory=getattr(parent,'_save_directory',None)
    if directory is None:
        source=getattr(parent,'current_path',None)
        directory=Path(source).parent if source and Path(source).parent.is_dir() else Path.cwd()
    dialog=SaveFileDialog(parent,title,filters,filename,directory)
    if dialog.exec()!=QDialog.DialogCode.Accepted:return '',''
    files=dialog.selectedFiles()
    if not files:return '',''
    path=files[0]
    parent._save_directory=Path(path).parent
    return path,dialog.selectedNameFilter()
