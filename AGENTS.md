# MODIPÉ-SIG: instrucciones de continuación para Codex

Objetivo: plugin QGIS de investigación en conservación de aguas, en homenaje al modelo de Andrés Martínez de Azagra Paredes. No presentar esta reimplementación como oficial ni asignar autoría pública sin acuerdo. Leer README.md, METODOLOGIA.md y data/NOTAS_TABLA.md antes de cambiar código. Documentación científica de referencia: Manual Modipé 2 0.pdf, Estudio de casos.pdf, Artículo en Montes.pdf, Coeficientes de escorrentía.pdf y presentaciones aportadas por JM, mantenidas fuera del repo. No ejecutar automáticamente instaladores antiguos ni enviar archivos a terceros.

## Invariantes
- Motor hidrológico independiente de PyQGIS, sin dependencia de interfaz: `core.py`, `thresholds.py`, `routing.py`, `budget.py`.
- Mantener modo de entrada NC y P0 con conversión bidireccional, ambas convenciones explícitas, y rectas de humedad configurables. Default 5080 y 50,8; a1=10/4,2 y a3=10/23. No aplicar β o humedad dos veces.
- Conservar exactamente las dos ramas de MODIPÉ y casos de prueba originales. Las alternativas espaciales son nuevas, no sustituir silenciosamente la formulación original.
- L = mm·m². NoData no es 0. Categorical remuestreo vecino próximo. Almacenamiento extensivo L/celda no se interpola. Cierre global obligatorio, salidas de dominio separadas de flujos internos y excedentes en depresiones.
- No simular tiempo/Manning/Saint-Venant en la primera versión espacial. Documentar hipótesis y sensibilidad de resolución. No falsear información de fuentes ni precios.

## Estructura y pruebas
- `plugin.py`: menú, icono y panel. `algorithms.py`: proveedor Processing. `geo.py`: GDAL/OGR, CRS y mallas. `data/`: LUT. `examples/`: demo, CSV, referencias. `tests/`: pruebas NumPy y smoke QGIS.
- Ejecutar desde el directorio que contiene `modipe_sig`: `python -m unittest discover -s modipe_sig/tests -v` y `python -m compileall -q modipe_sig`. En QGIS Python, ejecutar `from modipe_sig.tests.qgis_smoke import run; run()`.
- No se ha probado el entorno PyQGIS todavía. Primera tarea: instalar en la versión exacta de JM, ejecutar smoke, reparar APIs y validar el flujo completo sin red. Añadir pruebas GDAL reales, tolerancias de rasterización y reproyección, y revisar memoria para mallas grandes.

## Prioridades pendientes
1. Contrastar íntegramente la LUT con las imágenes de la guía SNCZI (errores de códigos marcados); confirmar las rectas de humedad propuestas por JM; revisar Excel Microcuenca.xls y ejemplos adicionales, contrastar con ejecutable original en Windows autorizado.
2. Automatizar descubrimiento y descarga por AOI de teselas MDT 0,5/2/5/25/200 m (CNIG), distinguir nativo/disponible/remuestreado; comprobar WCS, WFS de CORINE (incluido esquema de códigos), HYSOGs original. Añadir caché local, cancelación, límites, metadatos y licencia; no inferir cobertura de una capa inexistente.
3. Incorporar editor de unidades y diseñador espacial: polígonos de impluvio/recepción, edición de P0 antes/después, rasterización conservativa de CAPA y barreras, conectividad hasta receptor designado, control de solape y área aportante; comparar escenarios espacialmente con misma máscara; validar reinfiltración y resolución, evaluar depresiones con cota-volumen.
4. Medición de trazados reales sobre curvas de nivel, diferentes técnicas, varias partidas por parcela, replanteo, importación de bases vigentes TRAGSA/Colegio de Montes, BC3, memorias y planos; evaluación coste por m³ adicional conservado.
5. Mejorar interfaz con selector gráfico de extensiones, presets, edición visual de tablas de parámetros, exportación de mapas y proyectos, soporte para QGIS 4 una vez validado. Establecer protocolo científico de validación con autores. 

Cada cambio debe incluir pruebas, nota de alcance y registro de procedencia. No afirmar que los módulos no ejecutados están validados. Conservar archivo ZIP instalable con carpeta raíz `modipe_sig/metadata.txt`.

## Versionado y actualización
Nombre visible HidroMODIPÉ, identificador de instalación `modipe_sig` (conservar para actualizar sin instalar un segundo complemento), destino `jmdiez2026/HidroMODIPE`. Cada publicación debe adjuntar un ZIP instalable `HidroMODIPE_X_Y_Z.zip`, con versión idéntica en `metadata.txt` y etiqueta `vX.Y.Z`. No publicar documentos originales aportados ni credenciales. Mantener el actualizador explícito y seguro (`updater.py`); prueba de actualización real en QGIS pendiente. Para repositorio privado utilizar `gh auth login` o ZIP descargado en navegador autenticado.
