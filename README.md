# HidroMODIPÉ · versión 0.1.1 experimental

> Estado de este repositorio: documentación inicial de la versión 0.1.1. El código y el ZIP instalable todavía están pendientes de transferencia a GitHub.

**Conservación de aguas y restauración hidrológico-forestal en QGIS**  
14 de diciembre de 2026 · Primera implementación independiente para pruebas.

Modelo original: **Andrés Martínez de Azagra Paredes** (1996). MODIPÉ 2.0 (2004): José Miguel Hospital Villacorta y Andrés Martínez de Azagra. El presente código es una reimplementación nueva, no una modificación de su ejecutable ni una versión oficial autorizada por sus autores. Las extensiones SIG son hipótesis nuevas de investigación. No distribuir públicamente sin acordar autoría y condiciones de licencia.

## 1. Instalación

1. Descargar `HidroMODIPE_0_1_1.zip`. **No es necesario descomprimirlo para instalarlo.**
2. Abrir QGIS 3.x (objetivo: 3.28 o posterior; recomendado probar primero en 3.40 LTR o una versión 3.x mantenida). Activar el complemento nativo Processing/Procesos.
3. Complementos → Administrar e instalar complementos → Instalar a partir de ZIP → elegir el archivo.
4. Abrir el icono verde MODIPÉ-SIG o el menú Complementos → HidroMODIPÉ. También aparece el proveedor MODIPÉ-SIG en la caja de herramientas de Procesos.

Dependencias: Python, NumPy, GDAL/OGR y PyQt que acompañan normalmente a QGIS. No instalar paquetes adicionales dentro de QGIS. No se necesita el ejecutable antiguo. Este paquete **no ha sido ejecutado dentro de QGIS** en el entorno de desarrollo; es una versión alfa que necesita la prueba de integración indicada en §7. QGIS 4 no se ha evaluado.

## 2. Qué incluye

| Proceso | Funcionalidad implementada |
|---|---|
| 01 · MODIPÉ clásico | Entradas NC o P0 en condición II; aguacero, serie CSV o año por ternas; ANTES, PIMP, DESP, PROM, Es1, Es2, P2, NEQ, CAPAL, CAPMIN y cierre. |
| 02 · Cartografía de umbrales | CLC ráster o vector (WFS), HSG, MDT o pendiente; tabla CSV editable; P0 y NC para I/II/III; control de calidad. |
| 03 · Balance D8 | Lluvia uniforme o espacial, parámetros NC/P0, volumen de CAPA por celda, reinfiltración opcional, conectividad D8, depresiones y balance global. |
| 04 · Caracterización por zonas | P0 aritmético, NC ponderado, P0 de NC medio, escorrentía celda a celda y cobertura por polígono. |
| 05 · Disponibilidad | Cobertura estimada por producto y resolución de fuentes de un catálogo CSV; número de celdas y volumen sin comprimir. |
| 06 · Mediciones y presupuesto | Parcelas, diseño por actuación y tarifas importadas; unidades, longitudes, volúmenes, PEM, gastos generales, BI e IVA. |
| 07 · Catálogo WCS | Descubrimiento de coberturas GDAL desde un servidor WCS (IGN por defecto). |
| 08 · Recorte / descarga | Recortar GeoTIFF local, COG HTTPS o cobertura WCS a rectángulo y tamaño de píxel. |
| 09 · Microcuencas vectoriales | Asociar zonas de impluvio y recepción del proceso 04 con CAPA y simular unidades independientes. |
| 10 · Mosaico | Combinar las fuentes de un producto de un catálogo, conservando NoData. |

Todos los procesos están disponibles en formularios de QGIS y se pueden encadenar desde el modelador gráfico o Python de QGIS. Los CSV usan coma como separador y punto decimal; se guardan en UTF-8 con BOM para facilitar su lectura. Los informes JSON conservan los resultados sin redondear.

## 3. Primer ensayo: reproducir el manual de Andrés

En el módulo 01, mantener las entradas por defecto: NAC=NI=80; NR=70; S1=8 m², S2=2 m²; CAPA=100 L; P=50 mm; J=I. Seleccionar conversión exacta MODIPÉ, humedad por defecto y agregación original. Abrir los dos resultados.

| Resultado | Valor esperado (redondeado) |
|---|---:|
| ANTES | 47,7 mm |
| PIMP | 47,7 mm |
| DESP | 59,1 mm |
| PROM | 50,0 mm |
| CAPAL | 14,2 L |
| P2(I) / P2(II) / P2(III) | 80,2 / 46,6 / 29,7 mm |

Para trabajar directamente con umbrales, seleccionar P0 en condición II y cambiar PAC, P1 y PR a **12,7; 12,7; 21,77142857142857 mm**, respectivamente. Se obtiene el mismo resultado. El informe siempre devuelve NC y P0, sin redondeo durante los cálculos.

Serie de contraste: `examples/serie_manual.csv` (30 mm, J=1,2,3). Año: `examples/albox_1989.csv`, caso III; se han explicitado los meses de periodo vegetativo (abril a septiembre) para reproducir los resultados del manual. El CSV anual contiene `mes,Pm,Mm,Dm,vegetativo`; el último es 1 en periodo vegetativo y 0 en reposo. El JSON contiene resultados agregados y aguaceros virtuales; el CSV, filas por episodio con un peso (número virtual de días). El modelo supone que los microembalses se vacían entre episodios.

## 4. Ensayo SIG sin descargar datos

En el panel, pulse «Datos de demostración». Las capas están generadas artificialmente para comprobar el funcionamiento, **no son datos reales** de Valladolid ni de ninguna zona. La carpeta `examples` contiene también los archivos originales. Para pruebas utilice CRS EPSG:25830 y extensión exacta `350000,350400,4620000,4620400 [EPSG:25830]`, o calcule desde la capa Demo MDT mediante el selector de extensión. En QGIS el orden en la entrada de extensión es xmin,xmax,ymin,ymax.

1. Ejecute 02 con `demo_clc.tif`, `demo_hsg.tif`, `demo_mdt.tif`, codificación CLC por códigos, 5 m, modo estricto y β=1. Guarde los tres GeoTIFF en una carpeta de trabajo. Debe cubrir 100% de la malla de 80×80 celdas. La banda 1 del P0 y NC es condición II; banda 2 es I; banda 3 es III. Cambie la banda en la simbología de QGIS. QA tiene las banderas de calidad en la banda 1 y la pendiente (%) en la 2.
2. Ejecute 03 con el MDT de demostración, el P0 calculado, 50 mm y J=II. Ejecute una vez con CAPA=0 y otra con `demo_capa.tif` (volúmenes en litros por celda). Compare los JSON. No cambie de malla ni máscara entre escenarios. El GeoTIFF de balance tiene diez bandas con nombres descriptivos. Se puede cargar varias veces y representar bandas diferentes.
3. Ejecute 04 sobre `demo_zonas.geojson`, campo `id`, J=II. Use el CSV obtenido en 09 junto a `demo_pares.csv`. Las unidades son independientes en 09. Para datos reales aporte también el CSV del escenario previo en J=II; si no, se usa PAC=P1 como hipótesis explícita.
4. Ejecute 06 con `demo_parcelas.geojson`, `demo_diseno.csv` y `demo_tarifas_NO_OFICIALES.csv`. Las tarifas son ficticias y **solo** para demostrar el proceso. Sustitúyalas por una tabla de precios oficial contrastada antes de un estudio.
5. Ejecute 05 con `demo_catalogo.csv`, usando el mismo rectángulo. El catálogo incluye dos MDT sintéticos de 5 y 25 m. Use 10 para recortar el producto elegido. El archivo `demo_balance_referencia.json` y `demo_p0_II_referencia.tif` se calcularon mediante el núcleo NumPy independiente; la pendiente de referencia se obtuvo con diferencias finitas, no con el algoritmo Horn de GDAL, pero las clases de pendiente coinciden en este ejemplo.

Los resultados temporales de QGIS pueden desaparecer cuando se cierre el programa; utilice rutas definitivas para un proyecto real.

## 5. Datos oficiales y configuración

El rectángulo se puede dibujar sobre **cualquier mapa base cargado en QGIS** (relieve, ortofoto, topográfico, etc.). No se incorpora un acceso no autorizado a Google Relief. El selector de CRS permite ETRS89/UTM en su huso o cualquier CRS proyectado métrico adecuado.

**MDT:** [CNIG](https://centrodedescargas.cnig.es/CentroDescargas/modelos-digitales-elevaciones) distribuye productos de 0,5, 2, 5, 25 y 200 m. Los MDT de 0,5 y 2 m pueden tener cobertura parcial. El [WCS oficial](https://servicios.idee.es/wcs-inspire/mdt) está documentado para 5, 25, 200 y otros productos; módulo 07 consulta realmente el catálogo cuando el usuario ejecuta QGIS. No se presupone que los MDT de 0,5 o 2 m estén publicados en WCS. 100 m es un tamaño de malla configurable, no se etiqueta como producto nativo del IGN. Para alta resolución, localizar las teselas oficiales en el Centro de Descargas y añadir sus rutas o enlaces directos COG al catálogo. Los módulos 05/10 consultan y combinan las fuentes aportadas. **Falta automatizar el descubrimiento de todas las teselas de 0,5/2 m a partir del rectángulo**, y verificar los servidores reales de extremo a extremo. 

**CLC:** [Copernicus CLC2018](https://land.copernicus.eu/en/products/corine-land-cover/clc2018?tab=download) y [Centro de Descargas CNIG CLC](https://centrodedescargas.cnig.es/CentroDescargas/corine-land-cover). Para ver el mapa: WMS `https://servicios.idee.es/wms-inspire/ocupacion-suelo`. Para obtener polígonos: WFS `https://servicios.idee.es/wfs-inspire/ocupacion-suelo`. Añadir la conexión WFS en QGIS y seleccionar la capa que contenga código CLC numérico; si el esquema INSPIRE no expone el código directamente, descargar el GeoPackage y seleccionar el campo de código. El proceso 02 solicita las entidades en el rectángulo, transforma al CRS de trabajo y rasteriza. No interpreta colores de WMS. Puede usar GeoTIFF con código de 3/5 cifras o la codificación de 44 índices 1–44. **Compruebe la tabla de atributos/leyenda de su edición; los índices de un producto pueden diferir.**

**HYSOGs250m:** Ross et al. (2018), DOI [10.3334/ORNLDAAC/1566](https://doi.org/10.3334/ORNLDAAC/1566). El producto original utiliza 1=A, 2=B, 3=C, 4=D, 11=A/D, 12=B/D, 13=C/D, 14=D/D. Puede suministrar un ráster propio con esos códigos. La opción por defecto para suelo dual es D (sin drenaje); se puede seleccionar grupo drenado o NoData. Existe un [COG derivado de Stanford](https://data.naturalcapitalalliance.stanford.edu/dataset/sts-c248985b3821c0f91f458b3188b4ab1b92b3e95679ec6bd99565bab55fd8616e) de acceso por URL: `https://data.naturalcapitalalliance.stanford.edu/download/global/HYSOGs250m/HYSOGs250m_Soil_Groups_reclassified.tif`. Verificar su recodificación antes de usarlo, pues no equivale al producto original. Módulos 02 y 08 admiten esa clase de enlace COG; la descarga remota no se ha probado aquí. El original tiene paso de 7,5 segundos de arco (aprox. 250 m), y CLC 2018 100 m ráster y 25 ha de unidad cartografiable. No se puede aumentar la resolución temática al generar un P0 de 0,5 m.

**Tabla:** `data/snczi_clc2000.csv`, valores numéricos de la Guía Metodológica SNCZI (MARM, 2011), Anejo II, tabla 2, pp. 290–294. Se ha transcrito la tabla de la versión textual accesible de la publicación y conservado variantes de un mismo código. No se pudo cotejar visualmente el PDF remoto; requiere revisión documental antes del uso oficial. Ver `data/NOTAS_TABLA.md`. Las columnas son `code,variant,slope,A,B,C,D,page`, pendientes `all`, `lt3`, `ge3`. La frontera 3% se asigna a `ge3` incluso para filas cuyo original dice `>3`; decisión explícita para evitar hueco. Los códigos de 3 cifras se multiplican por 100. Las clases 242/243 no tienen regla genérica en la tabla consultada; el modo estricto las deja sin dato. Puede escoger una variante o aportar tabla propia. Ejemplo: `{"21100":"cereal_R","23100":"prados","32400":"transicion"}`. La pendiente <3% del mismo cereal se incluye automáticamente. En política «primera fila», para 21100 se usa cereal R (pendientes altas) o cereal (bajas); no se inventa una descripción de cobertura. `min` y `max` son escenarios explícitos, no valores oficiales nuevos. Para un CLC moderno, seleccionar con cuidado las correspondencias. QA: 0 coincidencia; 1 ambigüedad decidida; 2 correspondencia/normalización; 3 no se obtuvo regla única; 4 entrada inválida; 5 suelo dual resuelto. Las banderas no son un índice estadístico de precisión.

**Humedad y conversión:** con las fórmulas exactas de MODIPÉ 2.0:

- P0 = 5080/NC − 50,8; NC = 5080/(P0 + 50,8).
- P0(I) = (10/4,2) P0(II) ≈ 2,380952381 P0(II).
- P0(III) = (10/23) P0(II) ≈ 0,434782609 P0(II).

El SNCZI en su capítulo 3 usa la conversión aproximada NC=5000/(P0+50), seleccionable. Los coeficientes lineales `a1,b1,a3,b3` se pueden editar. No se han localizado y confirmado unas rectas distintas en la guía SNCZI; el valor por defecto es **la transformación exacta del manual**, no los valores de Hawkins que se discutieron inicialmente. Si se dispone de las rectas específicas, introducirlas sin modificar código. El factor β opcional se aplica **una única vez** en el proceso 02 sobre P0(II); no lo confunda con la humedad antecedente ni aplique ambos dos veces. Si usa una banda ya corregida en 03/04, seleccione J=II para no repetir la transformación.

**Catálogos:** CSV con `product,native_m,source`; las rutas relativas se resuelven desde la carpeta del CSV. Puede usar `WCS:https://servicios.idee.es/wcs-inspire/mdt?coverage=IDENTIFICADOR_REAL&version=2.0.1` (copiar identificador real del proceso 07), no escribir un identificador ficticio. URLs COG deben permitir solicitudes por rangos. El porcentaje de cobertura es muestreado sobre el tamaño de píxel seleccionado, no una inspección exhaustiva de todas las celdas nativas. La resolución se toma de la fuente si el CRS es métrico o del valor aportado en el CSV. Sin datos no se da cobertura ficticia.

## 6. Formulación y límites

Ver `METODOLOGIA.md` para ecuaciones, unidades y diferencias entre original y extensión. El modo clásico reproduce las dos ramas de MODIPÉ; el algoritmo D8 no es una extensión validada en campo. La descarga nacional de capas por rectángulo aún depende de la disponibilidad de WCS, WFS, COG y catálogos suministrados. El límite de 5 millones de celdas por cálculo protege la memoria de QGIS: a 0,5 m equivale a 1,25 km². No se simulan tiempos, Manning, Saint-Venant, sedimentación ni estabilidad de obras. Las mediciones lineales se estiman con superficie/separación, no con replanteo y trazado sobre curvas de nivel. No se han incorporado las tarifas oficiales ni BC3 automático; se ofrecen plantillas de importación y exportación CSV/JSON.

## 7. Validación y continuación

`tests/validation.txt` registra **23 pruebas unitarias aprobadas** del motor independiente, incluida la reproducción de Albox 1989, ambas ramas originales, invariancia NC↔P0, balances de masa y cálculos de presupuesto. Se comprobó la sintaxis de todos los archivos Python. QGIS/GDAL Python no están disponibles en el entorno utilizado; no se ha ejecutado la interfaz ni las llamadas WCS/WFS/COG en vivo. En QGIS, con el plugin activado, abrir la consola de Python y ejecutar:

```python
from modipe_sig.tests.qgis_smoke import run
run()
```

La prueba de integración genera una carpeta temporal con las salidas locales. Si falla, conservar el mensaje completo de QGIS y la versión exacta de QGIS/GDAL. Antes de usar en proyectos reales, contrastar con el ejecutable de MODIPÉ 2.0, las tablas originales y ensayos de campo; revisar especialmente la dependencia de escala y la reinfiltración. El instalador original no se ha ejecutado ni modificado; el Excel y el vídeo facilitados quedan por contrastar. `AGENTS.md` contiene instrucciones para continuar el desarrollo en Codex.

## Actualización del complemento (0.1.1)

El panel y el menú HidroMODIPÉ incluyen **Actualizar versión…**. Permite consultar la última publicación de `jmdiez2026/HidroMODIPE`, abrir sus publicaciones en el navegador o elegir un ZIP local. El repositorio es el destino previsto; su existencia y publicación deberán confirmarse. Si es privado, la consulta y descarga automática requieren GitHub CLI instalado y autenticado (`gh auth login`), con permiso de lectura, o bien descargar el ZIP desde el navegador autenticado. No se guardan tokens ni contraseñas en el plugin.

Para publicar una actualización, incrementar `metadata.txt` a X.Y.Z, crear una etiqueta `vX.Y.Z` y adjuntar a la publicación el archivo `HidroMODIPE_X_Y_Z.zip` con carpeta raíz `modipe_sig/`. No utilizar el ZIP automático de código fuente de GitHub. El botón comprueba la versión y estructura del paquete, solicita autorización y delega la instalación en el gestor de QGIS. No descarga código de ramas ni realiza actualizaciones silenciosas. La comprobación de estructura e integridad ZIP no autentica por sí sola el contenido; instalar únicamente versiones de confianza. El método interno de instalación de QGIS todavía necesita prueba real en QGIS; si falla, se puede instalar el ZIP manualmente.
