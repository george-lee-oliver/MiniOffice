from PySide6.QtWidgets import (QApplication, QDockWidget, QLabel, QLineEdit,
                               QMainWindow, QPushButton, QTextEdit, QToolBar,
                               QWidget, QVBoxLayout, QHBoxLayout, QFileDialog,
                               QColorDialog, QFontDialog, QPlainTextEdit)
from PySide6.QtGui import QAction, QFont, QTextCursor, QTextDocument
from PySide6.QtCore import Qt, QObject, QThread, QTimer, Signal, Slot
from pathlib import Path
import multiprocessing as mp
from queue import Empty
from threading import Event, Lock
from trabajadores import analizar_archivos


class Buzon:
    def __init__(self):
        self.lock = Lock()
        self.pendiente = None

    def guardar(self, peticion):
        with self.lock:
            self.pendiente = peticion

    def sacar(self):
        with self.lock:
            peticion = self.pendiente
            self.pendiente = None
            return peticion


class Trabajador(QObject):
    resultado = Signal(int, int, int, int)
    error = Signal(int, int, str)
    terminado = Signal()

    def __init__(self, buzon, parar):
        super().__init__()
        self.buzon = buzon
        self.parar = parar

    @Slot()
    def ejecutar(self):
        try:
            while not self.parar.is_set():
                peticion = self.buzon.sacar()
                if peticion is None:
                    self.parar.wait(0.02)
                    continue
                documento, version, texto = peticion
                try:
                    palabras = len(texto.split())
                    caracteres = len(texto)
                    if not self.parar.is_set():
                        self.resultado.emit(documento, version, palabras, caracteres)
                except Exception as error:
                    self.error.emit(documento, version, str(error))
        finally:
            self.terminado.emit()


class Ventana(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Mini Office")
        self.resize(800, 600)
        self.archivo_actual = None

        self.analizando = False
        self.documento = 1
        self.version = 0
        self.cerrando = False

        barra_menu = self.menuBar()
        menu_archivo = barra_menu.addMenu("Archivo")
        menu_editar = barra_menu.addMenu("Editar")
        menu_formato = barra_menu.addMenu("Formato")
        menu_ver = barra_menu.addMenu("Ver")
        menu_herramientas = barra_menu.addMenu("Herramientas")

        self.editor = QTextEdit()

        contenedor = QWidget()
        layout_editor = QHBoxLayout(contenedor)
        layout_editor.addStretch(1)
        layout_editor.addWidget(self.editor, 3)
        layout_editor.addStretch(1)
        self.setCentralWidget(contenedor)

        self.etiqueta_palabras = QLabel("Palabras: 0 | Caracteres: 0")
        self.statusBar().addPermanentWidget(self.etiqueta_palabras)
        self.editor.textChanged.connect(self.contar_palabras)

        accion_nuevo = QAction("Nuevo", self)
        accion_nuevo.setShortcut("Ctrl+N")
        menu_archivo.addAction(accion_nuevo)
        accion_nuevo.triggered.connect(self.nuevo)

        accion_abrir = QAction("Abrir", self)
        accion_abrir.setShortcut("Ctrl+O")
        menu_archivo.addAction(accion_abrir)
        accion_abrir.triggered.connect(self.abrir)

        accion_guardar = QAction("Guardar", self)
        accion_guardar.setShortcut("Ctrl+S")
        menu_archivo.addAction(accion_guardar)
        accion_guardar.triggered.connect(self.guardar)

        accion_salir = QAction("Salir", self)
        accion_salir.setShortcut("Ctrl+Q")
        menu_archivo.addAction(accion_salir)
        accion_salir.triggered.connect(self.close)

        accion_deshacer = QAction("Deshacer", self)
        accion_deshacer.setShortcut("Ctrl+Z")
        menu_editar.addAction(accion_deshacer)
        accion_deshacer.triggered.connect(self.editor.undo)

        accion_rehacer = QAction("Rehacer", self)
        accion_rehacer.setShortcut("Ctrl+Y")
        menu_editar.addAction(accion_rehacer)
        accion_rehacer.triggered.connect(self.editor.redo)

        accion_cortar = QAction("Cortar", self)
        accion_cortar.setShortcut("Ctrl+X")
        menu_editar.addAction(accion_cortar)
        accion_cortar.triggered.connect(self.editor.cut)

        accion_copiar = QAction("Copiar", self)
        accion_copiar.setShortcut("Ctrl+C")
        menu_editar.addAction(accion_copiar)
        accion_copiar.triggered.connect(self.editor.copy)

        accion_pegar = QAction("Pegar", self)
        accion_pegar.setShortcut("Ctrl+V")
        menu_editar.addAction(accion_pegar)
        accion_pegar.triggered.connect(self.editor.paste)

        accion_buscar = QAction("Buscar", self)
        accion_buscar.setShortcut("Ctrl+F")
        menu_editar.addAction(accion_buscar)
        accion_buscar.triggered.connect(self.mostrar_dock)

        accion_reemplazar = QAction("Reemplazar", self)
        accion_reemplazar.setShortcut("Ctrl+H")
        menu_editar.addAction(accion_reemplazar)
        accion_reemplazar.triggered.connect(self.mostrar_dock)

        accion_fuente = QAction("Tipo de letra", self)
        menu_formato.addAction(accion_fuente)
        accion_fuente.triggered.connect(self.cambiar_fuente)

        accion_color = QAction("Color de fondo", self)
        menu_formato.addAction(accion_color)
        accion_color.triggered.connect(self.cambiar_color)

        accion_negrita = QAction("Negrita", self)
        accion_negrita.setShortcut("Ctrl+B")
        menu_formato.addAction(accion_negrita)
        accion_negrita.triggered.connect(self.poner_negrita)

        accion_cursiva = QAction("Cursiva", self)
        accion_cursiva.setShortcut("Ctrl+I")
        menu_formato.addAction(accion_cursiva)
        accion_cursiva.triggered.connect(self.poner_cursiva)

        accion_subrayado = QAction("Subrayado", self)
        accion_subrayado.setShortcut("Ctrl+U")
        menu_formato.addAction(accion_subrayado)
        accion_subrayado.triggered.connect(self.poner_subrayado)

        accion_acercar = QAction("Acercar", self)
        accion_acercar.setShortcut("Ctrl++")
        menu_ver.addAction(accion_acercar)
        accion_acercar.triggered.connect(self.editor.zoomIn)

        accion_alejar = QAction("Alejar", self)
        accion_alejar.setShortcut("Ctrl+-")
        menu_ver.addAction(accion_alejar)
        accion_alejar.triggered.connect(self.editor.zoomOut)

        accion_informe = QAction("Informe de carpeta", self)
        menu_herramientas.addAction(accion_informe)
        accion_informe.triggered.connect(self.informe_carpeta)

        self.accion_detener = QAction("Detener contador", self)
        menu_herramientas.addAction(self.accion_detener)
        self.accion_detener.triggered.connect(self.detener)

        accion_prioridad = QAction("Cambiar prioridad del contador", self)
        menu_herramientas.addAction(accion_prioridad)
        accion_prioridad.triggered.connect(self.cambiar_prioridad)

        barra = QToolBar("Herramientas")
        self.addToolBar(barra)
        barra.addAction(accion_nuevo)
        barra.addAction(accion_abrir)
        barra.addAction(accion_guardar)
        barra.addSeparator()
        barra.addAction(accion_deshacer)
        barra.addAction(accion_rehacer)
        barra.addSeparator()
        barra.addAction(accion_cortar)
        barra.addAction(accion_copiar)
        barra.addAction(accion_pegar)
        barra.addSeparator()
        barra.addAction(accion_buscar)
        barra.addAction(accion_reemplazar)

        self.campo_buscar = QLineEdit()
        self.campo_buscar.setPlaceholderText("Texto a buscar")
        self.campo_buscar.returnPressed.connect(self.buscar_siguiente)
        boton_siguiente = QPushButton("Buscar siguiente")
        boton_siguiente.clicked.connect(self.buscar_siguiente)
        boton_anterior = QPushButton("Buscar anterior")
        boton_anterior.clicked.connect(self.buscar_anterior)
        boton_buscar_todas = QPushButton("Buscar todas")
        boton_buscar_todas.clicked.connect(self.buscar_todas)

        self.campo_reemplazar = QLineEdit()
        self.campo_reemplazar.setPlaceholderText("Reemplazar por")
        boton_reemplazar = QPushButton("Reemplazar")
        boton_reemplazar.clicked.connect(self.reemplazar)
        boton_reemplazar_todas = QPushButton("Reemplazar todas")
        boton_reemplazar_todas.clicked.connect(self.reemplazar_todas)

        contenido = QWidget()
        layout = QVBoxLayout()
        layout.addWidget(self.campo_buscar)
        layout.addWidget(boton_siguiente)
        layout.addWidget(boton_anterior)
        layout.addWidget(boton_buscar_todas)
        layout.addWidget(self.campo_reemplazar)
        layout.addWidget(boton_reemplazar)
        layout.addWidget(boton_reemplazar_todas)
        contenido.setLayout(layout)

        self.dock = QDockWidget("Buscar y Reemplazar", self)
        self.dock.setWidget(contenido)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.dock)
        self.dock.hide()

        self.estado_informe = QLabel("Elige una carpeta en Herramientas, Informe de carpeta")
        self.boton_cancelar = QPushButton("Cancelar")
        self.boton_cancelar.setEnabled(False)
        self.boton_cancelar.clicked.connect(self.cancelar_informe)
        self.registro = QPlainTextEdit()
        self.registro.setReadOnly(True)
        self.boton_guardar_informe = QPushButton("Guardar informe")
        self.boton_guardar_informe.setEnabled(False)
        self.boton_guardar_informe.clicked.connect(self.guardar_informe)

        contenido_informe = QWidget()
        layout_informe = QVBoxLayout()
        layout_informe.addWidget(self.estado_informe)
        layout_informe.addWidget(self.boton_cancelar)
        layout_informe.addWidget(self.registro)
        layout_informe.addWidget(self.boton_guardar_informe)
        contenido_informe.setLayout(layout_informe)

        self.dock_informe = QDockWidget("Informe de carpeta", self)
        self.dock_informe.setWidget(contenido_informe)
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, self.dock_informe)
        self.dock_informe.hide()

        self.timer = QTimer(self)
        self.timer.setInterval(100)
        self.timer.timeout.connect(self.consultar)

        self.buzon = Buzon()
        self.parar = Event()
        self.hilo = QThread(self)
        self.trabajador = Trabajador(self.buzon, self.parar)
        self.trabajador.moveToThread(self.hilo)
        self.hilo.started.connect(self.trabajador.ejecutar)
        self.trabajador.terminado.connect(self.hilo.quit)
        self.trabajador.terminado.connect(self.trabajador.deleteLater)
        self.trabajador.resultado.connect(self.mostrar_recuento)
        self.trabajador.error.connect(self.mostrar_error)
        self.hilo.finished.connect(self.finalizado)
        self.hilo.start()

    def contar_palabras(self):
        if self.parar.is_set():
            return
        self.version = self.version + 1
        self.buzon.guardar((self.documento, self.version, self.editor.toPlainText()))
        self.etiqueta_palabras.setText("Contando...")

    @Slot(int, int, int, int)
    def mostrar_recuento(self, documento, version, palabras, caracteres):
        if documento == self.documento and version == self.version:
            self.etiqueta_palabras.setText("Palabras: " + str(palabras) + " | Caracteres: " + str(caracteres))

    @Slot(int, int, str)
    def mostrar_error(self, documento, version, mensaje):
        if documento == self.documento and version == self.version:
            self.etiqueta_palabras.setText("Error al contar")
            self.statusBar().showMessage("Error en el contador: " + mensaje)

    @Slot()
    def detener(self):
        self.version = self.version + 1
        self.buzon.guardar(None)
        self.parar.set()
        self.accion_detener.setEnabled(False)
        self.etiqueta_palabras.setText("Deteniendo...")

    @Slot()
    def finalizado(self):
        if not self.hilo.wait(0):
            QTimer.singleShot(10, self.finalizado)
            return
        self.hilo.deleteLater()
        self.hilo = None
        self.trabajador = None
        if self.cerrando:
            self.close()
        else:
            self.etiqueta_palabras.setText("Contador detenido")

    @Slot()
    def cambiar_prioridad(self):
        if self.hilo is None or not self.hilo.isRunning():
            self.statusBar().showMessage("El contador no está en marcha")
            return
        antes = self.hilo.priority()
        if antes == QThread.Priority.LowPriority:
            self.hilo.setPriority(QThread.Priority.NormalPriority)
        else:
            self.hilo.setPriority(QThread.Priority.LowPriority)
        despues = self.hilo.priority()
        self.statusBar().showMessage("Prioridad del contador: " + antes.name + " -> " + despues.name)

    def closeEvent(self, evento):
        self.cerrando = True
        if self.analizando:
            self.cancelar_informe()
        if self.hilo is not None:
            self.detener()
        if self.hilo is not None or self.analizando:
            evento.ignore()
        else:
            evento.accept()

    def nuevo(self):
        self.documento = self.documento + 1
        self.editor.clear()
        self.archivo_actual = None
        self.statusBar().showMessage("Documento nuevo", 3000)

    def abrir(self):
        ruta, filtro = QFileDialog.getOpenFileName(self, "Abrir")
        if ruta == "":
            return
        with open(ruta, "r", encoding="utf-8") as archivo:
            texto = archivo.read()
        self.documento = self.documento + 1
        self.editor.setPlainText(texto)
        self.archivo_actual = ruta
        self.statusBar().showMessage("Archivo abierto con éxito", 3000)

    def guardar(self):
        if self.archivo_actual is None:
            ruta, filtro = QFileDialog.getSaveFileName(self, "Guardar")
            if ruta == "":
                return
            self.archivo_actual = ruta
        with open(self.archivo_actual, "w", encoding="utf-8") as archivo:
            archivo.write(self.editor.toPlainText())
        self.statusBar().showMessage("Archivo guardado con éxito", 3000)

    def mostrar_dock(self):
        self.dock.show()
        self.campo_buscar.setFocus()

    def buscar_siguiente(self):
        texto = self.campo_buscar.text()
        if texto == "":
            self.statusBar().showMessage("Escribe un texto para buscar", 3000)
            return
        if self.editor.find(texto):
            self.statusBar().showMessage("Se ha encontrado", 3000)
        else:
            self.statusBar().showMessage("No se han encontrado más hacia adelante", 3000)

    def reemplazar(self):
        texto_buscado = self.campo_buscar.text()
        if texto_buscado == "":
            self.statusBar().showMessage("Escribe un texto para buscar", 3000)
            return
        texto_seleccionado = self.editor.textCursor().selectedText()
        if texto_seleccionado.lower() == texto_buscado.lower():
            self.editor.insertPlainText(self.campo_reemplazar.text())
            self.statusBar().showMessage("Texto reemplazado", 3000)
        else:
            self.buscar_siguiente()

    def cambiar_fuente(self):
        ok, fuente = QFontDialog.getFont(self)
        if ok:
            self.editor.setFont(fuente)

    def cambiar_color(self):
        color = QColorDialog.getColor()
        if color.isValid():
            self.editor.setStyleSheet("background-color: " + color.name())

    def buscar_anterior(self):
        texto = self.campo_buscar.text()
        if texto == "":
            self.statusBar().showMessage("Escribe un texto para buscar", 3000)
            return
        if self.editor.find(texto, QTextDocument.FindFlag.FindBackward):
            self.statusBar().showMessage("Se ha encontrado", 3000)
        else:
            self.statusBar().showMessage("No se han encontrado más hacia atrás", 3000)

    def buscar_todas(self):
        texto = self.campo_buscar.text()
        if texto == "":
            self.statusBar().showMessage("Escribe un texto para buscar", 3000)
            return
        self.editor.moveCursor(QTextCursor.MoveOperation.Start)
        contador = 0
        while self.editor.find(texto):
            contador = contador + 1
        if contador == 0:
            self.statusBar().showMessage("No se ha encontrado el texto", 3000)
        else:
            self.statusBar().showMessage("Se han encontrado " + str(contador) + " coincidencias", 3000)

    def reemplazar_todas(self):
        texto = self.campo_buscar.text()
        if texto == "":
            self.statusBar().showMessage("Escribe un texto para buscar", 3000)
            return
        self.editor.moveCursor(QTextCursor.MoveOperation.Start)
        contador = 0
        while self.editor.find(texto):
            self.editor.insertPlainText(self.campo_reemplazar.text())
            contador = contador + 1
        if contador == 0:
            self.statusBar().showMessage("No se ha encontrado el texto", 3000)
        else:
            self.statusBar().showMessage("Se han reemplazado " + str(contador) + " coincidencias", 3000)

    def poner_negrita(self):
        if self.editor.fontWeight() == QFont.Weight.Bold:
            self.editor.setFontWeight(QFont.Weight.Normal)
        else:
            self.editor.setFontWeight(QFont.Weight.Bold)

    def poner_cursiva(self):
        if self.editor.fontItalic():
            self.editor.setFontItalic(False)
        else:
            self.editor.setFontItalic(True)

    def poner_subrayado(self):
        if self.editor.fontUnderline():
            self.editor.setFontUnderline(False)
        else:
            self.editor.setFontUnderline(True)

    def informe_carpeta(self):
        if self.analizando:
            return
        carpeta = QFileDialog.getExistingDirectory(self, "Elegir carpeta")
        if carpeta == "":
            return
        rutas = []
        for ruta in Path(carpeta).glob("*.txt"):
            rutas.append(str(ruta))
        if len(rutas) == 0:
            self.statusBar().showMessage("La carpeta no tiene archivos .txt", 3000)
            return
        self.dock_informe.show()
        self.arrancar(rutas)

    def arrancar(self, rutas):
        ctx = mp.get_context("spawn")
        self.cola = ctx.Queue()
        self.parada = ctx.Event()
        self.procesos = []

        self.rutas = rutas

        self.total_archivos = len(rutas)
        self.resultados = []
        self.errores = 0
        self.fines = 0

        lotes = [rutas[0::2], rutas[1::2]]
        for lote in lotes:
            p = ctx.Process(target=analizar_archivos, args=(lote, self.cola, self.parada))
            p.start()
            self.procesos.append(p)
        self.analizando = True
        self.registro.clear()
        self.estado_informe.setText("Analizando " + str(len(rutas)) + " archivos con 2 procesos.")
        self.boton_cancelar.setEnabled(True)
        self.boton_guardar_informe.setEnabled(False)
        self.timer.start()

    def consultar(self):
        while True:
            try:
                mensaje = self.cola.get_nowait()
            except Empty:
                break
            if mensaje["tipo"] == "resultado":
                self.resultados.append(mensaje)
                self.registro.appendPlainText(mensaje["archivo"] + ": " + str(mensaje["palabras"]) + " palabras, " +
                                              str(mensaje["caracteres"]) + " caracteres")
            elif mensaje["tipo"] == "error":
                self.errores = self.errores + 1
                self.registro.appendPlainText(mensaje["archivo"] + ": no se ha podido leer")
            elif mensaje["tipo"] == "fin":
                self.fines = self.fines + 1
        self.estado_informe.setText("Analizados " + str(len(self.resultados)) + " de " + str(self.total_archivos) +
                                    " archivos")
        if self.fines == 2:
            for p in self.procesos:
                if p.is_alive():
                    return
            self.terminar()

    def cancelar_informe(self):
        self.parada.set()
        self.boton_cancelar.setEnabled(False)
        self.estado_informe.setText("Cancelación solicitada")

    def terminar(self):
        self.timer.stop()
        for p in self.procesos:
            p.join()
            p.close()
        self.cola.close()
        self.cola.join_thread()
        self.analizando = False
        self.boton_cancelar.setEnabled(False)
        self.boton_guardar_informe.setEnabled(True)
        total_palabras = 0
        total_caracteres = 0
        for resultado in self.resultados:
            total_palabras = total_palabras + resultado["palabras"]
            total_caracteres = total_caracteres + resultado["caracteres"]
        self.registro.appendPlainText("")
        self.registro.appendPlainText("TOTAL: " + str(total_palabras) + " palabras, " +
                                      str(total_caracteres) + " caracteres")
        if self.cerrando:
            self.close()
            return
        if self.parada.is_set():
            self.estado_informe.setText("Análisis cancelado: " + str(len(self.resultados)) + " de " +
                                        str(self.total_archivos) + " archivos")
        else:
            texto = "Análisis terminado: " + str(len(self.resultados)) + " archivos"
            if self.errores > 0:
                texto = texto + " (" + str(self.errores) + " no se han podido leer)"
            self.estado_informe.setText(texto)

    def guardar_informe(self):
        ruta, filtro = QFileDialog.getSaveFileName(self, "Guardar informe", "informe.txt", "Texto (*.txt)")
        if ruta == "":
            return
        for original in self.rutas:
            if Path(original).resolve() == Path(ruta).resolve():
                self.statusBar().showMessage("No se puede guardar encima de un archivo analizado", 3000)
                return
        with open(ruta, "w", encoding="utf-8") as archivo:
            archivo.write(self.registro.toPlainText())
        self.statusBar().showMessage("Informe guardado con éxito", 3000)


if __name__ == "__main__":
    app = QApplication([])
    ventana = Ventana()
    ventana.show()
    app.exec()
