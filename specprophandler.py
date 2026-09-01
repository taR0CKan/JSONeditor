
class SpecialPropertyHandler:
    """
    Обработчик для специальных свойств объектов, таких как "Damage" и "DestroyDrop".

    Предназначен для форматирования, проверки возможности обработки и обновления значений
    специальных свойств, которые имеют вложенную структуру (children).

    Поддерживаемые свойства:
        - "Damage": Список дочерних элементов с полями "type" и "value".
        - "DestroyDrop": Список дочерних элементов с полями "typeCode", "name", "count", "chance".

    Методы:
        can_handle(prop): Проверяет, может ли обработчик работать с данным свойством.
        format(prop): Возвращает строковое представление свойства для отображения.
        update(prop, value): Обновляет свойство на основе введённого значения.
        handle...: Обрабатывает строковое значение из ячейки и записывает в дочерние элементы параметра
    """

    @staticmethod
    def can_handle(prop):
        """
                Проверяет, может ли обработчик работать с данным свойством.
                Args:
                    prop (dict): Свойство (обычно dict с ключами "name" и "children").
                Returns:
                    bool: True, если свойство поддерживается ("Damage" или "DestroyDrop" с дочерними элементами), иначе False.
                """
        return prop.get("name") in ("Damage", "DestroyDrop") and "children" in prop

    @staticmethod
    def format(prop):
        """
            Форматирует специальное свойство в строку для отображения.

            Args:
                prop (dict): Свойство для форматирования.

            Returns:
                str: Строковое представление свойства.
                    - Для "Damage": "type - value, type - value, ..."
                    - Для "DestroyDrop": "name - count | chance, ..."
                """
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
        """
            Обновляет специальное свойство на основе введённой строки.
            Args:
                prop (dict): Свойство для обновления.
                value (str): Новое строковое значение (например, из текстового поля).

            Поведение:
                - Для "Damage" вызывает handle_damage.
                - Для "DestroyDrop" вызывает handle_destroy_drop.
        """
        name = prop.get("name")
        if name == "Damage":
            SpecialPropertyHandler.handle_damage(prop, value)
        elif name == "DestroyDrop":
            SpecialPropertyHandler.handle_destroy_drop(prop, value)

    @staticmethod
    def handle_damage(prop, value):
        """
            Обновляет дочерние элементы свойства "Damage" на основе строки.

            Args:
                prop (dict): Свойство "Damage" с дочерними элементами.
                value (str): Строка вида "type - value, type - value, ...".
        """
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
        """
            Обновляет дочерние элементы свойства "DestroyDrop" на основе строки.

            Args:
                prop (dict): Свойство "DestroyDrop" с дочерними элементами.
                value (str): Строка вида "name - count | chance, ...".
        """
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