from PySide6.QtCore import Qt, QRectF, QPointF, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QImage, QPolygonF
from PySide6.QtWidgets import QWidget, QVBoxLayout, QPushButton, QLabel




class Canvas(QWidget):
    changed = Signal()
    active_changed = Signal()
    zoom_changed = Signal(int)
    open_requested = Signal()

    def __init__(self):
        super().__init__()
        self.setMinimumSize(280, 230)
        self.image = QImage()
        self.display_image = None
        self.show_markers = True
        self.tool = 'rectangle'
        self.brush_size = 18
        self.opacity = 0.7
        self.zoom = 1.0
        self.pan = QPointF()
        self.strokes = []
        self.future = []
        self.active = None
        self.last = None
        self.polygon_hover = None
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        self.empty_panel = QWidget(self)
        layout = QVBoxLayout(self.empty_panel)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(14)
        self.open_button = QPushButton('+')
        self.open_button.setObjectName('openImagePlus')
        self.open_button.setFixedSize(84,84)
        self.open_button.setStyleSheet('QPushButton {font-size:48px; font-weight:200; color:#a9c7f1; background:#293341; border:1px dashed #6b829f; border-radius:18px;} QPushButton:hover {background:#35465b; border-color:#9ac4fc;}')
        self.open_button.setToolTip('Mở thư mục và chọn ảnh')
        self.open_button.setAccessibleName('Chọn ảnh để bắt đầu')
        self.open_button.clicked.connect(self.open_requested.emit)
        layout.addWidget(self.open_button,0,Qt.AlignmentFlag.AlignHCenter)
        title=QLabel('Chọn ảnh để bắt đầu'); title.setAlignment(Qt.AlignmentFlag.AlignCenter); title.setStyleSheet('font-size:18px; color:#dbe4ef;')
        hint=QLabel('Bấm + để chọn ảnh trong thư mục\nhoặc kéo thả ảnh vào đây'); hint.setAlignment(Qt.AlignmentFlag.AlignCenter); hint.setStyleSheet('color:#8995a6; font-size:12px;')
        layout.addWidget(title); layout.addWidget(hint)
        self.empty_panel.setFixedSize(360,240)
        self.empty_panel.setStyleSheet('QWidget {background:transparent;}')

    def sync_empty(self):
        self.empty_panel.setVisible(self.image.isNull())
        self.update()

    def resizeEvent(self,event):
        self.empty_panel.move((self.width()-360)//2,(self.height()-240)//2)
        self.emit_zoom()
        super().resizeEvent(event)

    def image_rect(self):
        if self.image.isNull():return QRectF()
        scale = min((self.width()-70)/self.image.width(), (self.height()-65)/self.image.height()) * self.zoom
        size = self.image.size() * scale
        return QRectF((self.width()-size.width())/2+self.pan.x(), (self.height()-size.height())/2+self.pan.y(), size.width(), size.height())

    def point(self, pos):
        r = self.image_rect()
        return QPointF(max(0,min(self.image.width()-1,(pos.x()-r.x())/r.width()*self.image.width())), max(0,min(self.image.height()-1,(pos.y()-r.y())/r.height()*self.image.height())))

    def paintEvent(self, event):
        p = QPainter(self); p.fillRect(self.rect(), QColor('#1b1c1e'))
        p.setPen(QColor('#242528'))
        for x in range(0,self.width(),24):
            for y in range(0,self.height(),24): p.drawPoint(x,y)
        if self.image.isNull():return
        r = self.image_rect()
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, r.width()/self.image.width()<1)
        p.save(); p.setClipRect(r)
        if self.display_image is not None and self.display_image.hasAlphaChannel():
            visible=r.intersected(QRectF(self.rect()))
            for x in range(int(visible.left())//16*16,int(visible.right())+16,16):
                for y in range(int(visible.top())//16*16,int(visible.bottom())+16,16):
                    p.fillRect(x,y,16,16,QColor('#44474d' if ((x-int(r.left()))//16+(y-int(r.top()))//16)%2 else '#34373c'))
        p.drawImage(r, self.display_image if self.display_image is not None else self.image); p.restore()
        if not self.show_markers and not (self.active and self.active[0]=='polygon_fg'):return
        overlay=QImage(self.size(),QImage.Format.Format_ARGB32_Premultiplied); overlay.fill(Qt.GlobalColor.transparent)
        marks=QPainter(overlay); marks.setClipRect(r); marks.translate(r.topLeft()); marks.scale(r.width()/self.image.width(), r.height()/self.image.height())
        for stroke in (self.strokes if self.show_markers else []) + ([self.active] if self.active else []):
            kind, points, size = stroke
            marks.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear if kind=='eraser' else QPainter.CompositionMode.CompositionMode_SourceOver)
            color = {'rectangle':'#64a7ff','fg':'#60d7a1','bg':'#ff737d','pfg':'#c4df67','pbg':'#edb564','mask_fg':'#89e5bd','mask_bg':'#f69eaa'}.get(kind,'#ffffff')
            marks.setOpacity(self.opacity); marks.setPen(QPen(QColor(color), 3 if kind=='rectangle' else size, Qt.PenStyle.DashLine if kind=='rectangle' else Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            if kind=='polygon_fg':
                marks.setPen(QPen(QColor('#60d7a1'),1))
                marks.setBrush(QColor(96,215,161,65))
                if stroke is self.active:
                    preview=points+([self.polygon_hover] if self.polygon_hover is not None else [])
                    marks.drawPolyline(QPolygonF(preview))
                else:marks.drawPolygon(QPolygonF(points))
                for point in points:marks.drawEllipse(point,2,2)
                marks.setBrush(Qt.BrushStyle.NoBrush)
            elif kind == 'rectangle': marks.drawRect(QRectF(points[0],points[-1]).normalized())
            else:
                if len(points)==1: marks.drawPoint(points[0])
                for a,b in zip(points,points[1:]): marks.drawLine(a,b)
        marks.end(); p.drawImage(0,0,overlay); p.end()

    def mousePressEvent(self, e):
        if e.button()!=Qt.MouseButton.LeftButton or self.image.isNull(): return
        self.last=e.position()
        if self.tool=='pan': return
        if not self.image_rect().contains(e.position()): return
        self.setFocus()
        if self.tool=='polygon_fg':
            point=self.point(e.position())
            if self.active is None:self.active=('polygon_fg',[point],1)
            elif len(self.active[1])>=3 and (point-self.active[1][0]).manhattanLength()*self.image_rect().width()/self.image.width()<10:
                self.finish_polygon();return
            else:self.active[1].append(point)
            self.polygon_hover=point;self.update();return
        self.active=(self.tool,[self.point(e.position())],self.brush_size)
        self.active_changed.emit()
        self.update()

    def mouseMoveEvent(self,e):
        if self.last is not None and self.tool=='pan' and e.buttons() & Qt.MouseButton.LeftButton:
            self.pan += e.position()-self.last; self.last=e.position(); self.update()
        if self.active:
            if self.active[0]=='polygon_fg':
                self.polygon_hover=self.point(e.position());self.update();return
            self.active[1].append(self.point(e.position())); self.update()
            self.active_changed.emit()

    def mouseReleaseEvent(self,e):
        if e.button()!=Qt.MouseButton.LeftButton:return
        if self.active and self.active[0]=='polygon_fg':self.last=None;return
        if self.active:
            self.strokes.append(self.active); self.active=None; self.future.clear(); self.changed.emit()
        self.last=None; self.update()

    def finish_polygon(self):
        if self.active and self.active[0]=='polygon_fg' and len(self.active[1])>=3:
            self.strokes.append(self.active);self.active=None;self.polygon_hover=None
            self.future.clear();self.changed.emit();self.update()

    def mouseDoubleClickEvent(self,e):
        if self.tool=='polygon_fg' and e.button()==Qt.MouseButton.LeftButton:self.finish_polygon()

    def keyPressEvent(self,e):
        if self.active and self.active[0]=='polygon_fg':
            if e.key() in (Qt.Key.Key_Return,Qt.Key.Key_Enter):self.finish_polygon();return
            if e.key()==Qt.Key.Key_Escape:self.cancel_active();return
            if e.key() in (Qt.Key.Key_Backspace,Qt.Key.Key_Delete):
                self.active[1].pop()
                if not self.active[1]:self.cancel_active()
                self.update();return
        super().keyPressEvent(e)

    def cancel_active(self):
        self.active=None;self.last=None;self.polygon_hover=None
        self.active_changed.emit();self.update()

    def wheelEvent(self,e):
        if self.image.isNull():return
        self.set_zoom(self.zoom*(1.12 if e.angleDelta().y()>0 else 1/1.12))

    def set_zoom(self,value):
        self.zoom=max(.05,min(64,value)); self.emit_zoom(); self.update()

    def fit_image(self):
        self.pan=QPointF()
        self.set_zoom(1)

    def emit_zoom(self):
        self.zoom_changed.emit(round(self.image_rect().width()/self.image.width()*100) if not self.image.isNull() else 100)

    def undo(self):
        if self.active:self.cancel_active();return
        if self.strokes: self.future.append(self.strokes.pop()); self.changed.emit(); self.update()

    def redo(self):
        if self.future: self.strokes.append(self.future.pop()); self.changed.emit(); self.update()

    def reset(self):
        self.strokes.clear(); self.future.clear(); self.active=None; self.last=None; self.pan=QPointF(); self.set_zoom(1); self.changed.emit()
