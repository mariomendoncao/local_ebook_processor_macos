import os
import sys
from typing import List

from PyQt6 import QtCore, QtGui, QtWidgets

from .pdf_processor import (
    load_pdf_texts,
    merge_pages_continuous,
    compute_split_offsets,
    split_text_by_offsets,
    export_blocks,
)


class PageListWidget(QtWidgets.QListWidget):
    pageToggled = QtCore.pyqtSignal(int, bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.SingleSelection)
        self.itemChanged.connect(self._on_item_changed)

    def populate(self, page_count: int):
        self.clear()
        for i in range(page_count):
            item = QtWidgets.QListWidgetItem(f"Page {i+1}")
            item.setFlags(item.flags() | QtCore.Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(QtCore.Qt.CheckState.Checked)
            self.addItem(item)

    def _on_item_changed(self, item: QtWidgets.QListWidgetItem):
        idx = self.row(item)
        included = item.checkState() == QtCore.Qt.CheckState.Checked
        self.pageToggled.emit(idx, included)

    def set_checked_range(self, start_idx: int, end_idx: int, checked: bool):
        if start_idx > end_idx:
            start_idx, end_idx = end_idx, start_idx
        for i in range(start_idx, end_idx + 1):
            item = self.item(i)
            if item is not None:
                item.setCheckState(QtCore.Qt.CheckState.Checked if checked else QtCore.Qt.CheckState.Unchecked)


class MainWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Processador Local de eBook")
        self.resize(1100, 720)

        self.pdf_path: str = None  # Optional[str]
        self.page_texts: List[str] = []
        self.page_count: int = 0
        self.included: List[bool] = []

        self._setup_ui()

    def _setup_ui(self):
        central = QtWidgets.QWidget()
        root = QtWidgets.QVBoxLayout(central)
        self.setCentralWidget(central)

        # Toolbar
        tb = QtWidgets.QToolBar()
        self.addToolBar(tb)
        open_act = QtGui.QAction("Abrir PDF", self)
        open_act.triggered.connect(self.open_pdf)
        tb.addAction(open_act)

        export_act = QtGui.QAction("Exportar", self)
        export_act.triggered.connect(self.export_blocks)
        export_act.setEnabled(False)
        self.export_act = export_act
        tb.addAction(export_act)

        # Splitter: left (pages + controls), right (preview)
        split = QtWidgets.QSplitter()
        split.setOrientation(QtCore.Qt.Orientation.Horizontal)
        root.addWidget(split, 1)

        left = QtWidgets.QWidget()
        left_layout = QtWidgets.QVBoxLayout(left)
        split.addWidget(left)

        # Range controls
        range_box = QtWidgets.QGroupBox("Intervalo de páginas")
        range_layout = QtWidgets.QHBoxLayout(range_box)
        range_layout.addWidget(QtWidgets.QLabel("Início:"))
        self.start_spin = QtWidgets.QSpinBox()
        self.start_spin.setMinimum(1)
        self.start_spin.setMaximum(1)
        range_layout.addWidget(self.start_spin)
        range_layout.addWidget(QtWidgets.QLabel("Fim:"))
        self.end_spin = QtWidgets.QSpinBox()
        self.end_spin.setMinimum(1)
        self.end_spin.setMaximum(1)
        range_layout.addWidget(self.end_spin)
        self.include_btn = QtWidgets.QPushButton("Incluir intervalo")
        self.exclude_btn = QtWidgets.QPushButton("Excluir intervalo")
        range_layout.addWidget(self.include_btn)
        range_layout.addWidget(self.exclude_btn)
        self.include_btn.clicked.connect(lambda: self.apply_range(True))
        self.exclude_btn.clicked.connect(lambda: self.apply_range(False))

        left_layout.addWidget(range_box)

        # Page list with checkboxes
        self.page_list = PageListWidget()
        self.page_list.pageToggled.connect(self.on_page_toggled)
        self.page_list.currentRowChanged.connect(self.on_page_selected)
        left_layout.addWidget(self.page_list, 1)

        # Options
        opts = QtWidgets.QGroupBox("Opções")
        opts_l = QtWidgets.QGridLayout(opts)
        self.pages_per_block = QtWidgets.QSpinBox()
        self.pages_per_block.setRange(1, 1000)
        self.pages_per_block.setValue(50)
        opts_l.addWidget(QtWidgets.QLabel("Páginas por arquivo:"), 0, 0)
        opts_l.addWidget(self.pages_per_block, 0, 1)

        fmt_label = QtWidgets.QLabel("Formato de exportação:")
        self.format_pdf = QtWidgets.QRadioButton("PDF")
        self.format_txt = QtWidgets.QRadioButton("TXT")
        self.format_pdf.setChecked(True)
        fmt_layout = QtWidgets.QHBoxLayout()
        fmt_layout.addWidget(self.format_pdf)
        fmt_layout.addWidget(self.format_txt)
        fmt_widget = QtWidgets.QWidget()
        fmt_widget.setLayout(fmt_layout)
        opts_l.addWidget(fmt_label, 1, 0)
        opts_l.addWidget(fmt_widget, 1, 1)
        left_layout.addWidget(opts)

        # Right: preview area
        right = QtWidgets.QWidget()
        right_layout = QtWidgets.QVBoxLayout(right)
        split.addWidget(right)

        self.page_label = QtWidgets.QLabel("Nenhum PDF carregado")
        right_layout.addWidget(self.page_label)

        self.preview = QtWidgets.QTextEdit()
        self.preview.setReadOnly(True)
        right_layout.addWidget(self.preview, 1)

        nav = QtWidgets.QHBoxLayout()
        self.prev_btn = QtWidgets.QPushButton("Anterior")
        self.next_btn = QtWidgets.QPushButton("Próxima")
        self.prev_btn.clicked.connect(self.goto_prev)
        self.next_btn.clicked.connect(self.goto_next)
        nav.addStretch(1)
        nav.addWidget(self.prev_btn)
        nav.addWidget(self.next_btn)
        right_layout.addLayout(nav)

        self.statusBar().showMessage("Pronto")

    # ---------------------------- Handlers ----------------------------

    def open_pdf(self):
        path, _ = QtWidgets.QFileDialog.getOpenFileName(self, "Abrir PDF", os.path.expanduser("~"), "Arquivos PDF (*.pdf)")
        if not path:
            return
        try:
            self.statusBar().showMessage("Carregando PDF…")
            QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.CursorShape.WaitCursor)
            loaded = load_pdf_texts(path)
        except Exception as e:
            QtWidgets.QApplication.restoreOverrideCursor()
            QtWidgets.QMessageBox.critical(self, "Erro", f"Falha ao carregar PDF:\n{e}")
            return
        finally:
            QtWidgets.QApplication.restoreOverrideCursor()

        self.pdf_path = path
        self.page_texts = loaded.page_texts
        self.page_count = loaded.page_count
        self.included = [True] * self.page_count

        self.page_list.populate(self.page_count)
        self.start_spin.setMaximum(max(1, self.page_count))
        self.end_spin.setMaximum(max(1, self.page_count))
        self.page_list.setCurrentRow(0 if self.page_count else -1)
        self.export_act.setEnabled(self.page_count > 0)
        self.statusBar().showMessage(f"Carregado {os.path.basename(path)} com {self.page_count} página(s)")

    def on_page_toggled(self, idx: int, included: bool):
        if 0 <= idx < len(self.included):
            self.included[idx] = included

    def on_page_selected(self, row: int):
        if row < 0 or row >= self.page_count:
            self.page_label.setText("Nenhuma página selecionada")
            self.preview.setPlainText("")
            return
        self.page_label.setText(f"Prévia — Página {row+1}")
        self.preview.setPlainText(self.page_texts[row])

    def apply_range(self, include: bool):
        if self.page_count == 0:
            return
        start = self.start_spin.value()
        end = self.end_spin.value()
        start_idx = max(0, min(self.page_count - 1, start - 1))
        end_idx = max(0, min(self.page_count - 1, end - 1))
        self.page_list.set_checked_range(start_idx, end_idx, include)
        for i in range(min(start_idx, end_idx), max(start_idx, end_idx) + 1):
            self.included[i] = include

    def get_included_indices(self) -> List[int]:
        return [i for i, inc in enumerate(self.included) if inc]

    def export_blocks(self):
        if not self.pdf_path or not self.page_texts:
            return
        include_indices = self.get_included_indices()
        if not include_indices:
            QtWidgets.QMessageBox.warning(self, "Sem páginas", "Nenhuma página selecionada para exportação.")
            return
        out_dir = QtWidgets.QFileDialog.getExistingDirectory(self, "Escolher pasta de saída", os.path.dirname(self.pdf_path))
        if not out_dir:
            return

        base_name = os.path.splitext(os.path.basename(self.pdf_path))[0] + "_clean"

        self.statusBar().showMessage("Processando texto…")
        QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.CursorShape.WaitCursor)
        try:
            merged_text, start_offsets, end_offsets = merge_pages_continuous(self.page_texts, include_indices)
            splits = compute_split_offsets(merged_text, end_offsets, self.pages_per_block.value())
            blocks = split_text_by_offsets(merged_text, splits)
        except Exception as e:
            QtWidgets.QApplication.restoreOverrideCursor()
            QtWidgets.QMessageBox.critical(self, "Erro", f"Falha no processamento:\n{e}")
            return
        finally:
            QtWidgets.QApplication.restoreOverrideCursor()

        self.statusBar().showMessage("Exportando…")
        QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.CursorShape.WaitCursor)
        try:
            export_format = "txt" if self.format_txt.isChecked() else "pdf"
            export_blocks(base_name, blocks, out_dir, export_format)
        except Exception as e:
            QtWidgets.QApplication.restoreOverrideCursor()
            QtWidgets.QMessageBox.critical(self, "Erro", f"Falha na exportação:\n{e}")
            return
        finally:
            QtWidgets.QApplication.restoreOverrideCursor()

        self.statusBar().showMessage(f"Exportados {len(blocks)} bloco(s) para {out_dir}")

    def goto_prev(self):
        row = self.page_list.currentRow()
        if row > 0:
            self.page_list.setCurrentRow(row - 1)

    def goto_next(self):
        row = self.page_list.currentRow()
        if row < self.page_list.count() - 1:
            self.page_list.setCurrentRow(row + 1)


def main():
    app = QtWidgets.QApplication(sys.argv)
    w = MainWindow()
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
