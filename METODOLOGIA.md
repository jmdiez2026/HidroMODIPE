# Base científica y decisiones del prototipo

## A. MODIPÉ 2.0: reproducción de las ecuaciones

Fuentes primarias: Martínez de Azagra Paredes, *Guía para el programa informático MODIPÉ*, 2004, §3.7–3.9 (pp. 15–22), §3.10 y §3.13 (pp. 39–43); Martínez de Azagra, Mongil y del Río, *MODIPÉ. Estudio de casos y ejemplos*, 2009, especialmente formulario pp. 97–109, cuestión 10 y ejercicios 3–7; artículo *El modelo hidrológico MODIPÉ*, Montes 55, 1998 (en la bibliografía del manual figura 1999; no se resuelve aquí la discrepancia editorial). Se conserva la denominación de variables original. Las presentaciones suministradas corroboran los datos de entrada y la hipótesis de independencia. No se ha reutilizado código del instalador original.

Sea Q(P,t)=0 si P≤t, y (P−t)²/(P+4t) si P>t, con t=P0 en mm. Como 1 mm sobre 1 m² es 1 litro, los balances se hacen en litros. P0=0 implica Q=P, incluido el caso P=0 sin división por cero.

En cada humedad, sea PAC el umbral previo, P1 el del impluvio y PR el de recepción. Para la media ponderada original de números de curva se obtiene directamente en P0:

`Pm = (S1+S2)/(S1/(P1+c)+S2/(PR+c))−c`, c=50,8 (o 50 en la convención aproximada). No es la media aritmética de P0. Se aplica la humedad a cada complejo antes de ponderar.

- Rama [1], NI ≥ NR ⇔ P1 ≤ PR: `MAX = Q(P,Pm) (S1+S2)`.
- Rama [2], NI < NR ⇔ P1 > PR: `MAX = Q(P,P1) S1 + Q(P,PR) S2`.
- Alternativa experimental «separada»: usar la segunda expresión en ambos casos; no debe confundirse con MODIPÉ original.

`Es1_L = Q(P,P1) S1`; `Es2_L = max(MAX−CAPA,0)`.

`ANTES = P−Q(P,PAC)`; `PIMP = P−Q(P,P1)`; `DESP = P + (Es1_L−Es2_L)/S2`; `PROM = (S1 PIMP + S2 DESP)/(S1+S2)`.

`CAPAL = MAX`. `P2` se obtiene por bisección monótona de MAX=CAPA; si CAPA=0 se usa el extremo superior del intervalo con MAX=0. `NEQ = 100c/(P2+c)`. Para P1>PR, `CAPMIN(J)=Q(P1,PR) S2`; el CAPMIN de diseño es el máximo de las tres humedades. El formulario del estudio de casos p. 102 indica el máximo de J; se multiplica por S2 para expresar el volumen en litros y se reproduce el 0,5 L del ejercicio 7. La magnitud `almacenado_L = min(CAPA,MAX)` es retención atribuible al microembalse en el balance original, no un calado o volumen instantáneo medido. El criterio ecológico requiere valoración adicional: no se presupone que aumentar CAPA indefinidamente sea deseable.

Condiciones de humedad del manual: N(I)=4,2 N(II)/(10−0,058 N(II)); N(III)=23 N(II)/(10+0,13 N(II)). Al aplicar P0=c(100/N−1) se obtienen exactamente las rectas de pendientes 10/4,2 y 10/23. No hay necesidad de volver a NC para calcularlas. Se permiten rectas alternativas con ordenadas no negativas, declaradas por el usuario; la transformación media es identidad. Convenciones exacta y aproximada no se mezclan dentro de un cálculo.

La aproximación de aguaceros virtuales conserva Pm por mes; las frecuencias pueden ser fraccionarias. Caso I reparte Pm−Mm uniformemente entre Dm−1 días; caso II lo concentra en (Pm−Mm)/Mm días virtuales de Mm; caso III combina ambos con Pv2=(Mm+Pv1)/2, n1=(Dm−1−n2)/2 y n2=(Pm−Mm)/Mm. La condición J se estima según P5 y periodo vegetativo, indicado explícitamente por mes. Las hipótesis de vaciado, ausencia de intercepción/evaporación explícitas, aplicación del NC a microcuencas pequeñas y ausencia de escorrentía hipodérmica son las originales. No se afirma que P−Q sea una infiltración observada.

## B. SIG: álgebra de mapas y trazabilidad

P0(II) se obtiene de CLC, HSG y pendiente; se distingue la clase con y sin pendiente ≥3%. Los rásteres se proyectan/alinean a una única malla norte arriba en metros; se usa vecino más próximo para códigos y bilineal para elevación. Para evitar deformar una pendiente a alta resolución, aportar un ráster de pendiente ya obtenido del MDT nativo. El proceso 02 produce GeoTIFF multibanda y metadatos/QA; los productos temáticos de escala gruesa no adquieren mayor información al remuestrear. La tabla de la Guía SNCZI 2011, Anejo II, tabla 2, se ha transcrito en CSV con variantes y número de página; no son los números de curva de las tablas originales SCS. Las correspondencias inciertas están documentadas. 

La caracterización de polígonos incluye P0 medio, media de NC, P0 correspondiente al NC medio y escorrentía media celda a celda. La última evita la transformación de un promedio por una función no lineal. P0 equivalente del episodio, para E>0: `P0*=P+2E−sqrt(E(5P+4E))`. Si E=0 solo se sabe que P0*≥P; se informa P como cota inferior. El resultado depende del episodio y no es una propiedad universal del polígono. Los píxeles se asignan por centro; superficies pequeñas requieren una malla adecuada o geometría vectorial y una evaluación de incertidumbre. No se calcula la intersección exacta subpíxel.

## C. Extensión experimental espacial (sin tiempo)

Se propone una red de celdas D8 por máximo descenso dividido por distancia (incluidas las diagonales). Procesamiento por orden de cotas decrecientes. Opcionalmente, priority-flood crea una superficie de drenaje, y en planicies usa un padre con rango menor; por defecto no se rellena para no borrar obras. El proceso no calcula una relación cota-volumen de las depresiones. Una celda terminal de borde (incluidos huecos NoData de cuatro vecinos) es salida potencial; una terminal interior registra excedente sin salida. Debe delimitarse el dominio con todas las áreas aportantes; no existe aporte externo de contorno en 0.1.

Para celda i con superficie A (m²), lluvia P_i (mm), aporte entrante V_i (L), capacidad adicional C_i (L), y umbral t_i en mm:

`W_i = P_i A + V_i` (entrada total).

Opción de reinfiltración (por defecto, hipótesis experimental): `U_i = A Q(W_i/A,t_i)`; `F_i = W_i−U_i`. Se evalúa Q una sola vez sobre el total del episodio y no se reinicia una abstracción inicial al recibir cada vecino. No supone resolver la cinética de infiltración; representa una extensión de una función empírica de lluvia neta a aportes de escorrentía.

Alternativa conservadora sin reinfiltración de aportes: `U_i=A Q(P_i,t_i)+V_i`, `F_i=P_i A−A Q(P_i,t_i)`.

`Ccapt_i = min(C_i,U_i)`; `Vsal_i = U_i−Ccapt_i`. El flujo saliente se transfiere a la siguiente celda o se anota como salida/excedente. El agua capturada se considera disponibilidad potencial (podría infiltrarse después), no infiltración ya acaecida. El cierre global se evalúa como lluvia − infiltración − captura − salida − excedentes terminales; el residuo debe ser nulo a tolerancia numérica. El volumen capturado en CAPA es adicional a la retención del NC: si el P0 de entrada ya representa la capacidad artificial no debe sumarse de nuevo. El campo `generada_L` representa la escorrentía de lluvia local sin aportes, no la escorrentía real saliente. Los flujos internos no se suman como salida.

Esta propuesta cambia la hipótesis de independencia reconocida explícitamente en el manual, §3.8, p. 19. Tiene dependencia de la resolución (mayor número de oportunidades de reinfiltración); hace falta estudiar sensibilidad y calibración antes de usarla para diseño. No identifica impluvios automáticamente desde una red de receptores ni traza obras reales. Para microcuencas menores que el píxel, el módulo 09 permite utilizar geometría/áreas y balances clásicos en vez de falsear el microrrelieve.

## D. Economía de obras

Medición horizontal planimétrica. Puntual: número de plantas/unidades estimado por techo(A·densidad/10000); volumen = unidades × volumen de excavación por unidad. Lineal: L≈A/separación; V≈L×sección; no incorpora ajuste por pendiente, exclusiones, giros, anchuras o trazados reales. Tarifas importadas en CSV identificadas por código, unidad, importe y fuente. Una partida por parcela en esta versión; los precios de ejemplo son ficticios. El coste total usa PEM + gastos generales + beneficio industrial + IVA según porcentajes elegidos. El presupuesto no es un presupuesto oficial contractual. El CAPA hidrológico no equivale al volumen de desmonte.

## E. Referencias y control de fuentes

- MARM (2011), Guía Metodológica para el desarrollo del SNCZI: https://www.miteco.gob.es/es/agua/temas/gestion-de-los-riesgos-de-inundacion/snczi/guia-metodologica-determinacion-zonas-inundables.html ; cap. 3, p. 87 y Anejo II tabla 2 pp. 290–294.
- Ross et al. (2018), HYSOGs250m, DOI 10.3334/ORNLDAAC/1566; Scientific Data DOI 10.1038/sdata.2018.91.
- CLC2018, Copernicus: DOI 10.2909/960998c1-1870-4e82-8051-6485205ebbac (ráster).
- IGN/CNIG: https://centrodedescargas.cnig.es/CentroDescargas/modelos-digitales-elevaciones ; https://servicios.idee.es/wcs-inspire/mdt ; https://servicios.idee.es/wfs-inspire/ocupacion-suelo.
- GDAL WCS driver: https://gdal.org/en/stable/drivers/raster/wcs.html.

Atribución de datos cartográficos: aplicar la licencia y fórmula de reconocimiento de cada edición descargada. El complemento no redistribuye los rásteres nacionales originales ni la documentación que facilitó el usuario. Los datos de demo son sintéticos.
