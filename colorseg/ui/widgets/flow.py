"""Wrapping desktop action rows; preserve native focus order."""
from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtWidgets import QLayout


class FlowLayout(QLayout):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.items=[]
        self.setSpacing(8)
        self.setContentsMargins(12,8,12,8)

    def addItem(self,item):self.items.append(item)
    def count(self):return len(self.items)
    def itemAt(self,index):return self.items[index] if 0<=index<len(self.items) else None
    def takeAt(self,index):return self.items.pop(index) if 0<=index<len(self.items) else None
    def expandingDirections(self):return Qt.Orientation(0)
    def hasHeightForWidth(self):return True
    def heightForWidth(self,width):return self.arrange(QRect(0,0,width,0),False)
    def setGeometry(self,rect):super().setGeometry(rect); self.arrange(rect,True)
    def sizeHint(self):return self.minimumSize()
    def minimumSize(self):
        size=QSize()
        for item in self.items:
            if not item.isEmpty():size=size.expandedTo(item.minimumSize())
        m=self.contentsMargins()
        return size+QSize(m.left()+m.right(),m.top()+m.bottom())
    def arrange(self,rect,apply):
        m=self.contentsMargins(); area=rect.adjusted(m.left(),m.top(),-m.right(),-m.bottom())
        x=area.x(); y=area.y(); height=0
        for item in self.items:
            if item.isEmpty():continue
            size=item.sizeHint(); width=min(size.width(),max(1,area.width()))
            if x+width>area.right()+1 and height:
                x=area.x(); y+=height+self.spacing(); height=0
            if apply:item.setGeometry(QRect(x,y,width,size.height()))
            x+=width+self.spacing(); height=max(height,size.height())
        return y+height-rect.y()+m.bottom()
