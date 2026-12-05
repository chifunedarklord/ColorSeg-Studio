import numpy as np
from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QPainter, QColor, QPen
from PySide6.QtWidgets import QWidget

class Picture(QWidget):
    def __init__(self, text='Chưa có kết quả'):
        super().__init__(); self.picture=None; self.text=text; self.setMinimumSize(80,70)
    def set_image(self,image):self.picture=image; self.update()
    def paintEvent(self,event):
        p=QPainter(self); p.fillRect(self.rect(),QColor('#202225'))
        if self.picture is None or self.picture.isNull():
            p.setPen(QColor('#979da8')); p.drawText(self.rect().adjusted(12,12,-12,-12),Qt.AlignmentFlag.AlignCenter|Qt.TextFlag.TextWordWrap,self.text); return
        size=self.picture.size(); size.scale(self.size(),Qt.AspectRatioMode.KeepAspectRatio)
        r=QRectF((self.width()-size.width())/2,(self.height()-size.height())/2,size.width(),size.height())
        p.save(); p.setClipRect(r)
        for x in range(int(r.left()),int(r.right())+16,16):
            for y in range(int(r.top()),int(r.bottom())+16,16):p.fillRect(x,y,16,16,QColor('#41444a' if ((x-int(r.left()))//16+(y-int(r.top()))//16)%2 else '#33363b'))
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform); p.drawImage(r,self.picture); p.restore()


class BeforeAfter(Picture):
    def __init__(self):super().__init__(); self.after=None; self.position=.5
    def paintEvent(self,event):
        super().paintEvent(event)
        if self.picture is None or self.picture.isNull() or self.after is None:return
        size=self.picture.size(); size.scale(self.size(),Qt.AspectRatioMode.KeepAspectRatio)
        r=QRectF((self.width()-size.width())/2,(self.height()-size.height())/2,size.width(),size.height()); x=r.left()+r.width()*self.position
        p=QPainter(self); p.setClipRect(QRectF(x,r.top(),r.right()-x,r.height())); p.fillRect(r,QColor('#42464d')); p.drawImage(r,self.after); p.setClipping(False); p.setPen(QPen(QColor('#93bafa'),2)); p.drawLine(int(x),int(r.top()),int(x),int(r.bottom()))


class Plot(QWidget):
    def __init__(self):
        super().__init__(); self.values=[]; self.title='Chưa có dữ liệu'; self.setMinimumSize(240,230); self.setMouseTracking(True)
    def set_values(self,values,title):
        self.values=list(values); self.title=title
        text=title
        if self.values:text+=f' · {len(self.values)} giá trị · đầu {self.values[0]:.4g} · cuối {self.values[-1]:.4g}'
        self.setAccessibleName('Biểu đồ thuật toán'); self.setAccessibleDescription(text); self.setToolTip(text); self.update()
    def mouseMoveEvent(self,event):
        if len(self.values)<2:return
        r=self.rect().adjusted(65,65,-22,-52)
        index=round(max(0,min(1,(event.position().x()-r.left())/max(1,r.width())))*(len(self.values)-1))
        histogram='histogram' in self.title.lower()
        self.setToolTip(f'{"Mức sáng" if histogram else "Vòng lặp"}: {index if histogram else index+1} · {self.values[index]:.6g}')
    def paintEvent(self,event):
        p=QPainter(self); p.fillRect(self.rect(),QColor('#22252a')); p.setPen(QColor('#d5d6da'))
        p.drawText(self.rect().adjusted(12,8,-12,-self.height()+58),Qt.TextFlag.TextWordWrap,self.title)
        if len(self.values)<2:return
        r=self.rect().adjusted(65,65,-22,-52); values=np.array(self.values,float)
        high=max(float(values.max()),1e-10); low=min(0.,float(values.min())); histogram='histogram' in self.title.lower()
        p.setPen(QPen(QColor('#7d8795'),1)); p.drawLine(r.bottomLeft(),r.bottomRight()); p.drawLine(r.bottomLeft(),r.topLeft())
        p.setPen(QColor('#b9c1ce'))
        p.drawText(8,r.top()+5,f'{high:.2g}'); p.drawText(8,r.bottom(),f'{low:.2g}')
        p.drawText(r.left(),r.bottom()+20,'0' if histogram else '1'); p.drawText(r.right()-25,r.bottom()+20,str(len(values)-1 if histogram else len(values)))
        p.drawText(r.left(),self.height()-10,'Mức sáng (0–255)' if histogram else 'Vòng lặp (lần)')
        p.drawText(r.left(),r.top()-8,'Số pixel' if histogram else 'Tổng bình phương khoảng cách')
        p.setPen(QPen(QColor('#94bfff'),2))
        points=[(r.left()+i*r.width()/(len(values)-1),r.bottom()-(float(v)-low)/(high-low)*r.height()) for i,v in enumerate(values)]
        for a,b in zip(points,points[1:]):p.drawLine(int(a[0]),int(a[1]),int(b[0]),int(b[1]))
