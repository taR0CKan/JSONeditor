import os
import json
from PyQt5.QtWidgets import (
    QWidget, QFileDialog, QTableWidget, QTableWidgetItem, QComboBox,
    QAbstractItemView, QHeaderView, QMessageBox, QVBoxLayout, QPushButton,
    QDialog, QCheckBox, QGridLayout, QApplication, QLineEdit,
    QScrollArea, QHBoxLayout, QLabel, QSizePolicy
)
from PyQt5.QtCore import Qt, QSettings
import matplotlib.pyplot as plt

class NoWheelComboBox(QComboBox):
    def wheelEvent(self, event):
        event.ignore()

class ItemEditor(QWidget):
    def __init__(self):
        super().__init__()
        self.enums = self.load_enums()

        self.items, self.flat_items, self.filenames, self.folder = [], [], [], ""
        self.all_keys, self.display_keys = [], []

        self.setup_ui()

        self.settings = QSettings("Kinlan", "JSONeditor")

        self.special_handler = SpecialPropertyHandler()
        self.plot_helper = PlotHelper()

    def setup_ui(self):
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
        self.plot_helper.show_plot(self.display_keys, self.flat_items, self)

    def load_enums(self, filename="enums.json"):
        if not os.path.exists(filename):
            with open(filename, "w") as f:
                json.dump({}, f)
            return {}
        with open(filename, "r") as f:
            return json.load(f)

    def load_folder(self):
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
        if flat is None:
            flat = {}
        for key, value in item.items():
            if key == "properties" and isinstance(value, dict):
                for prop in value.get("items", []):
                    name = prop.get("name")
                    # Используем обработчик для специальных свойств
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

    def format_children(self, prop):
        name = prop.get("name")
        children = prop.get("children", [])
        if name == "Damage":
            # DamageValue
            result = []
            for child in children:
                type_param = child.get("type", 0)
                val_param = child.get("value", 0.0)
                result.append(f"{type_param} - {val_param:.1f}")
            return ", ".join(result)
        elif name == "DestroyDrop":
            # DropData
            result = []
            for child in children:
                if child.get("typeCode") == "DropData":
                    drop_name = child.get("name", "")
                    count = child.get("count", 1)
                    chance = child.get("chance", 0.0)
                    result.append(f"{drop_name} - {count} | {chance:.2f}")
                else:
                    result.append(str(child))
            return ", ".join(result)
        else:
            # Обычный параметр
            return prop.get("value", {}).get("value", "")



    def choose_parameters(self):
        keys_without_name = [k for k in self.all_keys if k != "name"]
        dialog = ParameterSelectionDialog(keys_without_name)
        if dialog.exec_():
            selected = dialog.get_selected()
            if "name" not in selected:
                selected.insert(0, "name")
            self.display_keys = selected
            self.update_table()

    def add_columns(self):
        dialog = ParameterSelectionDialog(self.all_keys, selected_keys=self.display_keys, title="Выбор столбцов")
        if dialog.exec_():
            selected = dialog.get_selected()
            # Сохраняем старый порядок для уже выбранных
            new_display_keys = [key for key in self.display_keys if key in selected]
            # Добавляем новые выбранные в конец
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
        cell = QTableWidgetItem()
        cell.setData(Qt.UserRole, orig_index)  # orig_index — индекс в self.items/flat_items/filenames
        cell.setFlags(cell.flags() & ~Qt.ItemIsEditable)
        self.table.setItem(row, 0, cell)  # Технический столбец всегда первый!

    def add_standard_cell(self, row, col, val):
        cell = QTableWidgetItem()
        if isinstance(val, (int, float)):
            cell.setData(Qt.EditRole, val)
        elif isinstance(val, list):
            cell.setData(Qt.EditRole, ", ".join(str(v) for v in val))
        else:
            cell.setText(str(val))
        cell.setFlags(cell.flags() | Qt.ItemIsEditable)
        self.table.setItem(row, col, cell)

    def add_enum_combo(self, row, col, key, val):
        val_text = self.get_enum_text(key, val)
        combo = NoWheelComboBox()
        combo.addItems(self.enums[key])
        combo.setCurrentText(val_text)

        def on_enum_changed(text):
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

        item = QTableWidgetItem(val_text)
        item.setFlags(item.flags() & ~Qt.ItemIsEditable)
        self.table.setItem(row, col, item)
        self.table.setCellWidget(row, col, combo)

    def get_enum_text(self, key, val):
        enum_list = self.enums.get(key, [])
        if isinstance(val, int) and 0 <= val < len(enum_list):
            return enum_list[val]
        elif isinstance(val, str) and val in enum_list:
            return val
        else:
            return str(val)

    def update_enum_value(self, row, key, value):
        index_item = self.table.item(row, 0)
        if index_item is not None:
            orig_index = index_item.data(Qt.UserRole)
            if orig_index is not None:
                self.flat_items[orig_index][key] = value

    def update_table(self):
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
        for i, path in enumerate(self.filenames):
            with open(path, "w", encoding="utf-8") as f:
                json.dump(self.items[i], f, indent=2, ensure_ascii=False)

    def get_cell_value(self, row, col, key):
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
        if key in item_data:
            item_data[key] = value
        elif "properties" in item_data:
            for prop in item_data["properties"].get("items", []):
                if prop["name"] == key:
                    if self.special_handler.can_handle(prop):
                        self.special_handler.update(prop, value)
                    else:
                        prop["value"]["value"] = value



class SpecialPropertyHandler:
    """
    Обрабатывает специальные свойства: Damage и DestroyDrop.
    """

    @staticmethod
    def can_handle(prop):
        return prop.get("name") in ("Damage", "DestroyDrop") and "children" in prop

    @staticmethod
    def format(prop):
        name = prop.get("name")
        children = prop.get("children", [])
        if name == "Damage":
            result = []
            for child in children:
                t = child.get("type", 0)
                v = child.get("value", 0.0)
                result.append(f"{t} - {v:.1f}")
            return ", ".join(result)
        elif name == "DestroyDrop":
            result = []
            for child in children:
                if child.get("typeCode") == "DropData":
                    drop_name = child.get("name", "")
                    count = child.get("count", 1)
                    chance = child.get("chance", 0.0)
                    result.append(f"{drop_name} - {count} | {chance:.2f}")
                else:
                    result.append(str(child))
            return ", ".join(result)
        return ""

    @staticmethod
    def update(prop, value):
        name = prop.get("name")
        if name == "Damage":
            SpecialPropertyHandler.handle_damage(prop, value)
        elif name == "DestroyDrop":
            SpecialPropertyHandler.handle_destroy_drop(prop, value)

    @staticmethod
    def handle_damage(prop, value):
        values = [v.strip() for v in value.split(",") if v.strip()]
        for i, val in enumerate(values):
            if " - " in val:
                type_str, val_str = val.split(" - ", 1)
                try:
                    type_param = int(type_str)
                    val_param = float(val_str)
                except ValueError:
                    type_param = type_str
                    val_param = val_str
            else:
                type_param = 0
                try:
                    val_param = float(val)
                except ValueError:
                    val_param = val
            if i < len(prop["children"]):
                prop["children"][i]["type"] = type_param
                prop["children"][i]["value"] = val_param

    @staticmethod
    def handle_destroy_drop(prop, value):
        values = [v.strip() for v in value.split(",") if v.strip()]
        for i, val in enumerate(values):
            if " - " in val and "|" in val:
                name_part, rest = val.split(" - ", 1)
                count_part, chance_part = rest.split("|", 1)
                drop_name = name_part.strip()
                try:
                    count = int(count_part.strip())
                except ValueError:
                    count = count_part.strip()
                try:
                    chance = float(chance_part.strip())
                except ValueError:
                    chance = chance_part.strip()
                if i < len(prop["children"]):
                    child = prop["children"][i]
                    if child.get("typeCode") == "DropData":
                        child["name"] = drop_name
                        child["count"] = count
                        child["chance"] = chance


class PlotHelper:
    def __init__(self, parent=None):
        self.parent = parent  # Для сообщений и диалогов

    def show_plot(self, display_keys, flat_items, parent_widget):
        def is_numeric(val):
            if isinstance(val, (int, float)):
                return True
            if isinstance(val, str):
                try:
                    float(val)
                    return True
                except ValueError:
                    return False
            return False

        numeric_keys = [k for k in display_keys if k != "name" and any(is_numeric(item.get(k)) for item in flat_items)]
        if not numeric_keys:
            QMessageBox.warning(parent_widget, "Нет данных", "Нет числовых параметров для построения графика.")
            return

        dialog = ParameterSelectionDialog(numeric_keys, title="Выберите параметры для графика")
        if dialog.exec_():
            selected = dialog.get_selected()
            if selected:
                self.plot_selected(selected, flat_items)

    def plot_selected(self, selected_keys, flat_items):
        import matplotlib.pyplot as plt

        def to_float(val):
            if isinstance(val, (int, float)):
                return float(val)
            if isinstance(val, str):
                try:
                    return float(val)
                except ValueError:
                    return None
            return None

        plt.figure(figsize=(10, 6))

        for key in selected_keys:
            values = []
            labels = []

            for i, item in enumerate(flat_items):
                val = to_float(item.get(key))
                if val is not None:
                    values.append(val)
                    labels.append(item.get("name", f"Item {i}"))

            if values:
                indices = list(range(len(values)))
                plt.plot(indices, values, label=key, marker='o')
                plt.xticks(indices, labels, rotation=90)

        plt.title("Сравнение параметров")
        plt.xlabel("Предметы")
        plt.ylabel("Значение")
        plt.legend()
        plt.tight_layout()
        plt.grid(True)
        plt.show()


class ParameterSelectionDialog(QDialog):
    def __init__(self, all_keys, selected_keys=None, title="Выбор параметров", columns=4):
        super().__init__()
        self.setWindowTitle(title)
        self.all_keys = sorted(all_keys)
        self.selected_keys = set(selected_keys) if selected_keys else set()
        self.filtered_keys = self.all_keys.copy()
        self.columns = columns  # Количество чекбоксов в строке

        self.layout = QVBoxLayout(self)

        # Поисковая строка
        self.search_edit = QLineEdit(self)
        self.search_edit.setPlaceholderText("Поиск параметра...")
        self.search_edit.textChanged.connect(self.filter_keys)
        self.layout.addWidget(self.search_edit)

        # Кнопка "Выделить/Снять все"
        self.select_all_btn = QPushButton("Выделить/Снять все", self)
        self.select_all_btn.clicked.connect(self.toggle_select_all)
        self.layout.addWidget(self.select_all_btn)

        # Прокручиваемая область для чекбоксов
        self.scroll = QScrollArea(self)
        self.scroll.setWidgetResizable(True)
        self.scroll_content = QWidget()
        self.scroll_layout = QGridLayout(self.scroll_content)
        self.scroll_layout.setAlignment(Qt.AlignTop)
        self.scroll.setWidget(self.scroll_content)
        self.layout.addWidget(self.scroll)

        # Кнопки OK/Отмена
        btn_layout = QHBoxLayout()
        self.ok_btn = QPushButton("OK", self)
        self.ok_btn.clicked.connect(self.accept)
        self.cancel_btn = QPushButton("Отмена", self)
        self.cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(self.ok_btn)
        btn_layout.addWidget(self.cancel_btn)
        self.layout.addLayout(btn_layout)

        # Чекбоксы
        self.checkboxes = {}
        self.checkbox_states = {k: (k in self.selected_keys) for k in self.all_keys}
        self.populate_checkboxes()

    def populate_checkboxes(self):
        # Сохранение текущих статусов чекбоксов
        for key, checkbox in self.checkboxes.items():
            self.checkbox_states[key] = checkbox.isChecked()
        # Очистка старых чекбоксов
        while self.scroll_layout.count():
            item = self.scroll_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.setParent(None)
        self.checkboxes.clear()
        # Добавление чекбоксов для отфильтрованных ключей
        if not self.filtered_keys:
            self.scroll_layout.addWidget(QLabel("Нет совпадений."), 0, 0)
        else:
            for idx, key in enumerate(self.filtered_keys):
                cb = QCheckBox(key, self)
                cb.setChecked(self.checkbox_states.get(key, False))
                self.checkboxes[key] = cb
                row = idx // self.columns
                col = idx % self.columns
                self.scroll_layout.addWidget(cb, row, col)
        self.scroll_content.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)

    def filter_keys(self, text):
        text = text.lower()
        self.filtered_keys = [k for k in self.all_keys if text in k.lower()]
        self.populate_checkboxes()

    def get_selected(self):
        for key, cb in self.checkboxes.items():
            self.checkbox_states[key] = cb.isChecked()
        return [k for k, checked in self.checkbox_states.items() if checked]

    def toggle_select_all(self):
        all_checked = all(self.checkboxes[k].isChecked() for k in self.filtered_keys if k in self.checkboxes)
        new_state = not all_checked
        for key in self.filtered_keys:
            if key in self.checkboxes:
                self.checkboxes[key].setChecked(new_state)
                self.checkbox_states[key] = new_state

if __name__ == '__main__':
    import sys
    app = QApplication(sys.argv)
    window = ItemEditor()
    window.show()
    sys.exit(app.exec_())
