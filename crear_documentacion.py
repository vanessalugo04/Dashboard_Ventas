from pathlib import Path
import pandas as pd
import json
B=Path(__file__).parent
# Additional dimensions for a single monthly date axis and shared geographic filter.
i=pd.read_csv(B/'inflacion_simulada.csv'); i['periodo']=pd.to_datetime(i.periodo); months=['Enero','Febrero','Marzo','Abril','Mayo','Junio','Julio','Agosto','Septiembre','Octubre','Noviembre','Diciembre']; m=i[['periodo','anio','mes']].copy(); m['mes_nombre_es']=m.mes.map(dict(enumerate(months,1))); m['trimestre']=(m.mes-1)//3+1; m['dias_mes']=m.periodo.dt.days_in_month; m['es_mes_frio']=m.mes.isin([11,12,1,2]).astype(int); m['tipo_periodo']=i.tipo_dato; m.to_csv(B/'dimension_mes.csv',index=False,encoding='utf-8-sig',date_format='%Y-%m-%d')
z=pd.DataFrame({'zona':['Norte','Centro','Occidente','Bajío','Sur-Sureste']}); z.to_csv(B/'dimension_zona.csv',index=False,encoding='utf-8-sig')
p=B/'serie_mensual_producto_zona.csv'; a=pd.read_csv(p,parse_dates=['periodo']); a['periodo_objetivo_mes_siguiente']=a.periodo+pd.offsets.MonthBegin(1); a['particion_objetivo_mes_siguiente']=a.periodo_objetivo_mes_siguiente.map(lambda x:'Entrenamiento' if x<pd.Timestamp('2025-09-01') else ('Validación temporal' if x<=pd.Timestamp('2026-08-01') else 'Futuro sin etiqueta')); a.to_csv(p,index=False,encoding='utf-8-sig',date_format='%Y-%m-%d',float_format='%.6f')
# Dictionary with a description, data type and aggregation for every main sales field and predictive fields.
D={
'id_venta':('Entero','Identificador único de línea de venta; cada fila es una venta de un producto, no un ticket de compra completo.','Conteo distinto'),
'fecha':('Fecha','Fecha exacta de la venta (ISO AAAA-MM-DD).','Filtro'),
'hora_venta':('Entero','Hora local simulada, 0 a 23.','Filtro'),
'anio':('Entero','Año calendario.','Filtro'), 'mes':('Entero','Número de mes (1 a 12).','Orden/filtro'), 'nombre_mes':('Texto','Nombre del mes en inglés, conservado del EDA original.','Filtro'), 'mes_nombre_es':('Texto','Nombre del mes en español; ordenar por mes.','Filtro'), 'periodo':('Fecha','Primer día del mes; clave de agrupación mensual.','Filtro'), 'trimestre':('Entero','Trimestre calendario (1 a 4).','Filtro'), 'dia_mes':('Entero','Día del mes.','Filtro'), 'dia_semana':('Texto','Nombre del día en español.','Filtro'), 'semana_anio_iso':('Entero','Semana ISO 8601; usar año ISO del calendario para análisis semanal.','Filtro'), 'anio_iso':('Entero','Año correspondiente a la semana ISO.','Filtro'), 'fin_semana':('Entero 0/1','1 para sábado o domingo.','Filtro'), 'temporada':('Texto','Meses fríos (noviembre a febrero) o resto del año.','Filtro'), 'es_mes_frio':('Entero 0/1','1 si el mes es noviembre, diciembre, enero o febrero.','Filtro'),
'id_producto':('Texto','Clave única del medicamento (MED001 a MED026).','Clave/filtro'), 'producto':('Texto','Nombre sintético del medicamento conservado del EDA.','Filtro'), 'categoria':('Texto','Una de las nueve categorías originales.','Filtro'), 'subcategoria':('Texto','Subclasificación; distingue diabetes, cardiovascular y tiroides dentro de crónicos.','Filtro'), 'presentacion':('Texto','Presentación comercial simulada.','Filtro'), 'es_cronico':('Entero 0/1','1 para categoría Medicamentos crónicos.','Filtro'), 'es_respiratorio':('Entero 0/1','1 para Antigripales, Tos y garganta y Descongestionantes.','Filtro'),
'id_sucursal':('Texto','Identificador único de sucursal ficticia (SUC001 a SUC030).','Clave/filtro'), 'sucursal':('Texto','Nombre de sucursal ficticia.','Filtro'), 'zona':('Texto','Zona comercial sintética (Norte, Centro, Occidente, Bajío, Sur-Sureste).','Filtro'), 'ciudad':('Texto','Ciudad de la sucursal simulada.','Filtro'), 'estado':('Texto','Entidad federativa mexicana.','Filtro'), 'pais':('Texto','México.','Filtro'), 'latitud':('Decimal','Coordenada geográfica aproximada de la ubicación simulada, no domicilio real.','No sumar'), 'longitud':('Decimal','Coordenada geográfica aproximada de la ubicación simulada, no domicilio real.','No sumar'), 'sucursal_ficticia':('Entero 0/1','1 identifica sucursal ficticia.','Filtro'), 'canal':('Texto','Farmacia, Hospital o Comercio electrónico; sucursal asignada como origen comercial.','Filtro'), 'metodo_pago':('Texto','Forma de pago simulada, condicionada al canal.','Filtro'),
'unidades':('Entero','Número de unidades comerciales vendidas; objetivo contemporáneo del modelo mensual.','SUM'), 'transacciones':('Entero','Conteo de líneas de venta en la agrupación.','SUM'), 'precio_base_2010_mxn':('Decimal MXN','Precio de referencia del catálogo en enero 2010.','No sumar'), 'costo_base_2010_mxn':('Decimal MXN','Costo de referencia sintético en enero 2010.','No sumar'), 'precio_unitario_mxn':('Decimal MXN','Precio de lista por unidad antes de descuento, nominal.','Promedio ponderado por unidades'), 'costo_unitario_mxn':('Decimal MXN','Costo de adquisición unitario simulado, nominal.','Promedio ponderado por unidades'), 'descuento':('Decimal 0–1','Tasa de descuento comercial; 0.10 equivale a 10%.','Promedio o ponderado, no sumar'), 'es_promocion':('Entero 0/1','1 si se aplicó descuento.','Filtro'), 'precio_final_mxn':('Decimal MXN','Precio unitario neto redondeado a centavos; precio de lista × (1 − descuento).','Promedio ponderado por unidades'), 'importe_bruto_mxn':('Decimal MXN','Unidades × precio de lista.','SUM'), 'descuento_mxn':('Decimal MXN','Importe bruto menos ingreso neto; contempla redondeo unitario.','SUM'), 'ingresos_mxn':('Decimal MXN','Venta neta nominal: unidades × precio final.','SUM'), 'costo_total_mxn':('Decimal MXN','Costo nominal: unidades × costo unitario.','SUM'), 'utilidad_bruta_mxn':('Decimal MXN','Ingresos netos menos costo total; no incluye gastos operativos ni impuestos separados.','SUM'), 'margen_bruto_pct':('Decimal 0–100','Utilidad bruta / ingresos × 100; 32 significa 32%.','Recalcular: SUM(utilidad)/SUM(ingresos) × 100'),
'inflacion_anual_supuesta':('Decimal 0–1','Tasa anual variable de inflación sintética; no corresponde a una serie oficial INPC.','No sumar'), 'inflacion_mensual_supuesta':('Decimal 0–1','Tasa mensual equivalente: (1 + tasa anual)^(1/12) − 1.','No sumar'), 'indice_precios_2010_01':('Decimal','Índice de precios simulado; enero 2010 = 100.','No sumar'), 'ingresos_reales_2010_mxn':('Decimal MXN constantes','Ingresos netos divididos entre (índice / 100), a precios de enero 2010.','SUM'), 'costo_real_2010_mxn':('Decimal MXN constantes','Costo total dividido entre (índice / 100).','SUM'), 'utilidad_real_2010_mxn':('Decimal MXN constantes','Utilidad bruta dividida entre (índice / 100).','SUM'), 'precio_neto_promedio_mxn':('Decimal MXN','Ingreso neto agregado / unidades. Nulo si no hay unidades.','Recalcular: SUM(ingresos)/SUM(unidades)'), 'dias_mes':('Entero','Número de días del mes.','No sumar'), 'tipo_dato':('Texto','Distingue histórico sintético, supuesto futuro o pronóstico.','Filtro'), 'tipo_periodo':('Texto','Identifica periodos históricos frente a futuros.','Filtro'),
'objetivo_unidades_mes_siguiente':('Entero o nulo','Unidades observadas de la misma combinación producto-zona el mes posterior; etiqueta supervisada. Nulo para agosto 2026. NO usar como predictor.','Objetivo, no predictor'), 'periodo_objetivo_mes_siguiente':('Fecha','Primer día del mes al cual corresponde la etiqueta siguiente.','Filtro'), 'particion_objetivo_mes_siguiente':('Texto','Separación temporal según fecha de la etiqueta siguiente; usar al entrenar con ese objetivo.','Filtro'), 'particion_temporal':('Texto','Entrenamiento hasta agosto 2025; validación septiembre 2025–agosto 2026, según mes contemporáneo.','Filtro'), 'mes_sin':('Decimal','Codificación cíclica seno del mes.','Predictor'), 'mes_cos':('Decimal','Codificación cíclica coseno del mes.','Predictor'),
'modelo':('Texto','Modelo de pronóstico evaluado o seleccionado.','Filtro'), 'unidades_pronosticadas':('Entero','Estimación del modelo para unidades futuras por producto, zona y mes.','SUM'), 'precio_neto_unitario_estimado_mxn':('Decimal MXN','Precio neto ponderado junio–agosto 2026 ajustado por inflación supuesta futura.','Ponderar por unidades pronosticadas'), 'ingresos_estimados_mxn':('Decimal MXN','Unidades pronosticadas × precio neto unitario estimado.','SUM'), 'fecha_corte_entrenamiento':('Fecha','Última fecha de ventas sintéticas conocida para entrenar el pronóstico.','Filtro'), 'unidades_observadas':('Entero','Unidades reales dentro de la simulación en periodo de validación.','SUM'), 'pred_ingenuo_estacional':('Decimal','Estimación de referencia usando unidades del mismo mes del año previo.','SUM'), 'pred_gradient_boosting':('Decimal','Estimación recursiva del Gradient Boosting sin usar observaciones del periodo de prueba.','SUM'), 'inicio_validacion':('Fecha','Primer mes de validación temporal.','Filtro'), 'fin_validacion':('Fecha','Último mes de validación temporal.','Filtro'), 'horizonte_meses':('Entero','Cantidad de meses del horizonte evaluado.','No sumar'), 'mae_unidades':('Decimal','Error absoluto medio por producto-zona-mes.','No sumar'), 'wape_pct':('Decimal 0–100','100 × suma de errores absolutos / suma de unidades observadas.','No sumar'), 'rmse_unidades':('Decimal','Raíz del error cuadrático medio por producto-zona-mes.','No sumar'), 'n_observaciones':('Entero','Cantidad de puntos de validación evaluados por modelo.','No sumar entre modelos'), 'seleccionado':('Entero 0/1','1 para el modelo con menor WAPE de validación.','Filtro'), 'unidades_promedio_mes_resto':('Decimal','Promedio mensual de unidades en meses fuera de temporada fría.','No sumar'), 'unidades_promedio_mes_frio':('Decimal','Promedio mensual de unidades en noviembre–febrero.','No sumar'), 'ratio_frio_resto':('Decimal','Promedio mensual frío dividido entre promedio mensual resto del año.','No sumar')}
for k in [1,2,3,6,12]: D[f'unidades_lag_{k}']=('Decimal o nulo',f'Unidades observadas de la misma combinación producto-zona hace {k} mes(es). Nulo si no hay historia.','Predictor, no sumar')
for k in [3,6,12]: D[f'unidades_media_previa_{k}']=('Decimal o nulo',f'Promedio de los {k} meses previos, excluyendo el mes objetivo actual. Nulo sin suficiente historia.','Predictor, no sumar')
files=['ventas_medicamentos_2010_2026.csv','catalogo_medicamentos.csv','catalogo_sucursales.csv','calendario.csv','dimension_mes.csv','dimension_zona.csv','inflacion_simulada.csv','serie_mensual_producto_zona.csv','serie_mensual_producto_sucursal.csv','pronosticos_sep2026_feb2027.csv','validacion_pronosticos.csv','metricas_modelos.csv','control_estacionalidad.csv','control_unidades_categoria.csv']
records=[]
for fn in files:
    # The main CSV may still be writing; use its identical 1,000-row sample for header extraction.
    source='muestra_1000_ventas.csv' if fn.startswith('ventas_medicamentos') else fn
    for col in pd.read_csv(B/source,nrows=0).columns:
        assert col in D,(fn,col)
        tipo,description,agregacion=D[col]; records.append({'archivo':fn,'campo':col,'tipo':tipo,'descripcion':description,'agregacion_recomendada':agregacion})
pd.DataFrame(records).to_csv(B/'diccionario_datos.csv',index=False,encoding='utf-8-sig')
s=json.loads((B/'resumen_validacion.json').read_text()); readme=f'''# Base sintética de ventas farmacéuticas | 2010–2026

## Alcance y procedencia
Fuente de diseño: notebook entregado por el usuario `EDA_Farmaceutica_Medicamentos_2010_2025 (2).ipynb`, sección 2. Se conservan los 26 nombres de medicamentos, 9 categorías, 5 zonas, 3 canales, precios base de catálogo, y nombres de variables compatibles con el EDA. Esta es una **regeneración ampliada**, no una copia exacta de las 60,000 líneas originales: el generador cambia el tamaño, el periodo y la lógica de demanda para cumplir las nuevas condiciones. Semilla 42; no hay datos de personas ni ventas reales.

- 1,000,000 de líneas únicas (una fila = una venta de un medicamento, con una o más unidades; no equivale necesariamente a un ticket mult-producto).
- 51 variables, 200 meses completos, del 2010-01-01 al 2026-08-31; {s['dias_con_ventas']:,} días con ventas.
- 30 sucursales ficticias de 24 estados en las 5 zonas comerciales; coordenadas aproximadas para visualización, no domicilios reales. Canales hospital y comercio electrónico se asignan a una sucursal de origen comercial.
- 2,676,648 unidades. Antigripales: categoría líder en unidades; 3.84 veces el volumen mensual en frío frente al resto del año. Diabetes: 811.64 unidades/mes en frío y 811.34 fuera de temporada (CV mensual 4.97%). El precio y los ingresos nominales de diabetes suben con inflación, aunque sus unidades se mantienen estables.
- Inflación variable por año **simulada**, no tasas oficiales del INPC. Índice enero 2010 = 100; agosto 2026 = {s['inflacion_indice_agosto2026']:.2f}. Se incluye escenario futuro hasta febrero 2027, explícitamente etiquetado. Sin pretensión de representar la inflación observada.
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
| diccionario_datos.csv | {len(records)} | Tipos, definiciones y agregaciones recomendadas, por tabla. |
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
- Resultado: Gradient Boosting WAPE {s['wape_pct']:.2f}% frente a 18.84% de ingenuo estacional. MAE 18.88 unidades por producto-zona-mes frente a 23.06. Métricas de una sola ventana sobre datos sintéticos, no una garantía de desempeño real; si se requiere evaluación independiente adicional, usar múltiples cortes temporales o reservar un test adicional.
- Pronóstico final reentrenado con todo el histórico hasta agosto 2026. Horizonte sep 2026–feb 2027. Ingreso estimado = unidades pronosticadas × precio neto promedio ponderado de junio–agosto 2026 ajustado por inflación simulada hacia adelante. No son ventas observadas y no se añaden al archivo transaccional.
- `serie_mensual_producto_sucursal.csv` permite desarrollar modelos por tienda. El pronóstico de ejemplo incluido solo se construyó por producto-zona.

## Reproducibilidad y control de calidad
Ejecuta `python generar_datos.py` y después `python crear_documentacion.py` dentro del directorio de salida. El generador utiliza semilla 42. Es conveniente contar con varios GB de RAM y espacio en disco. Se validaron IDs únicos, ausencia de nulos en la tabla de ventas, fechas extremas, cantidades positivas, identidad de ingresos/costos/utilidad y reconciliación de las series agregadas. Los campos predictivos pueden tener nulos estructurales según disponibilidad de lags/etiquetas. Para modificar el supuesto de inflación, edita `rates` en el generador.
'''
# Compute calendar length instead of relying on a handwritten count.
readme=readme.replace('6,268 | Una fila por día',f'{len(pd.read_csv(B/"calendario.csv")):,} | Una fila por día')
(B/'LEEME.md').write_text(readme,encoding='utf-8')
print('Dictionary:',len(records),'entries; calendar',len(pd.read_csv(B/'calendario.csv')))
