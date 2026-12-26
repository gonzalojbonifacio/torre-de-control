# Torre de Control

Analicé **10.324 entregas reales** de medicamentos a 43 países para ver dónde se va la plata, y armé un simulador para probar qué conviene cambiar.

## ▶ [Abrir el tablero](https://gonzalojbonifacio.github.io/torre-de-control/)

Se abre en el navegador, también en el celular. No hay que instalar nada.

[![Tocá la imagen para abrir el tablero](imagenes/web_panorama.jpg)](https://gonzalojbonifacio.github.io/torre-de-control/)

## Qué hice

1. **Limpié los datos.** Había fletes sin importe, fechas que faltaban y proveedores con el nombre escrito de varias formas.
2. **Busqué dónde se pierde plata** en fletes, proveedores y stock.
3. **Armé un simulador.** Movés las perillas y ves cuánto se ahorra.
4. **Lo preparé para cualquier empresa.** Se carga un Excel y todo el tablero se rehace.

## Qué encontré

| | |
|---|---|
| **16 veces más caro** | sale el kilo en un envío aéreo chico que en uno grande |
| **34 %** | del stock de seguridad existe solo porque los plazos de entrega varían |
| **87 %** | de las compras directas figura entregado justo el día prometido. Es demasiado bueno: la fecha seguramente se corrigió en el camino |
| **USD 8,1 M** | se podrían haber ahorrado en 9 años juntando envíos, usando más barco y comparando precios. Es una estimación |

## Para probar

- [El simulador](https://gonzalojbonifacio.github.io/torre-de-control/#simulador): mové los días de espera y mirá cómo cambia el ahorro.
- [Tu empresa](https://gonzalojbonifacio.github.io/torre-de-control/#empresa): cargá la [planilla de Excel](https://github.com/gonzalojbonifacio/torre-de-control/raw/main/excel/plantilla_empresa.xlsx). Ya trae un ejemplo.
- [El archivo de Power BI](https://github.com/gonzalojbonifacio/torre-de-control/raw/main/powerbi/TorreDeControl.pbix): se abre con Power BI Desktop y ya tiene los datos adentro.

![Simulador en Power BI](imagenes/powerbi_simulador.jpg)

**Herramientas:** Power BI, Excel, Python y JavaScript.

---

<details>
<summary><b>Cómo se calcula</b></summary>

- **Envío:** todo lo que un proveedor manda a un destino, por el mismo transporte, el mismo día.
- **Costo por kilo:** la mediana de cada tramo de peso, para que un envío raro no mueva el resultado. Las 16 veces comparan envíos aéreos de menos de 50 kg con los de más de 20.000 kg.
- **Juntar envíos:** se suman los pesos y se paga la tarifa del nuevo peso. Se resta lo que cuesta tener la mercadería esperando.
- **Pasar a barco:** solo destinos con costa y pesos que ya se mandaron por mar. Se resta el costo de los días extra.
- **Mejor precio:** mismo producto y mismo trimestre, entre proveedores con 10 % o más de lo comprado.
- **Stock de seguridad:** z × √(plazo × σ² de la demanda + demanda² × σ² del plazo).
- **Punto de pedido:** demanda diaria × plazo + stock de seguridad.
- **Lote:** cantidad económica de pedido (EOQ).

Los USD 8,1 M salen de juntar envíos hasta 21 días, pasar a barco la mitad de lo que puede ir por mar y comprar la mitad de las veces al más barato. Se cuenta solo el 70 %, porque en la práctica nunca se logra todo.

</details>

<details>
<summary><b>Supuestos y límites</b></summary>

Estos valores no están en los datos. Se cambian con las perillas:

| Supuesto | Valor |
|---|---|
| Costo anual de tener la plata parada | 20 % |
| Costo de hacer un pedido | USD 500 |
| Días extra del barco | 30 |
| Pedidos que se quieren cumplir con stock | 95 % |
| Parte del ahorro que se logra en la práctica | 70 % |

- Los datos no traen el stock real. El del tablero es el que haría falta según la demanda y los plazos.
- No figura la cantidad pedida originalmente. Se puede medir si llegó a tiempo, no si llegó completo.
- El plazo va del pedido a la entrega, así que incluye esperas que el cliente pudo haber pedido.
- Un precio más alto a veces paga rapidez. Antes de cambiar de proveedor hay que mirar los dos.
- El ahorro es una estimación sobre lo que ya pasó, no una promesa.

</details>

<details>
<summary><b>Cargar otra empresa en Power BI</b></summary>

En **Transformar datos > Editar parámetros**, poné en `Carpeta` la ruta de este proyecto y en `Archivo`, `excel\plantilla_empresa.xlsx`. Después tocá **Actualizar**.

</details>

<details>
<summary><b>Rehacer todo desde los datos originales</b></summary>

```
pip install -r requirements.txt
python codigo/limpiar.py     # limpia los datos originales
python codigo/exportar.py    # arma los datos de la página
python codigo/planilla.py    # arma la planilla de Excel
python codigo/informe.py     # arma el proyecto de Power BI
```

Las cuentas están en `codigo/calculo.py`. La página y Power BI se comparan contra ese archivo:

```
python pruebas/probar.py            # la página: 677 controles
.\pruebas\comparar_powerbi.ps1      # con Power BI abierto: 92 controles
```

</details>

**Datos:** SCMS Delivery History, publicado por USAID. El portal original ya no está en línea, así que usé una [copia pública](https://github.com/piyushlambat14/SCMS-Delivery-History-EDA). Mapa de [Natural Earth](https://www.naturalearthdata.com/). Gráficos con [Apache ECharts](https://echarts.apache.org/), licencia Apache 2.0.

Hecho por [Gonzalo Bonifacio](https://www.linkedin.com/in/gonzalobonifacio), estudiante de Ingeniería Industrial en UADE.
