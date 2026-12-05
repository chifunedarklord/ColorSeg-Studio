from PySide6.QtCore import QObject, QRunnable, Signal
from ..algorithms import Cancelled

class Signals(QObject):
    progress=Signal(str)
    result=Signal(object)
    error=Signal(str)
    finished=Signal()


class Task(QRunnable):
    def __init__(self,fn,cancel):super().__init__(); self.fn=fn; self.cancel=cancel; self.signals=Signals()
    def run(self):
        try:self.signals.result.emit(self.fn(self.cancel.is_set,self.signals.progress.emit))
        except Cancelled:self.signals.error.emit('Đã hủy xử lý. Kết quả trước đó được giữ nguyên.')
        except Exception as e:self.signals.error.emit(str(e))
        finally:self.signals.finished.emit()

