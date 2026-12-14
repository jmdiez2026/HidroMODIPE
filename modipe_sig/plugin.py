"""QGIS menu, toolbar and compact launcher; native Processing dialogs do the work."""
from pathlib import Path
from qgis.PyQt.QtCore import QUrl, Qt, QTimer
from qgis.PyQt.QtGui import QIcon, QDesktopServices
from qgis.PyQt.QtWidgets import (QAction,QDialog,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QScrollArea,QWidget,QFrame,QMessageBox,QTextBrowser,QFileDialog,QApplication)
from qgis.core import QgsApplication,QgsProject,QgsRasterLayer,QgsVectorLayer,QgsCoordinateReferenceSystem
from .algorithms import Provider
from . import updater
ROOT=Path(__file__).parent

MODULES=[('01','MODIPÉ clásico','Aguacero, serie o año · P0 / NC · capacidad límite','clasico'),
('02','Cartografía de umbrales','CLC + suelo A–D + pendientes · P0 y NC I/II/III','umbrales'),
('03','Escorrentía distribuida','Balance D8 sin tiempo · infiltración, captación y reboses','d8'),
('04','Áreas de impluvio y recepción','Extraer parámetros y escorrentía por polígonos','zonas'),
('05','Disponibilidad de cartografía','Consultar cobertura por resolución de fuentes de un catálogo','catalogo'),
('06','Mediciones y presupuesto','Parcelas · microcuencas, ahoyado, subsolado, zanjas, terrazas','presupuesto'),
('07','Catálogo WCS','Descubrir coberturas del IGN u otro servidor','wcs'),
('08','Recorte / descarga numérica','GeoTIFF local, COG o WCS · rectángulo y tamaño de píxel','recortar'),
('09','Microcuencas por polígonos','Combinar caracterización por zona con CAPA y aguacero','microcuencas'),
('10','Mosaico de teselas','Combinar fuentes y descargar el área elegida','mosaico')]

class ModipePlugin:
    def __init__(self,iface): self.iface=iface;self.provider=None;self.actions=[];self.window=None
    def initProcessing(self):
        """Register once, both in QGIS Desktop and in qgis_process."""
        if self.provider is not None:
            return
        provider = Provider()
        if not QgsApplication.processingRegistry().addProvider(provider):
            raise RuntimeError('No se pudo registrar el proveedor de procesos de HidroMODIPÉ.')
        self.provider = provider

    def initGui(self):
        self.initProcessing()
        a=QAction(QIcon(str(ROOT/'icon.svg')),'HidroMODIPÉ · Panel de trabajo',self.iface.mainWindow());a.triggered.connect(self.show);self.iface.addPluginToMenu('&HidroMODIPÉ',a);self.iface.addToolBarIcon(a);self.actions.append(a)
        for _,name,_,alg in MODULES:
            a=QAction(name,self.iface.mainWindow());a.triggered.connect(lambda checked=False,x=alg:self.open_algorithm(x));self.iface.addPluginToMenu('&HidroMODIPÉ',a);self.actions.append(a)
        a=QAction('Cargar datos de demostración',self.iface.mainWindow());a.triggered.connect(self.demo);self.iface.addPluginToMenu('&HidroMODIPÉ',a);self.actions.append(a)
        a=QAction('Actualizar versión…',self.iface.mainWindow());a.triggered.connect(self.update_version);self.iface.addPluginToMenu('&HidroMODIPÉ',a);self.actions.append(a)
    def unload(self):
        if self.window:self.window.close();self.window.deleteLater();self.window=None
        for i,a in enumerate(self.actions):
            self.iface.removePluginMenu('&HidroMODIPÉ',a)
            if i==0:self.iface.removeToolBarIcon(a)
        self.actions=[]
        if self.provider:QgsApplication.processingRegistry().removeProvider(self.provider);self.provider=None
    def open_algorithm(self,key):
        import processing
        processing.execAlgorithmDialog('modipe_sig:'+key,{})
    def open_file(self,name): QDesktopServices.openUrl(QUrl.fromLocalFile(str(ROOT/name)))
    def show(self):
        if self.window is None:
            self.window=QDialog(self.iface.mainWindow());self.window.setWindowTitle('HidroMODIPÉ | Conservación de aguas');self.window.resize(760,730)
            l=QVBoxLayout(self.window);title=QLabel(f'<h1>HidroMODIPÉ <small>{updater.installed_version()}</small></h1><p>Restauración hidrológico-forestal · Prototipo de investigación</p>');title.setWordWrap(True);l.addWidget(title)
            text=QLabel('Modelo original: Andrés Martínez de Azagra Paredes. MODIPÉ 2.0: José Miguel Hospital Villacorta y Andrés Martínez de Azagra. Seleccione un módulo para abrir su formulario nativo de QGIS.');text.setWordWrap(True);l.addWidget(text)
            buttons=QHBoxLayout()
            for label,cb in [('Datos de demostración',self.demo),('Guía de uso',lambda:self.open_file('README.md')),('Fuentes de cartografía',self.sources)]:
                b=QPushButton(label);b.clicked.connect(cb);buttons.addWidget(b)
            l.addLayout(buttons);updates=QPushButton('Actualizar versión…');updates.clicked.connect(self.update_version);l.addWidget(updates);scroll=QScrollArea();scroll.setWidgetResizable(True);content=QWidget();v=QVBoxLayout(content)
            for n,name,description,alg in MODULES:
                card=QFrame();card.setFrameShape(QFrame.StyledPanel);h=QHBoxLayout(card);tag=QLabel(n);tag.setStyleSheet('font-size:20px;font-weight:bold;color:#238078;padding:6px;');h.addWidget(tag)
                desc=QLabel(f'<b>{name}</b><br/>{description}');desc.setWordWrap(True);h.addWidget(desc,1);go=QPushButton('Abrir');go.clicked.connect(lambda checked=False,x=alg:self.open_algorithm(x));h.addWidget(go);v.addWidget(card)
            v.addStretch();scroll.setWidget(content);l.addWidget(scroll,1)
            status=QLabel('Versión experimental. Sin simulación temporal. Las cartografías de alta resolución no mejoran la precisión temática de CLC/HYSOGs.');status.setWordWrap(True);l.addWidget(status)
        self.window.show();self.window.raise_();self.window.activateWindow()
    def update_version(self):
        parent=self.iface.mainWindow()
        dialog=QMessageBox(parent);dialog.setWindowTitle('HidroMODIPÉ · Actualizaciones')
        dialog.setText(f'Versión instalada: {updater.installed_version()}')
        dialog.setInformativeText('Compruebe las publicaciones de GitHub o instale un ZIP de confianza. No se instala nada sin su autorización. Para un repositorio privado puede usar GitHub CLI (gh auth login) o el navegador autenticado.')
        check=dialog.addButton('Comprobar en GitHub',QMessageBox.ActionRole)
        browser=dialog.addButton('Abrir publicaciones',QMessageBox.ActionRole)
        local=dialog.addButton('Instalar desde ZIP…',QMessageBox.ActionRole)
        dialog.addButton(QMessageBox.Cancel);dialog.exec();choice=dialog.clickedButton()
        if choice==browser:
            QDesktopServices.openUrl(QUrl(updater.RELEASES_URL));return
        if choice==local:
            path,_=QFileDialog.getOpenFileName(parent,'ZIP de HidroMODIPÉ','','Paquetes ZIP (*.zip)')
            if path:self.install_update(path)
            return
        if choice!=check:return
        try:
            QApplication.setOverrideCursor(Qt.WaitCursor)
            try:release=updater.latest_release()
            finally:QApplication.restoreOverrideCursor()
            if updater.version_tuple(release['version'])<=updater.version_tuple(updater.installed_version()):
                QMessageBox.information(parent,'HidroMODIPÉ','Ya tiene la última versión publicada.');return
            answer=QMessageBox.question(parent,'Actualización disponible',f"Versión {release['version']} disponible. ¿Descargar e instalar el ZIP desde el repositorio configurado? Guarde su proyecto antes de continuar. Solo instale publicaciones de confianza.",QMessageBox.Yes|QMessageBox.No,QMessageBox.No)
            if answer!=QMessageBox.Yes:return
            import tempfile
            folder=tempfile.mkdtemp(prefix='hidromodipe-update-')
            QApplication.setOverrideCursor(Qt.WaitCursor)
            try:path=updater.download_release(release,folder)
            finally:QApplication.restoreOverrideCursor()
            self.install_update(str(path))
        except Exception as exc:
            QMessageBox.warning(parent,'HidroMODIPÉ · Actualizaciones',str(exc))
    def install_update(self,path):
        parent=self.iface.mainWindow()
        try:version=updater.validate_zip(path,updater.installed_version())
        except Exception as exc:
            QMessageBox.warning(parent,'ZIP no válido',str(exc));return
        answer=QMessageBox.question(parent,'Confirmar instalación',f'Instalar HidroMODIPÉ {version} desde:\n{path}\n\nSolo continúe si confía en el origen. Guarde el proyecto y cierre los procesos en ejecución.',QMessageBox.Yes|QMessageBox.No,QMessageBox.No)
        if answer!=QMessageBox.Yes:return
        if self.window:self.window.close()
        # Defer: the native installer may unload this very plugin.
        def install():
            try:
                import pyplugin_installer
                if pyplugin_installer.instance().installFromZipFile(str(path)) is False:
                    raise RuntimeError('QGIS no pudo instalar el paquete.')
            except Exception as exc:
                QMessageBox.warning(parent,'Instalación manual necesaria',f'{exc}\n\nInstale el ZIP desde Complementos → Administrar e instalar complementos → Instalar a partir de ZIP:\n{path}')
        QTimer.singleShot(0,install)
    def demo(self):
        project=QgsProject.instance();folder=ROOT/'examples';loaded=[]
        for file,name in [('demo_mdt.tif','Demo · MDT (sintético)'),('demo_clc.tif','Demo · CLC (sintético)'),('demo_hsg.tif','Demo · suelo (sintético)'),('demo_capa.tif','Demo · CAPA L/celda (sintético)')]:
            layer=QgsRasterLayer(str(folder/file),name)
            if layer.isValid():project.addMapLayer(layer);loaded.append(layer)
        for file,name in [('demo_zonas.geojson','Demo · Impluvio y recepción'),('demo_parcelas.geojson','Demo · Parcelas')]:
            layer=QgsVectorLayer(str(folder/file),name,'ogr')
            if layer.isValid():project.addMapLayer(layer);loaded.append(layer)
        if not loaded:QMessageBox.warning(self.iface.mainWindow(),'MODIPÉ-SIG','No se han podido abrir datos de demostración.');return
        # Zoom using transformed extent, preserving existing project CRS.
        from qgis.core import QgsCoordinateTransform
        canvas=self.iface.mapCanvas();ext=loaded[0].extent();tr=QgsCoordinateTransform(loaded[0].crs(),canvas.mapSettings().destinationCrs(),project);canvas.setExtent(tr.transformBoundingBox(ext));canvas.refresh()
        self.iface.messageBar().pushSuccess('MODIPÉ-SIG','Capas sintéticas cargadas. Extensión del MDT de demostración; CRS EPSG:25830, píxel 5 m.')
    def sources(self):
        dlg=QDialog(self.iface.mainWindow());dlg.setWindowTitle('Cartografía: fuentes y límites');dlg.resize(650,480);layout=QVBoxLayout(dlg);view=QTextBrowser();view.setOpenExternalLinks(True);view.setHtml('''<h2>Fuentes cartográficas</h2><p>Seleccione el rectángulo sobre el lienzo de QGIS, con su cartografía base preferida. No se utiliza una imagen WMS como ráster de códigos.</p><p><b>MDT</b> · <a href="https://centrodedescargas.cnig.es/CentroDescargas/modelos-digitales-elevaciones">Catálogo CNIG</a> (0,5; 2; 5; 25; 200 m). El WCS del IGN se consulta mediante el módulo 07. 100 m es resolución de remuestreo.</p><p><b>CORINE</b> · <a href="https://land.copernicus.eu/en/products/corine-land-cover/clc2018?tab=download">Copernicus CLC2018</a> · ráster 100 m o vector. También puede usar una capa WFS con código.</p><p><b>HYSOGs250m</b> · <a href="https://doi.org/10.3334/ORNLDAAC/1566">Ross et al. (2018)</a>. Seleccione GeoTIFF local o COG y revise los códigos de suelo dual.</p><p><b>Umbrales</b> · <a href="https://www.miteco.gob.es/es/agua/temas/gestion-de-los-riesgos-de-inundacion/snczi/guia-metodologica-determinacion-zonas-inundables.html">Guía SNCZI</a>, anejo II, tabla 2.</p><p>Los módulos 05, 07, 08 y 10 permiten consultar y recortar fuentes numéricas. La detección nacional automatizada de teselas MDT50 cm y MDT02 todavía no está implementada.</p>''');layout.addWidget(view);dlg.exec()
