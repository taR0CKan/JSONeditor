import os
import json
from PyQt5.QtCore import Qt, QSettings
from PyQt5.QtWidgets import (
    QWidget, QFileDialog, QTableWidget, QTableWidgetItem, QComboBox,
    QAbstractItemView, QHeaderView, QMessageBox, QVBoxLayout, QPushButton,
)

from plotbuilder import PlotBuilder
from paramselectdialog import ParameterSelectionDialog
from specprophandler import SpecialPropertyHandler


class NoWheelComboBox(QComboBox):
    '''
    QComboBox, в котором отключено изменение значения с помощью колесика мыши.
    Это предотвращает случайную смену значения при прокрутке.
    '''
    def wheelEvent(self, event):
        event.ignore()

class ItemEditor(QWidget):
    """
        Основной виджет для редактирования набора JSON-файлов с предметами.
        Позволяет загружать папку с JSON, отображать и редактировать их в виде таблицы,
        работать с enum-полями, сохранять изменения, строить графики по данным.
    """
    def __init__(self):
        super().__init__()

        self.enums = self.load_enums()

        self.items, self.flat_items, self.filenames, self.folder = [], [], [], ""
        self.all_keys, self.display_keys = [], []

        self.setup_ui()

        self.settings = QSettings("Kinlan", "JSONeditor")

        self.special_handler = SpecialPropertyHandler()
        self.plot_helper = PlotBuilder()



    def setup_ui(self):
        """
            Создает и настраивает элементы интерфейса: таблицу и кнопки.
        """
        self.setWindowTitle("Редактор предметов JSON")
        self.resize(900, 600)
        self.layout = QVBoxLayout(self)

        self.table = QTableWidget()
        self.layout.addWidget(self.table)
        self.table.setSortingEnabled(True)
        self.table.horizontalHeader().setSectionsMovable(True)

        for text, callback in [
            ("Добавить/удалить столбец", self.add_columns),
            ("Показать график", self.show_plot),
            ("Загрузить JSON-папку", self.load_folder),
            ("Сохранить изменения", self.save_changes)
        ]:
            btn = QPushButton(text)
            btn.clicked.connect(callback)
            self.layout.addWidget(btn)

    def show_plot(self):
        """
            Показывает график по выбранным параметрам, используя внешний PlotBuilder.
        """
        self.plot_helper.show_plot(self.display_keys, self.flat_items, self)

    def load_enums(self, filename="enums.json"):
        """
            Загружает словарь enum-ов из файла.
            Если файл не найден, создает пустой.
            :param filename: имя файла с enum-ами
            :return: dict с enum-ами
        """
        if not os.path.exists(filename):
            with open(filename, "w") as f:
                json.dump({}, f)
            return {}
        with open(filename, "r") as f:
            return json.load(f)

    def load_folder(self):
        """
            Загружает все JSON-файлы из выбранной папки (и подпапок).
            Формирует списки items (оригинальные объекты), flat_items (плоские словари),
            filenames (пути к файлам), all_keys (все уникальные ключи).
            После загрузки предлагает выбрать отображаемые параметры.
        """
        last_dir = self.settings.value("last_directory", "")
        parent_dir = os.path.dirname(last_dir) if last_dir else ""
        folder = QFileDialog.getExistingDirectory(self, "Выберите папку с JSON", parent_dir)

        if folder:
            self.settings.setValue("last_directory", folder)

        if not folder:
            return

        self.folder = folder
        self.items, self.flat_items, self.filenames, self.all_keys = [], [], [], []

        for root, _, files in os.walk(folder):
            for filename in files:
                if filename.endswith(".json"):
                    path = os.path.join(root, filename)
                    try:
                        with open(path, encoding="utf-8") as f:
                            data = json.load(f)
                            self.items.append(data)
                            self.flat_items.append(self.flatten_item(data))
                            self.filenames.append(path)
                            for key in self.flat_items[-1].keys():
                                if key not in self.all_keys:
                                    self.all_keys.append(key)
                    except Exception as e:
                        print(f"Ошибка чтения {filename}: {e}")

        self.choose_parameters()

    def flatten_item(self, item, flat=None):
        """
            Преобразует вложенную структуру item в плоский словарь flat.
            Особое внимание уделяется ключу "properties" и вложенным children.
            :param item: исходный объект (dict)
            :param flat: результирующий плоский словарь (dict)
            :return: flat (dict)
        """
        if flat is None:
            flat = {}
        for key, value in item.items():
            if key == "properties" and isinstance(value, dict):
                for prop in value.get("items", []):
                    name = prop.get("name")
                    # Обработчик SpecialPropHandler для специальных свойств
                    if self.special_handler.can_handle(prop):
                        flat[name] = self.special_handler.format(prop)
                    elif "children" in prop and isinstance(prop["children"], list) and prop["children"]:
                        children_values = []
                        for child in prop["children"]:
                            children_values.append(child.get("value"))
                        flat[name] = children_values
                    else:
                        val = prop.get("value", {}).get("value")
                        if name:
                            flat[name] = val
            elif key == "children" and isinstance(value, list):
                for child in value:
                    self.flatten_item(child, flat)
            elif key == "value" and isinstance(value, dict) and "value" in value:
                flat["value"] = value["value"]
            else:
                flat[key] = value
        return flat

    def choose_parameters(self):
        """
            Открывает диалог выбора параметров для отображения в таблице.
            После выбора обновляет таблицу.
        """
        keys_without_name = [k for k in self.all_keys if k != "name"]
        dialog = ParameterSelectionDialog(keys_without_name)
        if dialog.exec_():
            selected = dialog.get_selected()
            if "name" not in selected:
                selected.insert(0, "name")
            self.display_keys = selected
            self.update_table()

    def add_columns(self):
        """
            Открывает диалог для добавления/удаления столбцов (параметров).
            Сохраняет порядок уже выбранных столбцов.
        """
        dialog = ParameterSelectionDialog(self.all_keys, selected_keys=self.display_keys, title="Выбор столбцов")
        if dialog.exec_():
            selected = dialog.get_selected()
            # Сохраняет старый порядок для уже выбранных
            new_display_keys = [key for key in self.display_keys if key in selected]
            # Добавляет новые выбранные в конец
            for key in selected:
                if key not in new_display_keys:
                    new_display_keys.append(key)

            # name всегда первый
            if "name" in new_display_keys:
                new_display_keys.remove("name")
            new_display_keys.insert(0, "name")
            self.display_keys = new_display_keys
            self.update_table()

    def add_index_cell(self, row, orig_index):
        """
            Добавляет техническую ячейку с индексом оригинального объекта.
            :param row: номер строки
            :param orig_index: индекс в self.items/flat_items/filenames
        """
        cell = QTableWidgetItem()
        cell.setData(Qt.UserRole, orig_index)  # orig_index — индекс в self.items/flat_items/filenames
        cell.setFlags(cell.flags() & ~Qt.ItemIsEditable)
        self.table.setItem(row, 0, cell)  # Технический столбец всегда первый

    def add_standard_cell(self, row, col, val):
        """
            Добавляет обычную (редактируемую) ячейку в таблицу.
            :param row: номер строки
            :param col: номер столбца
            :param val: значение
        """
        cell = QTableWidgetItem()
        if isinstance(val, (int, float)):
            cell.setData(Qt.EditRole, val)
        elif isinstance(val, list):
            cell.setData(Qt.EditRole, ", ".join(str(v) for v in val))
        else:
            cell.setText(str(val))
        cell.setFlags(cell.flags() | Qt.ItemIsEditable) #Чтобы ячейка точно была редактируемой
        self.table.setItem(row, col, cell)

    def add_enum_combo(self, row, col, key, val):
        """
            Добавляет в таблицу ячейку с выпадающим списком (enum).
            :param row: номер строки
            :param col: номер столбца
            :param key: имя параметра (ключ)
            :param val: текущее значение
        """
        val_text = self.get_enum_text(key, val)
        combo = NoWheelComboBox()
        combo.addItems(self.enums[key])
        combo.setCurrentText(val_text)

        def on_enum_changed(text):
            """
                Обработчик изменения значения в ComboBox.
                Обновляет flat_items и отображение в таблице.
            """
            index = self.table.indexAt(combo.pos())
            table_row = index.row()
            index_item = self.table.item(table_row, 0)
            if index_item is not None:
                orig_index = index_item.data(Qt.UserRole)
                if orig_index is not None:
                    self.flat_items[orig_index][key] = text
                    item = self.table.item(table_row, col)
                    if item:
                        item.setText(text)

        combo.currentTextChanged.connect(on_enum_changed)

        item = QTableWidgetItem(val_text)  # В этой ячейке располагается ComboBox, актуальное значение CB дублируется
        item.setFlags(item.flags() & ~Qt.ItemIsEditable)  # Ячейка нередактируемая, только для считывания
        self.table.setItem(row, col, item)
        self.table.setCellWidget(row, col, combo)

    def get_enum_text(self, key, val):
        """
            Возвращает строковое представление значения enum по ключу.
            :param key: имя параметра (ключ)
            :param val: значение (индекс или строка)
            :return: строка для отображения
        """
        enum_list = self.enums.get(key, [])
        if isinstance(val, int) and 0 <= val < len(enum_list):
            return enum_list[val]
        elif isinstance(val, str) and val in enum_list:
            return val
        else:
            return str(val)

    def update_enum_value(self, row, key, value):
        """
            Обновляет значение enum в flat_items по строке таблицы.
            :param row: номер строки
            :param key: имя параметра
            :param value: новое значение
        """
        index_item = self.table.item(row, 0)
        if index_item is not None:
            orig_index = index_item.data(Qt.UserRole)
            if orig_index is not None:
                self.flat_items[orig_index][key] = value

    def update_table(self):
        """
            Перестраивает таблицу на основе текущих flat_items и display_keys.
            Добавляет технический столбец, enum-комбо и обычные ячейки.
        """
        keys = [k for k in self.display_keys if k != "name"]
        self.display_keys = ["name"] + sorted(keys)
        self.table.clear()
        self.table.setColumnCount(len(self.display_keys) + 1)
        self.table.setRowCount(len(self.flat_items))
        self.table.setHorizontalHeaderLabels([""] + self.display_keys)  # пустое имя для тех. колонки

        for row, flat_item in enumerate(self.flat_items):
            self.add_index_cell(row, row)  # row — это индекс в self.items
            for col, key in enumerate(self.display_keys):
                val = flat_item.get(key, "")
                if key in self.enums:
                    self.add_enum_combo(row, col + 1, key, val)
                else:
                    self.add_standard_cell(row, col + 1, val)

        self.table.setColumnHidden(0, True)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table.setEditTriggers(QAbstractItemView.AllEditTriggers)

    def save_changes(self):
        """
            Сохраняет все изменения из таблицы обратно в исходные объекты и файлы.
            Обновляет структуру item_data, вызывает сохранение файлов.
        """
        index_col = 0  # технический столбец
        for row in range(self.table.rowCount()):
            index_item = self.table.item(row, index_col)
            if index_item is None:
                continue
            orig_index = index_item.data(Qt.UserRole)
            if orig_index is None:
                continue
            item_data = self.items[orig_index]
            for i, key in enumerate(self.display_keys):
                if key == "name":
                    continue
                col = i + 1  # +1, потому что 0 — технический столбец
                value = self.get_cell_value(row, col, key)
                self.flat_items[orig_index][key] = value
                self.update_item_structure(item_data, key, value)
        self.save_all_files()
        QMessageBox.information(self, "Сохранено", "Изменения успешно сохранены!")

    def save_all_files(self):
        """
            Сохраняет все объекты self.items обратно в соответствующие JSON-файлы.
        """
        for i, path in enumerate(self.filenames):
            with open(path, "w", encoding="utf-8") as f:
                json.dump(self.items[i], f, indent=2, ensure_ascii=False)

    def get_cell_value(self, row, col, key):
        """
            Получает текущее значение ячейки таблицы (с учетом enum-комбо).
            :param row: номер строки
            :param col: номер столбца
            :param key: имя параметра
            :return: значение (строка или индекс enum)
        """
        widget = self.table.cellWidget(row, col)
        if isinstance(widget, QComboBox):
            enum_list = self.enums[key]
            return enum_list.index(widget.currentText())
        item = self.table.item(row, col)
        if not item:
            return None
        text = item.text()

        return text


    def update_item_structure(self, item_data, key, value):
        """
            Обновляет структуру исходного объекта item_data по ключу key.
            Если ключ — специальное свойство, вызывает обработчик.
            :param item_data: исходный объект (dict)
            :param key: имя параметра
            :param value: новое значение
        """
        if key in item_data:
            item_data[key] = value
        elif "properties" in item_data:
            for prop in item_data["properties"].get("items", []):
                if prop["name"] == key:
                    if self.special_handler.can_handle(prop):
                        self.special_handler.update(prop, value)
                    else:
                        prop["value"]["value"] = value



