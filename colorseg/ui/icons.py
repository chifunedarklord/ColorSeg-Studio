"""Small consistent vector icons, rendered locally without external assets."""
from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QIcon, QPixmap, QPainter
from PySide6.QtSvg import QSvgRenderer

PATHS = {
    'polygon_fg':'<path d="M4 5l15-2 2 14-12 5-6-9z"/><circle cx="4" cy="5" r="2"/><circle cx="19" cy="3" r="2"/><circle cx="21" cy="17" r="2"/><circle cx="9" cy="22" r="2"/>',
    'undo':'<path d="M4 10h10a6 6 0 0 1 0 12M4 10l5-5M4 10l5 5"/>',
    'redo':'<path d="M20 10H10a6 6 0 0 0 0 12M20 10l-5-5M20 10l-5 5"/>',
    'fit':'<path d="M3 9V3h6M15 3h6v6M21 15v6h-6M9 21H3v-6"/><rect x="7" y="7" width="10" height="10" rx="1"/>',
    'lab':'<path d="M9 3h6M10 3v7L4 19a1 1 0 0 0 1 2h14a1 1 0 0 0 1-2l-6-9V3M7 16h10"/><circle cx="11" cy="17" r=".6"/>',
    'home':'<path d="m3 10 9-7 9 7v10H3z"/><path d="M9 20v-7h6v7"/>',
    'workspace':'<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 4v16M7 15l4-4 4 4 3-3 3 3"/>',
    'metrics':'<path d="M4 3v17h17M8 16v-5m5 5V6m5 10v-8"/>',
    'compare':'<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M12 4v16M6 12h3m6 0h3"/>',
    'history':'<path d="M4 8a9 9 0 1 1-1 7M3 3v6h6M12 7v5l3 2"/>',
    'dataset':'<rect x="3" y="7" width="15" height="14" rx="2"/><path d="M7 3h14v14M6 17l4-5 5 5"/><circle cx="7" cy="11" r="1"/>',
    'batch':'<path d="M3 5h7M3 12h7M3 19h7m4-14 7 7-7 7z"/>',
    'settings':'<path d="M4 6h16M4 12h16M4 18h16"/><circle cx="9" cy="6" r="2" fill="#25272b"/><circle cx="16" cy="12" r="2" fill="#25272b"/><circle cx="8" cy="18" r="2" fill="#25272b"/>',
    'info':'<circle cx="12" cy="12" r="9"/><path d="M12 11v6m0-10v1"/>',
    'rectangle':'<rect x="4" y="5" width="16" height="14" rx="1" stroke-dasharray="3 2"/>',
    'fg':'<path d="m5 15 10-11 5 5-11 10-5 1zM12 7l5 5M5 15l4 4"/><path d="M3 4h6M6 1v6"/>',
    'bg':'<path d="m5 15 10-11 5 5-11 10-5 1zM12 7l5 5M5 15l4 4M2 4h7"/>',
    'pfg':'<circle cx="12" cy="12" r="8" stroke-dasharray="3 3"/><path d="M8 12h8m-4-4v8"/>',
    'pbg':'<circle cx="12" cy="12" r="8" stroke-dasharray="3 3"/><path d="M8 12h8"/>',
    'eraser':'<path d="m4 13 9-9a2 2 0 0 1 3 0l5 5-11 11H7l-3-3a3 3 0 0 1 0-4zM8 9l9 8M10 20h11"/>',
    'pan':'<path d="M8 12V6a2 2 0 0 1 4 0v5-7a2 2 0 0 1 4 0v7-5a2 2 0 0 1 4 0v9c0 4-3 6-7 6-3 0-5-2-7-5l-3-4a2 2 0 0 1 3-2l2 2"/>',
    'properties':'<path d="M4 6h16M4 12h16M4 18h16"/><circle cx="8" cy="6" r="2"/><circle cx="16" cy="12" r="2"/><circle cx="10" cy="18" r="2"/>',
}


def icon(name, color='#b9c1ce'):
    svg=f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">{PATHS[name]}</svg>'
    renderer=QSvgRenderer(QByteArray(svg.encode()))
    pixmap=QPixmap(48,48); pixmap.fill(Qt.GlobalColor.transparent)
    painter=QPainter(pixmap); renderer.render(painter); painter.end()
    result=QIcon(pixmap)
    return result
