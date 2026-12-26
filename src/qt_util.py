import os

from PyQt5.QtCore import QPoint, QRect, QSize, Qt, pyqtSignal
from PyQt5.QtGui import QPixmap, QIcon
from PyQt5.QtWidgets import (
    QLayout, QPushButton, QSizePolicy, QWidget, QLabel, QTextEdit, QVBoxLayout, QDialog,
    QDialogButtonBox, QScrollArea, QTabWidget, QLineEdit, QHBoxLayout, QFileDialog, QListWidgetItem, QProgressBar,
    QGridLayout)
from functools import partial
from enum import Enum

import src.database as db
import src.util as util


class EntryView(Enum):
    COMPACT = 0
    ICON = 1
    EXTENDED = 2
    EVERYTHING = 3
    THUMBNAIL = 4


class FlowLayout(QLayout):
    def __init__(self, parent=None, margin=0, spacing=-1):
        super(FlowLayout, self).__init__(parent)

        if parent is not None:
            self.setContentsMargins(margin, margin, margin, margin)

        self.setSpacing(spacing)

        self.itemList = []

    def __del__(self):
        item = self.takeAt(0)
        while item:
            item = self.takeAt(0)

    def addItem(self, item):
        self.itemList.append(item)

    def count(self):
        return len(self.itemList)

    def itemAt(self, index):
        if index >= 0 and index < len(self.itemList):
            return self.itemList[index]

        return None

    def takeAt(self, index):
        if index >= 0 and index < len(self.itemList):
            return self.itemList.pop(index)

        return None

    def expandingDirections(self):
        return Qt.Orientations(Qt.Orientation(0))

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        height = self.doLayout(QRect(0, 0, width, 0), True)
        return height

    def setGeometry(self, rect):
        super(FlowLayout, self).setGeometry(rect)
        self.doLayout(rect, False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        size = QSize()

        for item in self.itemList:
            size = size.expandedTo(item.minimumSize())

        margin, _, _, _ = self.getContentsMargins()

        size += QSize(2 * margin, 2 * margin)
        return size

    def doLayout(self, rect, testOnly):
        x = rect.x()
        y = rect.y()
        lineHeight = 0

        for item in self.itemList:
            wid = item.widget()
            spaceX = self.spacing() + wid.style().layoutSpacing(QSizePolicy.PushButton, QSizePolicy.PushButton, Qt.Horizontal)
            spaceY = self.spacing() + wid.style().layoutSpacing(QSizePolicy.PushButton, QSizePolicy.PushButton, Qt.Vertical)
            nextX = x + item.sizeHint().width() + spaceX
            if nextX - spaceX > rect.right() and lineHeight > 0:
                x = rect.x()
                y = y + lineHeight + spaceY
                nextX = x + item.sizeHint().width() + spaceX
                lineHeight = 0

            if not testOnly:
                item.setGeometry(QRect(QPoint(x, y), item.sizeHint()))

            x = nextX
            lineHeight = max(lineHeight, item.sizeHint().height())

        return y + lineHeight - rect.y()


class EntryListing(QListWidgetItem):
    DEFAULT_COVER = None

    def __init__(self, main_window, entry: db.Entry, view: EntryView):
        super().__init__()
        self.mw = main_window
        self.entry = entry

        match view:
            case EntryView.COMPACT:
                self.set_text(True, False)
            case EntryView.ICON:
                self.set_text(True, False)
            case EntryView.EXTENDED:
                self.set_text(False, False)
            case EntryView.EVERYTHING:
                self.set_text(False, False)
            case EntryView.THUMBNAIL:
                self.setSizeHint(QSize(int(self.mw.width()), int(self.mw.height() / 6)))
                self.set_text(False, True)

    def set_text(self, compact: bool, extended: bool):
        if compact:
            self.setText(" [" + self.entry.age_rating + "] " + self.entry.author + ": " + self.entry.name)
        elif extended:
            self.setText(" " + self.entry.name
                         + "\n\n    [" + self.entry.age_rating + "] " + self.entry.author + " - " + self.entry.series
                         + " vol." + str(self.entry.vol) + "\n    " + str(self.entry.release) + ", "
                         + str(self.entry.resolution[0]) + "x" + str(self.entry.resolution[1]))
        else:
            self.setText(" " + self.entry.name
                         + "\n    [" + self.entry.age_rating + "] " + self.entry.author + " - " + self.entry.series)


class ClickLabel(QLabel):
    clicked = pyqtSignal()

    def mousePressEvent(self, ev):
        self.clicked.emit()


class LoadingDialog(QDialog):
    def __init__(self, database: db.Database, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Loading")
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)
        self.setMinimumWidth(400)
        self.database = database

        self.bar = QProgressBar()
        self.bar.setObjectName("tags_tab")
        self.label = QLabel("")
        self.button = QPushButton("Load Files")
        self.button.clicked.connect(self.start)
        self.layout = QVBoxLayout()
        self.layout.addWidget(self.bar)
        self.layout.addWidget(self.label)
        self.layout.addWidget(self.button)
        self.setLayout(self.layout)
        print("create_layout")

    def start(self):
        print("already")
        print("start_loading")
        self.database.load_files(self.bar, self.label)
        self.accept()


class ConfirmationDialog(QDialog):
    def __init__(self, text: str):
        super().__init__()

        self.setWindowTitle("Confirmation Dialog")
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)

        QBtn = QDialogButtonBox.Ok | QDialogButtonBox.Cancel

        self.buttonBox = QDialogButtonBox(QBtn)
        self.buttonBox.accepted.connect(self.accept)
        self.buttonBox.rejected.connect(self.reject)

        layout = QVBoxLayout()
        message = QLabel(text)
        layout.addWidget(message)
        layout.addWidget(self.buttonBox)
        self.setLayout(layout)


class PreferencesDialog(QDialog):
    def __init__(self, database: db.Database, parent=None):
        super().__init__(parent)
        self.database = database

        self.setWindowTitle(self.database.name + " Preferences")
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)

        QBtn = QDialogButtonBox.Ok | QDialogButtonBox.Cancel
        self.buttonBox = QDialogButtonBox(QBtn)
        self.buttonBox.accepted.connect(self.apply)
        self.buttonBox.rejected.connect(self.reject)

        label_name = QLabel("Name: ")
        self.input_name = QLineEdit(self.database.name)
        self.input_name.setPlaceholderText("Name")
        layout_name = QHBoxLayout()
        layout_name.addWidget(label_name)
        layout_name.addWidget(self.input_name)
        row_name = QWidget()
        row_name.setLayout(layout_name)

        label_apps = QLabel("App Associations")
        str_apps = "\n".join([k + ": " + v for k, v in self.database.app_associations.items()])
        print(str_apps)
        self.text_apps = QTextEdit()
        self.text_apps.setText(str_apps)

        layout = QVBoxLayout()
        layout.addWidget(row_name)
        layout.addWidget(label_apps)
        layout.addWidget(self.text_apps)
        layout.addWidget(self.buttonBox)
        self.setLayout(layout)

    def apply(self):
        self.database.name = self.input_name.text()
        dict_apps = {a.split(":")[0].strip(): a.split(":")[1].strip() for a in (self.text_apps.toPlainText()
                                                                                .replace("\"", "")
                                                                                .replace("'", "").split("\n"))}
        self.database.app_associations = dict_apps
        self.database.save_as_file(self.database.file_dir)
        self.accept()


class SortDialog(QDialog):
    def __init__(self, sorting: int, parent=None):
        super().__init__(parent)
        self.sorting = sorting

        self.setWindowTitle("Sort")
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)

        print(self.sorting)
        buttons_layout = QVBoxLayout()
        self.buttons = QWidget()
        self.buttons.setLayout(buttons_layout)
        print("layout made")

        button_path = QPushButton("PATH")
        button_path.setCheckable(True)
        button_path.setChecked(self.sorting & util.SortingElements.PATH.value != 0)
        button_path.clicked.connect(self.toggle_path)
        buttons_layout.addWidget(button_path)

        button_language = QPushButton("LANGUAGE")
        button_language.setCheckable(True)
        button_language.setChecked(self.sorting & util.SortingElements.LANGUAGE.value != 0)
        button_language.clicked.connect(self.toggle_language)
        buttons_layout.addWidget(button_language)

        button_author = QPushButton("AUTHOR")
        button_author.setCheckable(True)
        button_author.setChecked(self.sorting & util.SortingElements.AUTHOR.value != 0)
        button_author.clicked.connect(self.toggle_author)
        buttons_layout.addWidget(button_author)

        button_series = QPushButton("SERIES")
        button_series.setCheckable(True)
        button_series.setChecked(self.sorting & util.SortingElements.SERIES.value != 0)
        button_series.clicked.connect(self.toggle_series)
        buttons_layout.addWidget(button_series)

        button_volume = QPushButton("VOLUME")
        button_volume.setCheckable(True)
        button_volume.setChecked(self.sorting & util.SortingElements.VOL.value != 0)
        button_volume.clicked.connect(self.toggle_volume)
        buttons_layout.addWidget(button_volume)

        button_rating = QPushButton("AGE RATING")
        button_rating.setCheckable(True)
        button_rating.setChecked(self.sorting & util.SortingElements.RATING.value != 0)
        button_rating.clicked.connect(self.toggle_rating)
        buttons_layout.addWidget(button_rating)

        button_name = QPushButton("NAME")
        button_name.setCheckable(True)
        button_name.setChecked(self.sorting & util.SortingElements.NAME.value != 0)
        button_name.clicked.connect(self.toggle_name)
        buttons_layout.addWidget(button_name)

        button_resolution = QPushButton("RESOLUTION")
        button_resolution.setCheckable(True)
        button_resolution.setChecked(self.sorting & util.SortingElements.RESOLUTION.value != 0)
        button_resolution.clicked.connect(self.toggle_res)
        buttons_layout.addWidget(button_resolution)

        button_tags = QPushButton("TAGS")
        button_tags.setCheckable(True)
        button_tags.setChecked(self.sorting & util.SortingElements.TAGS.value != 0)
        button_tags.clicked.connect(self.toggle_tags)
        buttons_layout.addWidget(button_tags)

        print("buttons made")

        self.buttonBox = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.buttonBox.accepted.connect(self.accept)
        self.buttonBox.rejected.connect(self.reject)
        print("exit made")

        layout = QVBoxLayout()
        message = QLabel("Click to select the fields to sort by:")
        layout.addWidget(message)
        layout.addWidget(self.buttons)
        layout.addWidget(self.buttonBox)
        self.setLayout(layout)

    def toggle_path(self):
        self.sorting = self.sorting ^ util.SortingElements.PATH.value

    def toggle_language(self):
        self.sorting = self.sorting ^ util.SortingElements.LANGUAGE.value

    def toggle_author(self):
        self.sorting = self.sorting ^ util.SortingElements.AUTHOR.value

    def toggle_series(self):
        self.sorting = self.sorting ^ util.SortingElements.SERIES.value

    def toggle_volume(self):
        self.sorting = self.sorting ^ util.SortingElements.VOL.value

    def toggle_rating(self):
        self.sorting = self.sorting ^ util.SortingElements.RATING.value

    def toggle_name(self):
        self.sorting = self.sorting ^ util.SortingElements.NAME.value

    def toggle_res(self):
        self.sorting = self.sorting ^ util.SortingElements.RESOLUTION.value

    def toggle_tags(self):
        self.sorting = self.sorting ^ util.SortingElements.TAGS.value

    def get_output(self) -> int:
        return self.sorting


class FilterDialog(QDialog):
    def __init__(self, database: db.Database, start_tab: int, parent=None):
        super().__init__(parent)
        self.database = database

        self.authors = list(self.database.authors.keys())
        self.authors.sort()
        self.series = list(self.database.series.keys())
        self.series.sort()
        self.languages = list(self.database.languages.keys())
        self.languages.sort()
        self.ratings = list(self.database.age_ratings.keys())
        self.ratings.sort()
        self.tags = list(self.database.tags.keys())
        self.tags.sort()

        self.output = set()

        self.setWindowTitle("Filter")
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)
        self.setFixedWidth(720)
        self.setFixedHeight(460)

        QBtn = QDialogButtonBox.Ok | QDialogButtonBox.Cancel
        self.buttonBox = QDialogButtonBox(QBtn)
        self.buttonBox.accepted.connect(self.accept)
        self.buttonBox.rejected.connect(self.reject)

        label_author = QLabel("Author")
        label_series = QLabel("Series")
        label_language = QLabel("Languages")
        label_rating = QLabel("Ratings")
        label_tag = QLabel("Tags")
        self.label_output = QLabel("")

        scroll_author = QScrollArea()
        widget_author = QWidget()
        widget_author.setObjectName("tags_tab")
        widget_author.setMinimumWidth(650)
        layout_author = FlowLayout()
        for key in self.authors:
            key = key.title()
            button_key = QPushButton(key)
            button_key.setCheckable(True)
            button_key.clicked.connect(partial(self.toggle_output, key))
            layout_author.addWidget(button_key)
        widget_author.setLayout(layout_author)
        scroll_author.setWidget(widget_author)

        scroll_series = QScrollArea()
        widget_series = QWidget()
        widget_series.setObjectName("tags_tab")
        widget_series.setMinimumWidth(650)
        layout_series = FlowLayout()
        for key in self.series:
            key = key.title()
            button_key = QPushButton(key)
            button_key.setCheckable(True)
            button_key.clicked.connect(partial(self.toggle_output, key))
            layout_series.addWidget(button_key)
        widget_series.setLayout(layout_series)
        scroll_series.setWidget(widget_series)

        scroll_languages = QScrollArea()
        widget_languages = QWidget()
        widget_languages.setObjectName("tags_tab")
        widget_languages.setMinimumWidth(650)
        layout_languages = FlowLayout()
        for key in self.languages:
            key = key.title()
            button_key = QPushButton(key)
            button_key.setCheckable(True)
            button_key.clicked.connect(partial(self.toggle_output, key))
            layout_languages.addWidget(button_key)
        widget_languages.setLayout(layout_languages)
        scroll_languages.setWidget(widget_languages)

        scroll_ratings = QScrollArea()
        widget_ratings = QWidget()
        widget_ratings.setObjectName("tags_tab")
        widget_ratings.setMinimumWidth(650)
        layout_ratings = FlowLayout()
        for key in self.ratings:
            key = key.upper()
            button_key = QPushButton(key)
            button_key.setCheckable(True)
            button_key.clicked.connect(partial(self.toggle_output, key))
            layout_ratings.addWidget(button_key)
        widget_ratings.setLayout(layout_ratings)
        scroll_ratings.setWidget(widget_ratings)

        scroll_tags = QScrollArea()
        widget_tags = QWidget()
        widget_tags.setObjectName("tags_tab")
        widget_tags.setMinimumWidth(650)
        layout_tags = FlowLayout()
        for key in self.tags:
            key = key.upper()
            button_key = QPushButton(key)
            button_key.setCheckable(True)
            button_key.clicked.connect(partial(self.toggle_output, key))
            layout_tags.addWidget(button_key)
        widget_tags.setLayout(layout_tags)
        scroll_tags.setWidget(widget_tags)

        tab_author = QWidget()
        tab_author.setObjectName("tags_tab")
        tab_layout_author = QVBoxLayout()
        tab_layout_author.addWidget(label_author)
        tab_layout_author.addWidget(scroll_author)
        tab_author.setLayout(tab_layout_author)

        tab_series = QWidget()
        tab_series.setObjectName("tags_tab")
        tab_layout_series = QVBoxLayout()
        tab_layout_series.addWidget(label_series)
        tab_layout_series.addWidget(scroll_series)
        tab_series.setLayout(tab_layout_series)

        tab_languages = QWidget()
        tab_languages.setObjectName("tags_tab")
        tab_layout_languages = QVBoxLayout()
        tab_layout_languages.addWidget(label_language)
        tab_layout_languages.addWidget(scroll_languages)
        tab_languages.setLayout(tab_layout_languages)

        tab_ratings = QWidget()
        tab_ratings.setObjectName("tags_tab")
        tab_layout_ratings = QVBoxLayout()
        tab_layout_ratings.addWidget(label_rating)
        tab_layout_ratings.addWidget(scroll_ratings)
        tab_ratings.setLayout(tab_layout_ratings)

        tab_tags = QWidget()
        tab_tags.setObjectName("tags_tab")
        tab_layout_tags = QVBoxLayout()
        tab_layout_tags.addWidget(label_tag)
        tab_layout_tags.addWidget(scroll_tags)
        tab_tags.setLayout(tab_layout_tags)

        tabs = QTabWidget()
        tabs.addTab(tab_author, "Authors")
        tabs.addTab(tab_series, "Series")
        tabs.addTab(tab_languages, "Languages")
        tabs.addTab(tab_ratings, "Ratings")
        tabs.addTab(tab_tags, "Tags")
        tabs.setCurrentIndex(start_tab)

        layout = QVBoxLayout()
        layout.addWidget(tabs)
        layout.addWidget(self.label_output)
        layout.addWidget(self.buttonBox)
        self.setLayout(layout)
        print("combined")

    def toggle_output(self, key: str):
        if key in self.output:
            self.output.remove(key)
        else:
            self.output.add(key)
        self.label_output.setText(self.get_output())

    def get_output(self) -> str:
        output = ""
        for key in list(self.output):
            output = output + "[" + key + "] "
        return output


class EditDialog(QDialog):
    def __init__(self, database: db.Database, entry: db.Entry, parent=None):
        super().__init__(parent)
        self.database = database
        self.entry = entry

        self.setWindowTitle("Edit " + self.entry.name)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)

        QBtn = QDialogButtonBox.Ok | QDialogButtonBox.Cancel
        self.buttonBox = QDialogButtonBox(QBtn)
        self.buttonBox.accepted.connect(self.apply)
        self.buttonBox.rejected.connect(self.reject)

        message = QLabel(entry.path)
        message.setObjectName("header")

        label_name = QLabel("Name: ")
        self.input_name = QLineEdit(entry.name)
        self.input_name.setPlaceholderText("Name")
        layout_name = QHBoxLayout()
        layout_name.addWidget(label_name)
        layout_name.addWidget(self.input_name)
        row_name = QWidget()
        row_name.setLayout(layout_name)

        label_cover = QLabel("Cover: ")
        self.input_cover = QLineEdit(entry.cover_path)
        self.input_cover.setPlaceholderText("Cover Path")
        button_cover = QPushButton("...")
        button_cover.clicked.connect(self.find_cover)
        layout_cover = QHBoxLayout()
        layout_cover.addWidget(label_cover)
        layout_cover.addWidget(self.input_cover)
        layout_cover.addWidget(button_cover)
        row_cover = QWidget()
        row_cover.setLayout(layout_cover)

        label_author = QLabel("Author: ")
        self.input_author = QLineEdit(entry.author)
        self.input_author.setPlaceholderText("Author")
        button_author = QPushButton("..")
        button_author.clicked.connect(self.generate_author_from_parent)
        layout_author = QHBoxLayout()
        layout_author.addWidget(label_author)
        layout_author.addWidget(self.input_author)
        layout_author.addWidget(button_author)
        row_author = QWidget()
        row_author.setLayout(layout_author)

        label_series = QLabel("Series: ")
        self.input_series = QLineEdit(entry.series)
        self.input_series.setPlaceholderText("Series")
        self.input_vol = QLineEdit(str(entry.vol))
        self.input_vol.setPlaceholderText("vol")
        button_series = QPushButton("..")
        button_series.clicked.connect(self.generate_series_from_parent)
        layout_series = QHBoxLayout()
        layout_series.addWidget(label_series)
        layout_series.addWidget(self.input_series)
        layout_series.addWidget(self.input_vol)
        layout_series.addWidget(button_series)
        row_series = QWidget()
        row_series.setLayout(layout_series)

        label_language = QLabel("Language: ")
        self.input_language = QLineEdit(entry.language)
        self.input_language.setPlaceholderText("Language")
        label_rating = QLabel("Rating: ")
        self.input_rating = QLineEdit(entry.age_rating)
        self.input_rating.setPlaceholderText("Rating")
        layout_language = QHBoxLayout()
        layout_language.addWidget(label_language)
        layout_language.addWidget(self.input_language)
        layout_language.addWidget(label_rating)
        layout_language.addWidget(self.input_rating)
        row_language = QWidget()
        row_language.setLayout(layout_language)

        label_release = QLabel("Release: ")
        self.input_release = QLineEdit(str(entry.release))
        self.input_release.setPlaceholderText("Release Date")
        layout_release = QHBoxLayout()
        layout_release.addWidget(label_release)
        layout_release.addWidget(self.input_release)
        row_release = QWidget()
        row_release.setLayout(layout_release)

        label_resolution = QLabel("Resolution: ")
        self.input_res1 = QLineEdit(str(entry.resolution[0]))
        self.input_res1.setPlaceholderText("x")
        self.input_res2 = QLineEdit(str(entry.resolution[1]))
        self.input_res2.setPlaceholderText("y")
        layout_resolution = QHBoxLayout()
        layout_resolution.addWidget(label_resolution)
        layout_resolution.addWidget(self.input_res1)
        layout_resolution.addWidget(self.input_res2)
        row_resolution = QWidget()
        row_resolution.setLayout(layout_resolution)

        label_tags = QLabel("Tags: ")
        self.input_tags = QLineEdit(str(entry.tags)[1:-1].replace("'", ""))
        self.input_tags.setPlaceholderText("Tag1, Tag2, Tag3, ...")
        layout_tags = QHBoxLayout()
        layout_tags.addWidget(label_tags)
        layout_tags.addWidget(self.input_tags)
        row_tags = QWidget()
        row_tags.setLayout(layout_tags)

        button_generate = QPushButton("Generate")
        button_generate.clicked.connect(self.generate_metadata)

        layout = QVBoxLayout()
        layout.addWidget(message)
        layout.addWidget(row_name)
        layout.addWidget(row_cover)
        layout.addWidget(row_author)
        layout.addWidget(row_series)
        layout.addWidget(row_language)
        layout.addWidget(row_release)
        layout.addWidget(row_resolution)
        layout.addWidget(row_tags)
        layout.addWidget(button_generate)
        layout.addWidget(self.buttonBox)

        self.setLayout(layout)

    def find_cover(self):
        print("Find Cover")
        dialog = QFileDialog(self)
        dialog.setFileMode(QFileDialog.FileMode.ExistingFiles)
        dialog.setNameFilter("Image (*.png *.jpg *.jpeg *.bmp *.gif *.svg)")
        if dialog.exec_():
            filepath = dialog.selectedFiles()[0]
            self.input_cover.setText(filepath)

    def set_fields(self, entry: db.Entry):
        self.input_cover.setText(entry.cover_path)
        self.input_author.setText(entry.author)
        self.input_name.setText(entry.name)
        self.input_language.setText(entry.language)
        self.input_release.setText(str(entry.release))
        self.input_series.setText(entry.series)
        self.input_vol.setText(str(entry.vol))
        self.input_tags.setText(str(entry.tags)[1:-1].replace("'", "") + ", " + self.input_tags.text())
        self.input_res1.setText(str(entry.resolution[0]))
        self.input_res2.setText(str(entry.resolution[1]))

    def generate_author_from_parent(self):
        print("Author from parent")
        self.input_author.setText(self.entry.get_parent_folder())

    def generate_series_from_parent(self):
        print("Series from parent")
        self.input_series.setText(self.entry.get_parent_folder())

    def generate_metadata(self):
        print("Generate Metadata")
        target: str = self.database.db_dir + ("/" if self.database.db_dir[-1:] != "/" else "") + self.entry.path
        generated_entry = db.Entry.from_file(self.database, target)
        self.database.merge_metadata(self.entry, generated_entry, True)
        self.set_fields(self.entry)

    def apply(self):
        self.database.set_name(self.entry, self.input_name.text())
        self.entry.cover_path = self.input_cover.text()
        self.database.set_author(self.entry, self.input_author.text())
        self.database.set_series(self.entry, self.input_series.text())
        self.entry.vol = int(self.input_vol.text())
        self.database.set_language(self.entry, self.input_language.text())
        self.database.set_rating(self.entry, self.input_rating.text())
        self.entry.release = int(self.input_release.text())
        self.entry.resolution = (int(self.input_res1.text()), int(self.input_res2.text()))
        self.database.set_tags(self.entry, self.input_tags.text())
        self.accept()


class EditFolderDialog(QDialog):
    def __init__(self, database: db.Database, folder: str, parent=None):
        super().__init__(parent)
        self.database = database
        self.entries = self.database.get_children(folder)
        if len(self.entries) <= 0:
            self.reject()
        print("passed entries")

        self.setWindowTitle("Edit " + folder)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)

        QBtn = QDialogButtonBox.Ok | QDialogButtonBox.Cancel
        self.buttonBox = QDialogButtonBox(QBtn)
        self.buttonBox.accepted.connect(self.apply)
        self.buttonBox.rejected.connect(self.reject)

        message = QLabel(folder)
        message.setObjectName("header")

        label_name = QLabel("Name: ")
        self.input_name = QLineEdit("various")
        self.input_name.setPlaceholderText("Name")
        layout_name = QHBoxLayout()
        layout_name.addWidget(label_name)
        layout_name.addWidget(self.input_name)
        row_name = QWidget()
        row_name.setLayout(layout_name)

        label_cover = QLabel("Cover: ")
        self.input_cover = QLineEdit("various")
        self.input_cover.setPlaceholderText("Cover Path")
        button_cover = QPushButton("...")
        button_cover.clicked.connect(self.find_cover)
        layout_cover = QHBoxLayout()
        layout_cover.addWidget(label_cover)
        layout_cover.addWidget(self.input_cover)
        layout_cover.addWidget(button_cover)
        row_cover = QWidget()
        row_cover.setLayout(layout_cover)

        label_author = QLabel("Author: ")
        self.input_author = QLineEdit("various")
        self.input_author.setPlaceholderText("Author")
        button_author = QPushButton("..")
        button_author.clicked.connect(self.generate_author_from_parent)
        layout_author = QHBoxLayout()
        layout_author.addWidget(label_author)
        layout_author.addWidget(self.input_author)
        layout_author.addWidget(button_author)
        row_author = QWidget()
        row_author.setLayout(layout_author)

        label_series = QLabel("Series: ")
        self.input_series = QLineEdit("various")
        self.input_series.setPlaceholderText("Series")
        self.input_vol = QLineEdit("-1")
        self.input_vol.setPlaceholderText("vol")
        button_series = QPushButton("..")
        button_series.clicked.connect(self.generate_series_from_parent)
        layout_series = QHBoxLayout()
        layout_series.addWidget(label_series)
        layout_series.addWidget(self.input_series)
        layout_series.addWidget(self.input_vol)
        layout_series.addWidget(button_series)
        row_series = QWidget()
        row_series.setLayout(layout_series)

        label_language = QLabel("Language: ")
        self.input_language = QLineEdit("various")
        self.input_language.setPlaceholderText("Language")
        label_rating = QLabel("Rating: ")
        self.input_rating = QLineEdit("various")
        self.input_rating.setPlaceholderText("Rating")
        layout_language = QHBoxLayout()
        layout_language.addWidget(label_language)
        layout_language.addWidget(self.input_language)
        layout_language.addWidget(label_rating)
        layout_language.addWidget(self.input_rating)
        row_language = QWidget()
        row_language.setLayout(layout_language)

        label_release = QLabel("Release: ")
        self.input_release = QLineEdit("-1")
        self.input_release.setPlaceholderText("Release Date")
        layout_release = QHBoxLayout()
        layout_release.addWidget(label_release)
        layout_release.addWidget(self.input_release)
        row_release = QWidget()
        row_release.setLayout(layout_release)

        label_resolution = QLabel("Resolution: ")
        self.input_res1 = QLineEdit("-1")
        self.input_res1.setPlaceholderText("x")
        self.input_res2 = QLineEdit("-1")
        self.input_res2.setPlaceholderText("y")
        layout_resolution = QHBoxLayout()
        layout_resolution.addWidget(label_resolution)
        layout_resolution.addWidget(self.input_res1)
        layout_resolution.addWidget(self.input_res2)
        row_resolution = QWidget()
        row_resolution.setLayout(layout_resolution)

        label_tags = QLabel("Tags: ")
        self.input_tags = QLineEdit("various")
        self.input_tags.setPlaceholderText("Tag1, Tag2, Tag3, ...")
        layout_tags = QHBoxLayout()
        layout_tags.addWidget(label_tags)
        layout_tags.addWidget(self.input_tags)
        row_tags = QWidget()
        row_tags.setLayout(layout_tags)

        button_generate = QPushButton("Generate")
        button_generate.clicked.connect(self.generate_metadata)

        layout = QVBoxLayout()
        layout.addWidget(message)
        layout.addWidget(row_name)
        layout.addWidget(row_cover)
        layout.addWidget(row_author)
        layout.addWidget(row_series)
        layout.addWidget(row_language)
        layout.addWidget(row_release)
        layout.addWidget(row_resolution)
        layout.addWidget(row_tags)
        layout.addWidget(button_generate)
        layout.addWidget(self.buttonBox)

        self.setLayout(layout)
        self.set_fields()

    def find_cover(self):
        print("Find Cover")
        dialog = QFileDialog(self)
        dialog.setFileMode(QFileDialog.FileMode.ExistingFiles)
        dialog.setNameFilter("Image (*.png *.jpg *.jpeg *.bmp *.gif *.svg)")
        if dialog.exec_():
            filepath = dialog.selectedFiles()[0]
            self.input_cover.setText(filepath)

    def reset_fields(self):
        self.input_cover.setText("various")
        self.input_author.setText("various")
        self.input_name.setText("various")
        self.input_language.setText("various")
        self.input_release.setText("-1")
        self.input_series.setText("various")
        self.input_vol.setText("-1")
        self.input_tags.setText("various")
        self.input_res1.setText("-1")
        self.input_res2.setText("-1")

    def set_fields(self):
        print("set fields")
        target_name = self.entries[0].name
        for e in self.entries:
            if e.name != target_name:
                target_name = "various"
                break
        target_cover = self.entries[0].cover_path
        for e in self.entries:
            if e.cover_path != target_cover:
                target_cover = "various"
                break
        target_author = self.entries[0].author
        for e in self.entries:
            if e.author != target_author:
                target_author = "various"
        target_series = self.entries[0].series
        for e in self.entries:
            if e.series != target_series:
                target_series = "various"
        target_volume = self.entries[0].vol
        for e in self.entries:
            if e.vol != target_volume:
                target_volume = "-1"
        target_language = self.entries[0].language
        for e in self.entries:
            if e.language != target_language:
                target_language = "various"
        target_release = self.entries[0].release
        for e in self.entries:
            if e.release != target_release:
                target_release = "-1"
        target_rating = self.entries[0].age_rating
        for e in self.entries:
            if e.age_rating != target_rating:
                target_rating = "various"
        target_res = self.entries[0].resolution
        for e in self.entries:
            if e.resolution[0] != target_res[0] or e.resolution[1] != target_res[1]:
                target_res = [-1, -1]

        print("apply")
        self.input_name.setText(target_name)
        self.input_cover.setText(target_cover)
        self.input_author.setText(target_author)
        self.input_series.setText(target_series)
        self.input_vol.setText(str(target_volume))
        self.input_language.setText(target_language)
        self.input_release.setText(str(target_release))
        self.input_rating.setText(target_rating)
        self.input_res1.setText(str(target_res[0]))
        self.input_res2.setText(str(target_res[1]))

    def generate_author_from_parent(self):
        print("Author from parent")
        for e in self.entries:
            self.database.set_author_from_parent(e)

        target_author = self.entries[0].author
        for e in self.entries:
            if e.author != target_author:
                target_author = "various"
        self.input_author.setText(target_author)

    def generate_series_from_parent(self):
        print("Series from parent")
        for e in self.entries:
            self.database.set_series_from_parent(e)

        target_series = self.entries[0].series
        for e in self.entries:
            if e.series != target_series:
                target_series = "various"
        self.input_series.setText(target_series)

    def generate_metadata(self):
        print("Generate Metadata")
        for e in self.entries:
            generated_entry = db.Entry.from_file(self.database, self.database.db_dir + "/" + e.path)
            self.database.merge_metadata(e, generated_entry, True)

    def apply(self):
        for e in self.entries:
            if self.input_name.text().lower() != "various":
                self.database.set_name(e, self.input_name.text())
            if self.input_cover.text().lower() != "various":
                e.cover_path = self.input_cover.text()
            if self.input_author.text().lower() != "various":
                self.database.set_author(e, self.input_author.text())
            if self.input_series.text().lower() != "various":
                self.database.set_series(e, self.input_series.text())
            if self.input_vol.text().lower() != "-1":
                e.vol = int(self.input_vol.text())
            if self.input_language.text().lower() != "various":
                self.database.set_language(e, self.input_language.text())
            if self.input_rating.text().lower() != "various":
                self.database.set_rating(e, self.input_rating.text())
            if self.input_release.text().lower() != "-1":
                e.release = int(self.input_release.text())
            if self.input_res1.text().lower() != "-1":
                e.resolution = (int(self.input_res1.text()), int(self.input_res2.text()))
            if self.input_tags.text().lower() != "various":
                self.database.set_tags(e, self.input_tags.text())
            self.accept()


class OpenWindow(QDialog):
    def __init__(self, entry: db.Entry):
        super().__init__()
        self.entry = entry
        self.setWindowTitle(entry.name)
        self.setWindowIcon(QIcon('res/Icon.png'))
        self.setWindowFlags(Qt.WindowMaximizeButtonHint | Qt.WindowCloseButtonHint | Qt.WindowMinimizeButtonHint)
        self.setMinimumSize(QSize(480, 480))


class OpenTextWindow(OpenWindow):
    def __init__(self, database: db.Database, entry: db.Entry):
        super().__init__(entry)

        content: str
        with open(database.db_dir + self.entry.path, "r") as file:
            content = file.read()

        text = QLabel(content)
        text.setWordWrap(True)

        wrapper_layout = QVBoxLayout()
        wrapper_layout.addWidget(text)

        text_wrapper = QWidget()
        text_wrapper.setLayout(wrapper_layout)

        scroll = QScrollArea()
        scroll.setWidget(text_wrapper)
        scroll.setWidgetResizable(True)

        layout = QVBoxLayout()
        layout.addWidget(scroll)

        self.setLayout(layout)


class OpenImageWindow(OpenWindow):
    def __init__(self, database: db.Database, entry: db.Entry):
        super().__init__(entry)

        self.pixmap = QPixmap()
        self.image = QLabel()

        self.images = [database.db_dir + self.entry.path]
        self.index = 0
        if not os.path.isfile(database.db_dir + self.entry.path):
            print("grab subdir")
            self.images = [
                database.db_dir + self.entry.path + "/" + f for f in os.listdir(database.db_dir + self.entry.path)
            ]
            self.images = util.chapter_sort(self.images)
            print(self.images)
        print(self.images)

        self.label_filepath = QLabel(self.images[0])
        self.label_filepath.setAlignment(Qt.AlignBottom)
        self.update_image(self.images[0])

        overlay = QVBoxLayout()
        overlay.addWidget(self.label_filepath)

        overlay_widget = QWidget()
        overlay_widget.setLayout(overlay)

        layout = QGridLayout()
        layout.addWidget(self.image, 0, 0)
        layout.addWidget(overlay_widget, 0, 0)

        self.setLayout(layout)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.index += 1
            self.index = self.index % len(self.images)
            self.update_image(self.images[self.index])

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Right:
            self.index += 1
            self.index = self.index % len(self.images)
            self.update_image(self.images[self.index])
        if event.key() == Qt.Key_Left:
            self.index -= 1
            self.index = self.index % len(self.images)
            self.update_image(self.images[self.index])
        if event.key() == Qt.Key_Space:
            self.index += 1
            self.index = self.index % len(self.images)
            self.update_image(self.images[self.index])

    def resizeEvent(self, event):
        if self.pixmap is None:
            return

        size = [event.size().width(), event.size().height()]
        self.image.setPixmap(self.pixmap.scaled(
            size[0],
            size[1],
            Qt.KeepAspectRatio
        ))

    def update_image(self, path: str):
        self.pixmap = db.load_pixmap(path)
        self.image.setAlignment(Qt.AlignCenter)
        self.image.setPixmap(self.pixmap.scaled(
            self.image.width(),
            self.image.height(),
            Qt.KeepAspectRatio
        ))
        self.image.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.label_filepath.setText(path)
