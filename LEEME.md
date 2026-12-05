# Base sintética de ventas farmacéuticas | 2010–2026

## Alcance y procedencia
Fuente de diseño: notebook entregado por el usuario `EDA_Farmaceutica_Medicamentos_2010_2025 (2).ipynb`, sección 2. Se conservan los 26 nombres de medicamentos, 9 categorías, 5 zonas, 3 canales, precios base de catálogo, y nombres de variables compatibles con el EDA. Esta es una **regeneración ampliada**, no una copia exacta de las 60,000 líneas originales: el generador cambia el tamaño, el periodo y la lógica de demanda para cumplir las nuevas condiciones. Semilla 42; no hay datos de personas ni ventas reales.

- 1,000,000 de líneas únicas (una fila = una venta de un medicamento, con una o más unidades; no equivale necesariamente a un ticket mult-producto).
- 51 variables, 200 meses completos, del 2010-01-01 al 2026-08-31; 6,087 días con ventas.
- 30 sucursales ficticias de 24 estados en las 5 zonas comerciales; coordenadas aproximadas para visualización, no domicilios reales. Canales hospital y comercio electrónico se asignan a una sucursal de origen comercial.
- 2,676,648 unidades. Antigripales: categoría líder en unidades; 3.84 veces el volumen mensual en frío frente al resto del año. Diabetes: 811.64 unidades/mes en frío y 811.34 fuera de temporada (CV mensual 4.97%). El precio y los ingresos nominales de diabetes suben con inflación, aunque sus unidades se mantienen estables.
- Inflación variable por año **simulada**, no tasas oficiales del INPC. Índice enero 2010 = 100; agosto 2026 = 206.17. Se incluye escenario futuro hasta febrero 2027, explícitamente etiquetado. Sin pretensión de representar la inflación observada.
- Crecimiento de volumen gradual para productos no diabéticos, patrones estacionales, diferencias regionales, adopción del comercio electrónico, descuentos y variación en precios y costos. Todos son supuestos de simulación.
- Los ingresos son ventas netas nominales; la utilidad es margen bruto comercial (no utilidad neta). No se modelan inventario, faltantes, devoluciones, gastos operativos ni impuestos por separado; las ventas son un proxy de demanda observada.

## Archivos
| Archivo | Registros | Granularidad / uso |
|---|---:|---|
| ventas_medicamentos_2010_2026.csv | 1,000,000 | Una línea de venta; tabla plana principal para las primeras cinco páginas. |
| muestra_1000_ventas.csv | 1,000 | Primeras 1,000 filas de la tabla principal para revisar formato (no muestra aleatoria). |
| catalogo_medicamentos.csv | 26 | Una fila por medicamento. |
| catalogo_sucursales.csv | 30 | Una fila por sucursal; ciudad, estado, zona y coordenadas. |
| calendario.csv | 6,268 | Una fila por día desde enero 2010 hasta febrero 2027. |
| dimension_mes.csv | 206 | Una fila por mes histórico o futuro. |
| dimension_zona.csv | 5 | Una fila por zona. |
| inflacion_simulada.csv | 206 | Tasa e índice mensual; histórico simulado y supuestos futuros. |
| serie_mensual_producto_zona.csv | 26,000 | Mes × medicamento × zona; histórico, lags, medias móviles, etiquetas y división temporal. |
| serie_mensual_producto_sucursal.csv | 156,000 | Mes × medicamento × sucursal; incluye combinaciones con cero ventas. |
| pronosticos_sep2026_feb2027.csv | 780 | Pronóstico de 6 meses × 26 productos × 5 zonas. |
| validacion_pronosticos.csv | 1,560 | Observaciones y pronósticos de dos modelos en periodo de validación. |
| metricas_modelos.csv | 2 | MAE, RMSE, WAPE y modelo seleccionado. |
| control_estacionalidad.csv | 9 | Compara promedio mensual frío y resto del año por categoría. |
| control_unidades_categoria.csv | 9 | Unidades totales por categoría. |
| diccionario_datos.csv | 187 | Tipos, definiciones y agregaciones recomendadas, por tabla. |
| resumen_validacion.json | — | Controles y resumen de resultados. |
| generar_datos.py / crear_documentacion.py | — | Código reproducible (Python: pandas, numpy, scikit-learn). Ejecutar en ese orden. |

## Importación en Power BI
Descomprime el ZIP. Importa el CSV principal con **Obtener datos > Texto/CSV**, UTF-8 (65001), delimitador coma; los valores decimales usan punto. En Power Query, usa configuración regional Inglés (Estados Unidos) para números si tu configuración interpreta el punto como separador de miles, y convierte `fecha` / `periodo` a fecha. Formatea MXN a dos decimales. Mantén las claves de producto y sucursal como texto. No sumes precios unitarios, índices de precios ni porcentajes. `descuento` e `inflacion_anual_supuesta` son fracciones; `margen_bruto_pct` y `wape_pct` están en escala 0 a 100.

Para empezar rápido, la tabla plana contiene todas las variables descriptivas y basta para páginas 1–5. Para modelo estrella, usa relaciones 1:* unidireccionales desde dimensiones hacia hechos (evita relaciones hecho-a-hecho y evita sumar una tabla agregada junto con la transaccional):

- `catalogo_medicamentos[id_producto]` → `ventas[id_producto]`, `serie_mensual_producto_zona[id_producto]`, `serie_mensual_producto_sucursal[id_producto]`, `pronosticos[id_producto]`.
- `catalogo_sucursales[id_sucursal]` → `ventas[id_sucursal]`, `serie_mensual_producto_sucursal[id_sucursal]`.
- `dimension_zona[zona]` → `catalogo_sucursales[zona]`, `serie_mensual_producto_zona[zona]`, `pronosticos[zona]`.
- `dimension_mes[periodo]` → `calendario[periodo]`, `serie_mensual_producto_zona[periodo]`, `serie_mensual_producto_sucursal[periodo]`, `pronosticos[periodo]`, `inflacion_simulada[periodo]`.
- `calendario[fecha]` → `ventas[fecha]`.

Usa dimensión de mes para comparar históricos y pronósticos; esta dimensión tiene los meses futuros. Usa los filtros de dimensiones cuando quieras que afecten varias tablas. Pronóstico no tiene granularidad de sucursal; no aplicarle filtros de sucursal como si existieran predicciones por tienda. No compares el total anual 2026 (enero–agosto) con años completos; usa YTD equivalente. Ordena nombre de mes por número de mes. En mapas, usa latitud/longitud sin resumir. Para Excel, la tabla principal está por debajo del límite de filas, pero es ancha; se recomienda Power BI o Python, no abrir el CSV completo en una hoja de cálculo si la memoria es limitada.

### Medidas DAX sugeridas (renombra la tabla de ventas a Ventas)
```
Ingresos = SUM(Ventas[ingresos_mxn])
Unidades = SUM(Ventas[unidades])
Transacciones = DISTINCTCOUNT(Ventas[id_venta])
Costo total = SUM(Ventas[costo_total_mxn])
Utilidad bruta = [Ingresos] - [Costo total]
Margen bruto = DIVIDE([Utilidad bruta], [Ingresos])
Precio neto medio = DIVIDE([Ingresos], [Unidades])
Venta media por linea = DIVIDE([Ingresos], [Transacciones])
Ingresos reales = SUM(Ventas[ingresos_reales_2010_mxn])
Descuento efectivo = DIVIDE(SUM(Ventas[descuento_mxn]), SUM(Ventas[importe_bruto_mxn]))
```
Aplica formato porcentaje a las medidas DAX Margen bruto y Descuento efectivo. Las columnas de importes son aditivas, pero las columnas de precios y porcentajes no.

## Seis páginas recomendadas
1. **Resumen general:** ingresos, unidades, líneas de venta, costo, utilidad, margen y precio medio; principales categorías y zonas.
2. **Análisis temporal:** ingresos nominales vs reales; ventas y unidades por mes; variación interanual y YTD; mapa de calor año × mes; estacionalidad fría y no fría.
3. **Análisis geográfico:** mapa de 30 sucursales ficticias; ranking de zonas, estados y sucursales; margen y participación geográfica.
4. **Medicamentos:** 26 productos, categorías y subcategorías, unidades vs ingresos, evolución del precio y margen, comparación diabetes frente a antigripales y matriz categoría × mes.
5. **Detalle:** tabla de ventas, filtros de fecha, sucursal, zona, categoría, producto, canal y promoción; drillthrough desde cada visual.
6. **Predicciones:** unidades históricas agregadas por zona y medicamento, estimaciones sep 2026–feb 2027, ingreso estimado y métricas de validación; usar eje de dimensión de mes y segmentadores de producto/zona comunes.

## Modelado predictivo
Objetivo recomendado: `unidades` del mes t (panel producto-zona), con variables temporales y `unidades_lag_*`, `unidades_media_previa_*`, que usan exclusivamente meses anteriores a t. No usar ingresos, costo, transacciones o precio realizado del mismo mes t como predictores de unidades t: contienen información que no estaría disponible al pronosticar. No usar la etiqueta del mes siguiente como predictor. Los valores faltantes en lags/medias al comienzo de cada serie son esperados; no reemplazarlos automáticamente por cero. `objetivo_unidades_mes_siguiente` queda vacío en agosto 2026; si se usa esta etiqueta, dividir por `periodo_objetivo_mes_siguiente` y `particion_objetivo_mes_siguiente`, no por la fecha del predictor, para evitar fuga temporal.

- Validación: septiembre 2025–agosto 2026, entrenamiento hasta agosto 2025. Pronóstico recursivo de los 12 meses sin incorporar ventas de validación en las características. Se comparan ingenuo estacional (lag 12) y HistGradientBoostingRegressor, seleccionando menor WAPE.
- Resultado: Gradient Boosting WAPE 15.43% frente a 18.84% de ingenuo estacional. MAE 18.88 unidades por producto-zona-mes frente a 23.06. Métricas de una sola ventana sobre datos sintéticos, no una garantía de desempeño real; si se requiere evaluación independiente adicional, usar múltiples cortes temporales o reservar un test adicional.
- Pronóstico final reentrenado con todo el histórico hasta agosto 2026. Horizonte sep 2026–feb 2027. Ingreso estimado = unidades pronosticadas × precio neto promedio ponderado de junio–agosto 2026 ajustado por inflación simulada hacia adelante. No son ventas observadas y no se añaden al archivo transaccional.
- `serie_mensual_producto_sucursal.csv` permite desarrollar modelos por tienda. El pronóstico de ejemplo incluido solo se construyó por producto-zona.

## Reproducibilidad y control de calidad
Ejecuta `python generar_datos.py` y después `python crear_documentacion.py` dentro del directorio de salida. El generador utiliza semilla 42. Es conveniente contar con varios GB de RAM y espacio en disco. Se validaron IDs únicos, ausencia de nulos en la tabla de ventas, fechas extremas, cantidades positivas, identidad de ingresos/costos/utilidad y reconciliación de las series agregadas. Los campos predictivos pueden tener nulos estructurales según disponibilidad de lags/etiquetas. Para modificar el supuesto de inflación, edita `rates` en el generador.
