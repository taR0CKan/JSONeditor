from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QPushButton,
    QDialog, QCheckBox, QGridLayout, QLineEdit,
    QScrollArea, QHBoxLayout, QLabel, QSizePolicy
)

class ParameterSelectionDialog(QDialog):
    '''
        Диалоговое окно для выбора параметров (ключей) из списка.

        Позволяет пользователю выбрать один или несколько параметров из предоставленного списка с помощью чекбоксов.
        Поддерживает фильтрацию по поиску, массовое выделение/снятие всех чекбоксов, а также прокрутку при большом количестве параметров.

        Атрибуты:
            all_keys (list of str): Все возможные ключи для выбора.
            selected_keys (set of str): Ключи, которые были выбраны изначально.
            filtered_keys (list of str): Ключи, отфильтрованные по поисковому запросу.
            columns (int): Количество чекбоксов в одной строке.
            checkboxes (dict): Словарь чекбоксов по ключу.
            checkbox_states (dict): Словарь состояний чекбоксов по ключу.
    '''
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
        '''Перестраивает чекбоксы в соответствии с фильтром и состояниями.'''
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
        '''Фильтрация чекбоксов по тексту из поиска'''
        text = text.lower()
        self.filtered_keys = [k for k in self.all_keys if text in k.lower()]
        self.populate_checkboxes()

    def get_selected(self):
        '''Возвращает список выбранных чекбоксов'''
        for key, cb in self.checkboxes.items():
            self.checkbox_states[key] = cb.isChecked()
        return [k for k, checked in self.checkbox_states.items() if checked]

    def toggle_select_all(self):
        '''Выделяет/снимает выделение всех чекбоксов '''
        all_checked = all(self.checkboxes[k].isChecked() for k in self.filtered_keys if k in self.checkboxes)
        new_state = not all_checked
        for key in self.filtered_keys:
            if key in self.checkboxes:
                self.checkboxes[key].setChecked(new_state)
                self.checkbox_states[key] = new_state