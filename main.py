import sys

import pymupdf
from PyQt6.QtCore import QRectF, QSize, Qt
from PyQt6.QtGui import QAction, QColor, QIcon, QImage, QKeySequence, QPainter, QPixmap, QShortcut
from PyQt6.QtPrintSupport import QPrintDialog, QPrinter
from PyQt6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QToolBar,
    QVBoxLayout,
    QWidget,
)


class PdfReader(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PDF Reader")
        self.resize(1000, 800)

        self.doc: pymupdf.Document | None = None
        self.page_index = 0
        self.zoom = 1.25

        self.search_matches: list[tuple[int, pymupdf.Rect]] = []
        self.current_match_index = -1
        self._searched_query = None

        self.page_label = QLabel()
        self.page_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.page_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidget(self.page_label)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.thumbnail_list = QListWidget()
        self.thumbnail_list.setViewMode(QListWidget.ViewMode.IconMode)
        self.thumbnail_list.setFlow(QListWidget.Flow.TopToBottom)
        self.thumbnail_list.setWrapping(False)
        self.thumbnail_list.setMovement(QListWidget.Movement.Static)
        self.thumbnail_list.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.thumbnail_list.setIconSize(QSize(110, 150))
        self.thumbnail_list.setGridSize(QSize(140, 190))
        self.thumbnail_list.setSpacing(4)
        self.thumbnail_list.setFixedWidth(160)
        self.thumbnail_list.currentRowChanged.connect(self._on_thumbnail_selected)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(self.thumbnail_list)
        splitter.addWidget(self.scroll_area)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)

        self.search_bar = self._build_search_bar()
        self.search_bar.hide()

        container = QWidget()
        container_layout = QVBoxLayout(container)
        container_layout.setContentsMargins(0, 0, 0, 0)
        container_layout.setSpacing(0)
        container_layout.addWidget(self.search_bar)
        container_layout.addWidget(splitter)
        self.setCentralWidget(container)

        self._build_toolbar()
        self._update_nav_state()

    def _build_search_bar(self) -> QWidget:
        bar = QWidget()
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(6, 4, 6, 4)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Find in document…")
        self.search_edit.returnPressed.connect(self.find_next)
        layout.addWidget(self.search_edit)

        self.search_count_label = QLabel("")
        self.search_count_label.setFixedWidth(90)
        layout.addWidget(self.search_count_label)

        prev_btn = QPushButton("◀")
        prev_btn.setFixedWidth(30)
        prev_btn.clicked.connect(self.find_prev)
        layout.addWidget(prev_btn)

        next_btn = QPushButton("▶")
        next_btn.setFixedWidth(30)
        next_btn.clicked.connect(self.find_next)
        layout.addWidget(next_btn)

        close_btn = QPushButton("✕")
        close_btn.setFixedWidth(30)
        close_btn.clicked.connect(self.close_search)
        layout.addWidget(close_btn)

        escape_shortcut = QShortcut(QKeySequence(Qt.Key.Key_Escape), self.search_edit)
        escape_shortcut.setContext(Qt.ShortcutContext.WidgetShortcut)
        escape_shortcut.activated.connect(self.close_search)

        return bar

    def open_search(self):
        if not self.doc:
            return
        self.search_bar.show()
        self.search_edit.setFocus()
        self.search_edit.selectAll()

    def close_search(self):
        self.search_bar.hide()
        self.search_matches = []
        self.current_match_index = -1
        self._searched_query = None
        self.page_label.setFocus()
        self.render_page()

    def find_next(self):
        self._run_search()
        if not self.search_matches:
            return
        self.current_match_index = (self.current_match_index + 1) % len(self.search_matches)
        self._go_to_match()

    def find_prev(self):
        self._run_search()
        if not self.search_matches:
            return
        self.current_match_index = (self.current_match_index - 1) % len(self.search_matches)
        self._go_to_match()

    def _run_search(self):
        query = self.search_edit.text().strip()
        if query == self._searched_query:
            return
        self._searched_query = query

        if not query or self.doc is None:
            self.search_matches = []
            self.current_match_index = -1
            self.search_count_label.setText("")
            return

        matches = []
        for i, page in enumerate(self.doc):
            for rect in page.search_for(query):
                matches.append((i, rect))
        self.search_matches = matches
        self.current_match_index = -1
        if not matches:
            self.search_count_label.setText("No results")

    def _go_to_match(self):
        page_index, rect = self.search_matches[self.current_match_index]
        self.search_count_label.setText(f"{self.current_match_index + 1} / {len(self.search_matches)}")
        if page_index != self.page_index:
            self.page_index = page_index
        self.render_page()

        mid_x = (rect.x0 + rect.x1) / 2 * self.zoom
        mid_y = (rect.y0 + rect.y1) / 2 * self.zoom
        self.scroll_area.ensureVisible(int(mid_x), int(mid_y), 50, 150)

    def _build_toolbar(self):
        toolbar = QToolBar("Main")
        toolbar.setMovable(False)
        self.addToolBar(toolbar)

        open_action = QAction("Open…", self)
        open_action.setShortcut(QKeySequence.StandardKey.Open)
        # QAction.triggered emits a checked-state boolean. Do not pass it as
        # the optional file path, or Open… returns before showing the chooser.
        open_action.triggered.connect(lambda _checked=False: self.open_file())
        toolbar.addAction(open_action)

        self.print_action = QAction("Print…", self)
        self.print_action.setShortcut(QKeySequence.StandardKey.Print)
        self.print_action.triggered.connect(self.print_document)
        self.print_action.setEnabled(False)
        toolbar.addAction(self.print_action)

        toolbar.addSeparator()

        self.prev_action = QAction("◀ Prev", self)
        self.prev_action.setShortcut(QKeySequence(Qt.Key.Key_PageUp))
        self.prev_action.triggered.connect(self.prev_page)
        toolbar.addAction(self.prev_action)

        self.page_edit = QLineEdit()
        self.page_edit.setFixedWidth(50)
        self.page_edit.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.page_edit.returnPressed.connect(self._on_page_edit)
        toolbar.addWidget(self.page_edit)

        self.page_count_label = QLabel(" / 0")
        toolbar.addWidget(self.page_count_label)

        self.next_action = QAction("Next ▶", self)
        self.next_action.setShortcut(QKeySequence(Qt.Key.Key_PageDown))
        self.next_action.triggered.connect(self.next_page)
        toolbar.addAction(self.next_action)

        toolbar.addSeparator()

        search_action = QAction("Search", self)
        search_action.setShortcut(QKeySequence.StandardKey.Find)
        search_action.triggered.connect(self.open_search)
        toolbar.addAction(search_action)

        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        toolbar.addWidget(spacer)

        toolbar.addSeparator()

        zoom_out_action = QAction("Zoom −", self)
        zoom_out_action.setShortcut(QKeySequence.StandardKey.ZoomOut)
        zoom_out_action.triggered.connect(self.zoom_out)
        toolbar.addAction(zoom_out_action)

        zoom_in_action = QAction("Zoom +", self)
        zoom_in_action.setShortcut(QKeySequence.StandardKey.ZoomIn)
        zoom_in_action.triggered.connect(self.zoom_in)
        toolbar.addAction(zoom_in_action)

        self.zoom_label = QLabel("100%")
        toolbar.addWidget(self.zoom_label)

        toolbar.addSeparator()

        exit_action = QAction("Exit", self)
        exit_action.setShortcut(QKeySequence.StandardKey.Quit)
        exit_action.triggered.connect(self.close)
        toolbar.addAction(exit_action)

    def open_file(self, path=None):
        if path is None:
            # Use Qt's file chooser instead of the platform-native GTK chooser.
            # The native chooser can fail to appear from a PyInstaller bundle
            # when the desktop integration is unavailable or mismatched.
            path, _ = QFileDialog.getOpenFileName(
                self,
                "Open PDF",
                "",
                "PDF Files (*.pdf);;All Files (*)",
                options=QFileDialog.Option.DontUseNativeDialog,
            )
        if not path:
            return
        try:
            doc = pymupdf.open(path)
        except Exception as exc:
            QMessageBox.critical(self, "Failed to open PDF", str(exc))
            return

        self.doc = doc
        self.page_index = 0
        self.search_matches = []
        self.current_match_index = -1
        self._searched_query = None
        self.search_bar.hide()
        self.setWindowTitle(f"PDF Reader — {path}")
        self._build_thumbnails()
        self.render_page()

    def _build_thumbnails(self):
        self.thumbnail_list.blockSignals(True)
        self.thumbnail_list.clear()
        matrix = pymupdf.Matrix(0.2, 0.2)
        for i, page in enumerate(self.doc):
            pix = page.get_pixmap(matrix=matrix)
            image = QImage(pix.samples, pix.width, pix.height, pix.stride, QImage.Format.Format_RGB888)
            item = QListWidgetItem(QIcon(QPixmap.fromImage(image)), f"Page {i + 1}")
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.thumbnail_list.addItem(item)
        self.thumbnail_list.blockSignals(False)
        if self.doc.page_count:
            self.thumbnail_list.setCurrentRow(0)

    def _on_thumbnail_selected(self, row: int):
        if self.doc is None or row < 0:
            return
        self.page_index = row
        self.render_page()

    def render_page(self):
        if self.doc is None:
            return

        page = self.doc[self.page_index]
        matrix = pymupdf.Matrix(self.zoom, self.zoom)
        pix = page.get_pixmap(matrix=matrix)

        image = QImage(pix.samples, pix.width, pix.height, pix.stride, QImage.Format.Format_RGB888)
        pixmap = QPixmap.fromImage(image)
        self._draw_search_highlights(pixmap)
        self.page_label.setPixmap(pixmap)

        self.page_edit.setText(str(self.page_index + 1))
        self.page_count_label.setText(f" / {self.doc.page_count}")
        self.zoom_label.setText(f"{round(self.zoom * 100)}%")
        self._update_nav_state()

        if self.thumbnail_list.currentRow() != self.page_index:
            self.thumbnail_list.blockSignals(True)
            self.thumbnail_list.setCurrentRow(self.page_index)
            self.thumbnail_list.blockSignals(False)

    def _draw_search_highlights(self, pixmap: QPixmap):
        if not self.search_matches:
            return

        painter = QPainter(pixmap)
        for i, (page_index, rect) in enumerate(self.search_matches):
            if page_index != self.page_index:
                continue
            x = round(rect.x0 * self.zoom)
            y = round(rect.y0 * self.zoom)
            w = round((rect.x1 - rect.x0) * self.zoom)
            h = round((rect.y1 - rect.y0) * self.zoom)
            color = QColor(255, 140, 0, 130) if i == self.current_match_index else QColor(255, 255, 0, 90)
            painter.fillRect(x, y, w, h, color)
        painter.end()

    def _update_nav_state(self):
        has_doc = self.doc is not None
        self.prev_action.setEnabled(has_doc and self.page_index > 0)
        self.next_action.setEnabled(has_doc and self.doc is not None and self.page_index < self.doc.page_count - 1)
        self.page_edit.setEnabled(has_doc)
        self.print_action.setEnabled(has_doc)

    def prev_page(self):
        if self.doc and self.page_index > 0:
            self.page_index -= 1
            self.render_page()

    def next_page(self):
        if self.doc and self.page_index < self.doc.page_count - 1:
            self.page_index += 1
            self.render_page()

    def _on_page_edit(self):
        if not self.doc:
            return
        try:
            target = int(self.page_edit.text()) - 1
        except ValueError:
            self.page_edit.setText(str(self.page_index + 1))
            return
        target = max(0, min(target, self.doc.page_count - 1))
        self.page_index = target
        self.render_page()

    def zoom_in(self):
        self.zoom = min(self.zoom * 1.2, 5.0)
        self.render_page()

    def zoom_out(self):
        self.zoom = max(self.zoom / 1.2, 0.2)
        self.render_page()

    def print_document(self):
        if self.doc is None:
            return

        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        printer.setFromTo(1, self.doc.page_count)

        dialog = QPrintDialog(printer, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        if printer.printRange() == QPrinter.PrintRange.PageRange:
            first_page = max(1, printer.fromPage()) - 1
            last_page = min(self.doc.page_count, printer.toPage()) - 1
        else:
            first_page = 0
            last_page = self.doc.page_count - 1

        self._render_to_printer(printer, first_page, last_page)

    def _render_to_printer(self, printer: QPrinter, first_page: int, last_page: int):
        dpi = min(printer.resolution(), 300)
        matrix = pymupdf.Matrix(dpi / 72, dpi / 72)

        painter = QPainter(printer)
        try:
            for i in range(first_page, last_page + 1):
                if i > first_page:
                    printer.newPage()

                page = self.doc[i]
                pix = page.get_pixmap(matrix=matrix)
                image = QImage(pix.samples, pix.width, pix.height, pix.stride, QImage.Format.Format_RGB888)

                page_rect = printer.pageRect(QPrinter.Unit.DevicePixel)
                scale = min(page_rect.width() / image.width(), page_rect.height() / image.height())
                draw_w = image.width() * scale
                draw_h = image.height() * scale
                x = page_rect.x() + (page_rect.width() - draw_w) / 2
                y = page_rect.y() + (page_rect.height() - draw_h) / 2
                painter.drawImage(QRectF(x, y, draw_w, draw_h), image)
        finally:
            painter.end()


def main():
    app = QApplication(sys.argv)
    window = PdfReader()
    window.show()
    if len(sys.argv) > 1:
        window.open_file(sys.argv[1])
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
