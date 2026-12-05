from PySide6.QtWidgets import QLabel, QPushButton, QWidget, QVBoxLayout, QTableWidget, QTableWidgetItem, QHeaderView

def label(text, name=None):
    w=QLabel(text)
    if name: w.setObjectName(name)
    w.setWordWrap(True)
    return w


def button(text, callback=None, primary=False):
    w=QPushButton(text)
    if primary: w.setObjectName('primary')
    if callback: w.clicked.connect(callback)
    return w


def column(margins=16):
    w=QWidget(); lay=QVBoxLayout(w); lay.setContentsMargins(margins,margins,margins,margins); lay.setSpacing(12)
    return w,lay


def table(headers, rows):
    t=QTableWidget(len(rows),len(headers)); t.setHorizontalHeaderLabels(headers)
    t.setMinimumHeight(210); t.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows); t.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
    t.verticalHeader().hide(); t.setAlternatingRowColors(True)
    t.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    for r,row in enumerate(rows):
        for c,value in enumerate(row): t.setItem(r,c,QTableWidgetItem(str(value)))
    return t

