from PyQt5.QtWidgets import ( QMessageBox)
import matplotlib.pyplot as plt
from paramselectdialog import ParameterSelectionDialog
class PlotBuilder:
    '''
       Строит графики по выбранным числовым параметрам из набора данных.
       Атрибуты:
           parent (QWidget, optional): Родительский виджет для отображения сообщений и диалогов.
       Методы:
           show_plot(display_keys, flat_items, parent_widget):
               Открывает диалог выбора параметров и строит график по выбранным числовым параметрам.
           plot_selected(selected_keys, flat_items):
               Строит график по выбранным параметрам и отображает его с помощью matplotlib.
    '''

    def __init__(self, parent=None):
        self.parent = parent  # Для сообщений и диалогов

    def show_plot(self, display_keys, flat_items, parent_widget):
        '''
            Открывает диалог выбора параметров и строит график по выбранным числовым параметрам. Определяет,
            какие параметры являются числовыми или пытается привести значение к таковому. Если числовых параметров нет,
            показывает предупреждение. Открывает диалог выбора параметров для построения графика.
            Если пользователь выбрал параметры, вызывает построение графика.

            Args:
                display_keys (list of str): Список ключей (параметров), доступных для отображения.
                flat_items (list of dict): Список объектов (элементов) с плоской структурой данных.
                parent_widget (QWidget): Родительский виджет для сообщений и диалогов.
        '''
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
        '''
            Строит и отображает график по выбранным параметрам. Для каждого выбранного параметра строит линию на графике.
            По оси X — имена элементов (или их индексы), по оси Y — значения выбранного параметра. Отображает легенду,
            сетку, подписи осей и заголовок.

            Args:
                selected_keys (list of str): Список выбранных пользователем параметров (ключей).
                flat_items (list of dict): Список объектов (элементов) с плоской структурой данных.
        '''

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
