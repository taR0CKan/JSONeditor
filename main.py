from itemeditor import ItemEditor
from PyQt5.QtWidgets import QApplication

if __name__ == '__main__':
    import sys
    app = QApplication(sys.argv)
    window = ItemEditor()
    window.show()
    sys.exit(app.exec_())