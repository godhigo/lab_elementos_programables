# Examen práctico 02 — UART, PWM, ADC y Dual-Core

- Yohualli Ollin Luna Reyes — 189670
- Diego Navarro Sanchez — 202497
- Plataforma: Raspberry Pi Pico 2 W (RP2350), MicroPython.
- Especificación: [DOCX completo](../Examen_Practico_02_UART_PWM_ADC_DualCore_v2.docx).

## Investigación y decisiones

Se inspeccionó recursivamente este repositorio y se leyó el XML completo del DOCX, incluidas tablas, encabezado, pie, rúbrica y checklist. No se incorporaron proyectos de otras materias ni se modificaron prácticas anteriores.

| Antecedente | Qué se adapta | Qué se corrige o descarta |
|---|---|---|
| Sesión 03, `01_button_read.py`, `02_button_debounce.py`, semáforo | GP16 con PULL_UP, pulsación activa baja, antirrebote | Esperas bloqueantes y secuencia de semáforo |
| Sesión 04, `button_irq_counter.py`, `reaction_game.py`, `timer_signal.py` | Detección de pulsación y `ticks_diff` | Se elige sondeo temporal equivalente, permitido por el examen; sin prints ni locks en IRQ |
| Sesión 06, `main.py` | PWM a 1 kHz, escala 65535 | Pines de motor, puente H, rampas y saturación silenciosa; el examen exige rechazar rangos inválidos |
| Sesión 07, `main.py` y README | ADC GP26, `read_u16`, porcentaje, LEDs GP13/GP15 | Umbrales y filtro no son necesarios para este protocolo |
| Sesión 08, `main_dualcore_physical.py` | `_thread.start_new_thread`, lock, contador independiente | Core 1 ahora adquiere ADC; solo Core 0 controla salidas |
| Sesión 08, `main_wokwi.py` | Muestreo periódico y porcentaje | El simulador no prueba hardware físico ni dual-core |
| Sesión 09, `main.py`, `practice.py`, `example.py` | UART0 GP0/GP1 a 9600, tramas por línea, ACK/ERR | Otro protocolo, loopback y errores como `led1` duplicado, `led2` ausente y `output_value` inconsistente |
| `examen-01/micropython/main.py` | Confirma antecedentes GP13/GP15 y botón GP16 | No se reutiliza su máquina de estados de acceso |

Las fotos [sesión 07](../Sesion_07_ADC_Signal_Conditioning/evidence/normal.jpg) y [sesión 08](../Sesion_08_DualCore_Multitarea/evidence/hardware.png), inspeccionadas visualmente, muestran Pico 2 W, potenciómetro, LEDs, resistencias, jumpers y protoboard; la segunda también muestra un pulsador. El ADC no requiere asumir una LDR. Se propone reutilizar **ese potenciómetro documentado**; su valor nominal, disponibilidad actual y continuidad de conexiones todavía deben verificarse. Si ya no está disponible, queda pendiente seleccionar una fuente analógica aprobada por el docente; el código sigue preparado para GP26.

Un adaptador USB–UART de lógica **3.3 V** no está documentado como disponible. La comunicación USB permite trabajar con el material mínimo del DOCX; UART0 real también está implementado para demostrar TX/RX físico si se dispone de adaptador u otra placa. Confirmar con el docente si exige ese enlace físico además del USB.

## Componentes y circuito

Material documentado reutilizable: Pico 2 W, cable USB de datos, dos de los LEDs anteriores, dos resistencias, botón, potenciómetro, jumpers y protoboard. Verificar los valores de las resistencias antes de montar; para LEDs discretos puede usarse 330 Ω por LED si el material disponible lo permite. No se conecta el motor ni el L298N de la sesión 06.

| Elemento | GPIO | Pin físico Pico 2 W | Conexión |
|---|---|---|---|
| LED digital | GP13 | 17 | Resistencia en serie → ánodo; cátodo a GND |
| LED PWM | GP15 | 20 | Resistencia en serie → ánodo; cátodo a GND |
| Botón | GP16 | 21 | Contacto entre GP16 y GND; PULL_UP interno |
| Cursor del potenciómetro | GP26 / ADC0 | 31 | Terminal variable a ADC |
| Alimentación potenciómetro | 3V3(OUT) | 36 | Un extremo; el otro a AGND |
| Tierra analógica | AGND | 33 | Extremo restante del potenciómetro |
| Tierra digital | GND | 18, 23 u otro GND | Tierra de LEDs y botón |
| UART0 TX, opcional | GP0 | 1 | A RX del adaptador 3.3 V |
| UART0 RX, opcional | GP1 | 2 | A TX del adaptador 3.3 V |
| Tierra UART | GND | 3 | A GND del adaptador |

```text
PC ── USB de datos ── Pico 2 W (alimentación y serial USB)

GP13 (17) ── R1 ── ánodo LED digital ── cátodo ── GND
GP15 (20) ── R2 ── ánodo LED PWM     ── cátodo ── GND
GP16 (21) ── pulsador normalmente abierto ── GND
              PULL_UP interno a 3.3 V

3V3 OUT (36) ── extremo A [ POTENCIÓMETRO ] extremo B ── AGND (33)
                                  cursor ── GP26 (31)

Opcional: PC ── adaptador USB/UART 3.3 V
                       TX ── GP1 RX
                       RX ── GP0 TX
                      GND ── GND Pico
```

Conectar con alimentación retirada. Identificar el cursor del potenciómetro y los pares internos del pulsador con multímetro: en un botón de cuatro patas hay terminales permanentemente unidos. Usar lados que se unan **solo al presionar**. Los rieles de protoboard pueden estar partidos; comprobar continuidad. Las fotos previas no permiten certificar todo el cableado actual: contrastar pin por pin con esta tabla. Mantener GP26 entre 0 y 3.3 V; nunca conectarlo a VBUS/5 V. No alimentar desde el adaptador UART: el USB de la Pico ya alimenta el circuito. No usar un puerto RS-232.

## Arquitectura y protocolo

`main.py` es autónomo y no necesita instalar bibliotecas en la placa. Las constantes de pines están al principio para adaptar el montaje tras verificarlo.

Core 1 ejecuta `acquire_adc`: lectura real cada aproximadamente 100 ms, conversión entera `raw * 100 // 65535` y aumento de `sample_count`. El lock publica lectura, porcentaje y contador juntos. Se libera antes de dormir; el periodo es nominal, no un plazo de tiempo real estricto. No espera comandos.

Core 0 recibe caracteres USB con `select.poll(0)` y UART con `any()`/`read(1)`, arma líneas y ejecuta el parser. Tiene un límite de 32 caracteres por interfaz y vuelta, un buffer de línea de 64 caracteres y una pausa de 2 ms. Una línea incompleta no detiene el botón ni el ADC. CR, LF y CRLF terminan trama; las entradas no ASCII o demasiado largas se descartan hasta el terminador y producen `ERR,BAD_FORMAT`. Cada interfaz conserva su propio buffer. Enviar un comando y esperar respuesta antes del siguiente; no es un protocolo para tráfico ilimitado. Las escrituras seriales tienen duración finita dependiente del transporte y no se hacen dentro del lock; no se promete latencia de tiempo real bajo desconexiones o saturación.

Solo Core 0 controla GPIO/PWM y escribe por serial, por lo que dos núcleos no mezclan respuestas. Las respuestas salen por la interfaz que recibió el comando. El evento `EVENT,BTN,0` sale por ambas. El botón se sondea sin esperas de antirrebote: una transición estable por 30 ms genera un único evento al presionar; requiere liberar para otro evento. BTN informa el nivel físico actual: **0 presionado, 1 liberado**.

STATUS toma una instantánea protegida de ADC y contador; lee GPIO, duty PWM y botón reales. El porcentaje PWM se recupera del duty leído con redondeo. No mide corriente o luz: el brillo se verifica físicamente. ADC informa porcentaje entero 0–100; es una normalización de voltaje, no una unidad física del sensor. Al inicio, antes de la primera adquisición, puede responder `ERR,ADC_NOT_READY`; esperar 200 ms. Un fallo de adquisición informa `ERR,ADC_READ`, sin presentar una lectura vieja como válida. Un ADC desconectado puede flotar y variar: eso no constituye evidencia de sensor válido.

| Comando (mayúsculas) | Respuesta / efecto |
|---|---|
| `PING` | `PONG` |
| `LED,0` / `LED,1` | `ACK,LED,0` / `ACK,LED,1` |
| `PWM,n` | `ACK,PWM,n`, entero entre 0 y 100 |
| `STATUS` | `STATUS,LED=…,PWM=…,ADC=…,BTN=…,SAMPLES=…` |
| `ALL,0` / `ALL,1` | `ACK,ALL,0` / `ACK,ALL,1`; LED=0/1 y PWM=0/100 |
| `PWM,150` | `ERR,PWM_RANGE` |
| `LED,7` | `ERR,BAD_VALUE` |
| `PWM` | `ERR,BAD_FORMAT` |
| `HOLA` | `ERR,UNKNOWN_COMMAND` |

PWM usa `n * 65535 // 100`: 0→0, 25→16383, 50→32767, 100→65535. La truncación es menor que una unidad de duty. No se recorta `150` a `100`: se rechaza antes de tocar las salidas. Valores no enteros producen `ERR,BAD_VALUE`; argumentos ausentes o adicionales, `ERR,BAD_FORMAT`. Se ignora espacio exterior de la línea; usar el formato de la tabla sin espacios internos. ALL realiza las dos escrituras consecutivas en Core 0 antes del ACK, sin simultaneidad eléctrica garantizada.

No se añadió HELP: el bonus es opcional y la validación física de los requisitos obligatorios sigue pendiente.

## Instalación exacta

Instalar firmware MicroPython específico **RPI_PICO2_W**, no el de Pico W/RP2040, si la placa aún no lo tiene. Descargar el UF2 de [MicroPython para Pico 2 W](https://micropython.org/download/RPI_PICO2_W/), conectar con BOOTSEL presionado y copiar el UF2 a la unidad de arranque. Si ya funciona MicroPython no hace falta reflashear.

Desde la raíz de este repositorio, con `mpremote` instalado en el PC (por ejemplo `pipx install mpremote`), cerrar Thonny y cualquier monitor serial:

```bash
mpremote connect list
# Sustituir /dev/ttyACM0 por el puerto mostrado (COMx en Windows).
# Respaldar un main.py previo si existe; si no existe, omitir esta línea.
mpremote connect /dev/ttyACM0 fs cp :main.py /tmp/pico-main-anterior.py
mpremote connect /dev/ttyACM0 fs cp Examen_Practico_02/main.py :main.py
mpremote connect /dev/ttyACM0 reset
mpremote connect /dev/ttyACM0 repl
```

En el monitor enviar `PING` y Enter, después el resto de comandos. `repl` solo se usa como terminal mientras el programa corre; no escribir llamadas Python. Ctrl-] sale del monitor; Ctrl-C detiene el programa y apaga salidas tras detener Core 1. Para relanzar desde el prompt Python `>>>`, pulsar Ctrl-D. Si no arrancó tras `reset`, entrar al monitor y pulsar Ctrl-D una vez. Los reinicios corresponden a instalación/arranque, **no a la secuencia normal de demostración**. No ejecutar otra sesión mpremote durante esa demostración: puede interrumpir el programa.

Alternativa Thonny:

1. Seleccionar intérprete MicroPython para Raspberry Pi Pico y el puerto USB correcto.
2. Abrir `Examen_Practico_02/main.py` en el PC.
3. Guardar como → Raspberry Pi Pico → `main.py` en la raíz. Respaldar antes cualquier archivo del mismo nombre.
4. Pulsar Ejecutar/F5 una vez para arrancar. En la consola escribir comandos como `PING` y Enter mientras el programa está activo; no usar comillas ni `print()`.
5. Para comprobar arranque autónomo, desconectar/reconectar USB antes de comenzar la demostración y conectar la consola sin detener el programa. Si el IDE lo detiene al conectar, usar F5 para el arranque inicial. No pulsar Stop/F5 durante las pruebas normales.

Para UART físico: abrir el puerto **del adaptador** en un terminal a 9600, 8 bits, sin paridad, 1 stop, sin control de flujo y terminador LF o CRLF. TX del PC transmite a RX de Pico; TX de Pico responde a RX del PC. USB CDC es otro transporte y su velocidad configurada no determina el baudrate UART0. No colocar un jumper GP0–GP1 para esta demostración: un loopback no representa un host externo enviando comandos.

## Verificación automatizada y límites

Ejecutar en el PC, sin placa ni dependencias externas:

```bash
python -B -m unittest discover -s Examen_Practico_02/pruebas -v
python -B -c "import ast; from pathlib import Path; ast.parse(Path('Examen_Practico_02/main.py').read_text()); print('Sintaxis OK')"
```

Resultado de esta preparación: **7 pruebas aprobadas** y sintaxis CPython válida. Las pruebas importan el parser real sin ejecutar `run()` y usan un doble de las salidas. Cubren las cinco familias, ACK/ERR, formato STATUS delegado, ALL, recuperación sin cambios tras errores, los 101 porcentajes PWM, extremos y monotonía de duty, rango completo de conversión ADC y recepción fragmentada/CRLF/desbordamiento. Los números de STATUS del doble son datos sintéticos **solo de prueba**, nunca evidencia física. La sintaxis y estas pruebas no validan las APIs del firmware instalado, el código periférico en ejecución, los dos núcleos, los voltajes ni el montaje. No hay ADC simulado en el programa de la Pico.

Revisión estática: ADC solo en Core 1; salidas y serial solo en Core 0; todos los accesos compartidos protegidos; no se mantiene lock durante ADC, serial ni sleep; antirrebote usa `ticks_diff`; no hay espera de una línea completa. Ctrl-C solicita parada y espera la finalización del hilo antes de regresar al REPL. No volver a ejecutar creando un segundo hilo sin detener el anterior.

## Demostración: orden exacto de la sección 7

Mantener todo el equipo presente y **cámara encendida**, dentro de las mismas 2 horas. Después del paso 1 conservar la misma ejecución sin reiniciar entre pruebas. Registrar respuestas observadas y fotografía real; lo siguiente es una guía, no evidencia de ejecución física.

1. **Arranque desde cero:** iniciar main.py, esperar 200 ms, mostrar montaje y ausencia de excepciones. Registrar fecha/hora e integrantes.
2. **PING:** enviar `PING`; comprobar `PONG`.
3. **LED:** enviar `LED,1` y `LED,0`; mostrar encendido/apagado y sus ACK.
4. **PWM:** enviar `PWM,25`, `PWM,50`, `PWM,100`; mostrar ACK y aumento visible de brillo. Adicionalmente probar `PWM,0` para el límite inferior.
5. **ADC:** mover el potenciómetro y enviar `STATUS` en al menos dos posiciones. Mostrar ADC distinto y entre 0–100. No exigir exactamente 100 al extremo por tolerancias reales. Confirmar primero conexión a GP26; cambios de un pin flotante no cuentan.
6. **Botón:** mantener presionado más de 30 ms; mostrar `EVENT,BTN,0`. Sin soltar, enviar `STATUS` y mostrar BTN=0. Liberar, esperar 30 ms y enviar STATUS para BTN=1. Repetir para demostrar un evento por pulsación.
7. **ALL:** enviar `ALL,1` y `ALL,0`; mostrar ambos LEDs y ACK. STATUS debe indicar LED=1/PWM=100 y luego LED=0/PWM=0.
8. **Dual-Core:** enviar `STATUS`, guardar SAMPLES=A, esperar 1 segundo sin otros comandos y enviar `STATUS`, guardar SAMPLES=B. Debe cumplirse B>A (aproximadamente 10 muestras adicionales; el valor exacto depende de planificación). No se aporta evidencia de esta prueba hasta hacerla en la placa.
9. **Errores y continuidad:** enviar `PWM,150`, `LED,7`, `PWM`, `HOLA`; comprobar respectivamente `ERR,PWM_RANGE`, `ERR,BAD_VALUE`, `ERR,BAD_FORMAT`, `ERR,UNKNOWN_COMMAND`. Tras cada error enviar `PING`→`PONG`. Terminar con `LED,1`, `PWM,50`, `STATUS` para mostrar que sigue operativo. No reiniciar.

## Cobertura de rúbrica, checklist y entrega

| Sección / criterio del DOCX | Implementación / evidencia requerida | Estado |
|---|---|---|
| 1–2: propósito, montaje y arranque (10 pt) | Pico 2 W, dos LEDs, botón, fuente analógica, circuito anterior | Montaje actual pendiente |
| 3: Dual-Core (15 pt) | `acquire_adc`, lock, contador, paso 8 | Código revisado; evidencia física pendiente |
| 4: cinco comandos (25 pt) | `handle_command`, paso 2/3/4/5/7 | Parser probado; placa pendiente |
| 5: PWM (10 pt) | `percent_to_duty`, salida GP15, paso 4 | Escala probada; brillo pendiente |
| 5: ADC (10 pt) | Lectura real GP26 en Core 1, porcentaje, paso 5 | Fuente documentada; voltaje/lectura pendientes |
| 5: botón (10 pt) | GP16 PULL_UP, STATUS y evento, paso 6 | Cableado/antirrebote físico pendientes |
| 6: errores y robustez (10 pt) | Cuatro errores exactos y recuperación, paso 9 | Parser probado; placa pendiente |
| 7: demostración y explicación (10 pt) | Secuencia anterior, TX/RX, PWM, ADC, núcleos | Preparada; demostración pendiente |
| 8: distribución de 2 h | 0–10 montaje; 10–35 arquitectura; 35–70 parser; 70–90 integración; 90–105 pruebas; 105–120 demo | Guía del examen conservada |
| 10: entrega | Integrantes, main.py, README, circuito y comandos | Archivos preparados |
| 10: captura/foto del sistema | Añadir foto real de ESTE montaje y captura serial tras verificar | Pendiente; fotos antiguas solo antecedentes |
| 10: GitHub | Carpeta identificable para subir al repositorio del curso | Sin commit ni push por instrucción del equipo |
| 10: explicación por integrante | Cada integrante debe explicar al menos una parte | Preparar presencialmente |
| 11: restricciones | MicroPython, ADC real, salidas físicas, manejo de errores | Código preparado; prueba en vivo pendiente |
| Bonus +5 | HELP u otro comando adicional | No implementado |

Checklist de la sección 12 para marcar **solo en la Pico**:

- [ ] PING → PONG.
- [ ] ADC cambia al mover la fuente analógica conectada.
- [ ] LED,1 / LED,0 cambian físicamente el LED.
- [ ] Botón detectado y evento visible.
- [ ] PWM,25 / PWM,50 / PWM,100 cambian brillo.
- [ ] SAMPLES continúa aumentando sin otros comandos.
- [ ] STATUS muestra LED, PWM, ADC, BTN y SAMPLES reales.
- [ ] PWM,150 produce ERR y permite continuar.
- [ ] ALL,1 / ALL,0 cambian ambas salidas.
- [ ] HOLA produce ERR y permite continuar.

Para explicar ante el profesor: una trama entra por RX (o USB), Core 0 la valida antes de modificar salidas y devuelve ACK/ERR por TX; PWM modifica el tiempo en alto de pulsos a 1 kHz; ADC digitaliza voltaje en GP26 y se normaliza al 100 %; Core 1 adquiere independientemente del tráfico y Core 0 lee su instantánea bajo lock. Pueden repartir la explicación entre serial/salidas y ADC/concurrencia, pero ambos deben comprender el conjunto.

## Referencias técnicas oficiales

- [RP2: Pin, ADC, PWM y UART](https://docs.micropython.org/en/latest/rp2/quickref.html).
- [UART y configuración de timeouts](https://docs.micropython.org/en/latest/library/machine.UART.html).
- [select.poll para lectura disponible](https://docs.micropython.org/en/latest/library/select.html).
- [mpremote: copia de archivos y consola](https://micropython.org/resources/docs/en/latest/reference/mpremote.html).
- [Pico 2 W: documentación y pinout](https://www.raspberrypi.com/documentation/microcontrollers/pico-series.html).

Las referencias latest pueden describir versiones de desarrollo; validar con el firmware MicroPython instalado en la placa. No se ha conectado ni programado una Pico durante esta preparación.
