# Verificación de HidroMODIPÉ 0.1.2

14 de diciembre de 2026 · QGIS Desktop 3.44.15 (Windows), Python 3.12.15, NumPy 2.4.6 y GDAL 3.13.3.

La revisión parte del ZIP 0.1.1 con SHA-256 7e9ae0d4068a7f62e84982d41fb4137c24544828a48174394739543a9f1093a5. Se reprodujo el error de argumentos de QgsProcessingAlgorithm.run en los procesos 01 y 07. Los diez algoritmos afectados delegan ahora el cálculo en un método privado y conservan la entrada nativa de QGIS. Se añadió initProcessing, se actualizó el controlador de memoria vectorial de GDAL y se comprueba si el instalador devuelve un fallo. El motor hidrológico y los datos de ejemplo se conservan.

## Resultados

- Se verificaron los 38 archivos del ZIP, su integridad CRC, la estructura de instalación modipe_sig y la versión de metadata.txt. La compilación y las 33 pruebas unitarias pasaron en una extracción independiente.
- El gestor de QGIS completó tanto una instalación limpia como la actualización de 0.1.1 a 0.1.2 en perfiles aislados. En ambas pruebas se comprobó la identidad de todos los archivos instalados. Se abrió el panel, se cargaron seis capas y se crearon los diez formularios. También se inició el proveedor sin interfaz.
- En el proceso 01 se obtuvo PROM de 50,0 mm en el caso del manual, 89,8 mm en la serie y 562,9 mm para Albox 1989, con redondeo a una décima.
- El proceso 02 reprodujo las 6.400 celdas del P0 de referencia. Se comprobaron los tres estados de humedad y las bandas de NC. Con los polígonos de prueba reproyectados se obtuvieron 1.195 celdas válidas.
- El proceso 03 reprodujo el balance de 8.000.000 L de lluvia con un residuo de 5,24 × 10⁻¹⁰ L. Se compararon además las sumas por bandas de infiltración, captura, salidas y excedentes.
- Los procesos 04 y 09 caracterizaron cuatro zonas y simularon dos microcuencas. El proceso 06 reprodujo el presupuesto sintético de 33.600 € con tarifas ficticias.
- Los procesos 05, 08 y 10 comprobaron la cobertura de los dos MDT de ejemplo y la reconstrucción exacta del MDT de 5 m desde dos recortes.
- El proceso 07 detectó 17 coberturas en el WCS del IGN con la consulta de detalle desactivada.

## Repetición y límites

Desde la raíz del repositorio se puede ejecutar python -m unittest discover -s modipe_sig/tests -v. Para repetir los nueve procesos locales en QGIS, seguir el apartado 7 de la guía. Para el proceso 07, consultar el servidor predeterminado con la versión WCS 2.0.1 y sin pedir el detalle de cada cobertura. El catálogo puede variar.

Es una verificación funcional con datos de demostración. Quedan fuera la validación de campo, el cotejo íntegro de la tabla SNCZI, los servicios WFS y COG remotos, la descarga completa de coberturas WCS y otras versiones de QGIS.

SHA-256 de HidroMODIPE_0_1_2.zip — f3916d31b2eba9601d91a67a91e2ea729a35940b2cfa23340828f3ed20087624
