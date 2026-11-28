Práctica 8: Multitarea, Planificación Cooperativa y Doble Núcleo
Propósito de la Sesión

El objetivo de esta práctica fue construir un sistema de monitoreo en el que una tarea crítica (la lectura de un sensor analógico) se ejecuta de forma constante y con alta frecuencia, mientras otras tareas atienden la interfaz con el usuario: un botón, un conjunto de LEDs indicadores y la salida por consola serial. La condición principal era que ninguna tarea bloqueara a las demás. Para lograrlo, el sistema se implementó de dos maneras: una versión cooperativa de un solo núcleo, validada en el simulador Wokwi, y una versión paralela que aprovecha los dos núcleos de la Raspberry Pi Pico 2 W física.

Disposición del Hardware

El circuito reutiliza varios elementos de prácticas anteriores y se organizó de la siguiente manera:

Sensor crítico: Un potenciómetro conectado a una de las entradas analógicas (ADC) del microcontrolador, que funciona como la señal a vigilar.
Indicadores de estado: Tres LEDs (verde, amarillo y rojo) que representan los niveles NORMAL, WARNING y ALARM.
Indicador de actividad (heartbeat): Un LED adicional que cambia de estado de forma periódica para demostrar que el sistema sigue vivo y no se ha congelado.
Botón de operador: Un pulsador conectado a tierra que aprovecha la resistencia pull-up interna, utilizado para reconocer la alarma o reiniciar el conteo.

Fundamentos Teóricos
Multitarea: Consiste en dividir el programa en varias tareas independientes, cada una con su propio ritmo de ejecución, en lugar de tener una sola secuencia lineal detenida por pausas (sleep).
Planificación cooperativa: En un solo núcleo, el ciclo principal consulta el tiempo transcurrido y decide qué tarea debe ejecutarse en cada momento. Ninguna tarea se duerme; simplemente ceden el turno a las demás. Su limitación es que, si una tarea tarda demasiado, retrasa a todas las siguientes.
Paralelismo real (doble núcleo): El microcontrolador cuenta con dos núcleos capaces de ejecutar código al mismo tiempo. Mediante hilos, la tarea del sensor se asigna a un núcleo exclusivo mientras el otro se encarga de la interfaz.
Exclusión mutua (lock): Cuando dos núcleos comparten información, uno podría leer los datos mientras el otro los está modificando, obteniendo valores inconsistentes. Un candado (lock) garantiza que solo un núcleo acceda a la memoria compartida a la vez.
Lógica de Operación

El sistema se divide en cuatro tareas, cada una con un periodo acorde a su importancia:

Tarea del sensor (la más rápida): Lee el valor crudo del ADC, lo filtra, lo convierte a porcentaje y determina el estado actual del sistema.
Tarea del botón: Detecta únicamente el flanco de bajada, de modo que cada pulsación cuenta como un solo evento. Si el sistema está en ALARM, la pulsación la reconoce (ACK); en cualquier otro estado, reinicia el contador de muestras.
Tarea de LEDs: Enciende el indicador correspondiente al estado y alterna el LED de heartbeat.
Tarea serial (la más lenta): Muestra en consola el valor crudo, el valor filtrado, el estado, el ACK y la cantidad de muestras tomadas por segundo. Se ejecuta con menor frecuencia porque la información la lee una persona y la impresión es una operación costosa.

Clasificación por umbrales:

NORMAL: La señal filtrada se encuentra en la zona baja; se enciende el LED verde.
WARNING: La señal entra en una zona intermedia; se enciende el LED amarillo.
ALARM: La señal supera el umbral crítico; el LED rojo parpadea mientras la alarma no haya sido reconocida y queda fijo una vez que el operador presiona el botón. Cuando la señal regresa a niveles seguros, el reconocimiento se borra de forma automática.

Los umbrales se definen como constantes al inicio del código, por lo que pueden ajustarse fácilmente.

Filtro de la señal: Se utilizó un promedio móvil con una ventana pequeña de lecturas recientes, igual que en la práctica de ADC. Como el sensor se muestrea con mucha frecuencia, la ventana cubre un intervalo muy corto: elimina el ruido del convertidor sin introducir un retraso perceptible. En la placa física se observó cómo el valor filtrado variaba mucho menos que el valor crudo, mientras que en Wokwi ambos coincidían porque el potenciómetro simulado no tiene ruido.

Simulación vs. Hardware Real
Wokwi: Al simular un solo núcleo, permite validar la lógica del sistema (periodos, filtro, umbrales y reconocimiento de alarma) y comprobar que ninguna tarea congela a las otras, pero no puede demostrar el funcionamiento en doble núcleo.
Pico 2 W física: Demuestra el paralelismo real: el núcleo dedicado al sensor sigue midiendo aunque el otro núcleo esté ocupado imprimiendo en consola. Los datos compartidos se protegen con un lock, y los cálculos se realizan fuera de él para mantenerlo ocupado el menor tiempo posible.
Obstáculos y Resoluciones
Variables globales creadas después de iniciar el hilo: En la Pico los dos núcleos se ejecutan de forma verdaderamente simultánea. Se detectó que crear una variable global nueva desde un núcleo mientras el otro ya estaba en ejecución podía provocar un error en el hilo del sensor, dejando al sistema detenido en su estado inicial. La solución fue declarar e inicializar todas las variables globales antes de lanzar el segundo núcleo.
Resultados

Se elaboró una tabla de pruebas que verifica cada estado del sistema, el comportamiento del botón dentro y fuera de ALARM, el borrado automático del reconocimiento, el heartbeat, la salida serial, la frecuencia de muestreo del sensor y la efectividad del filtro. Todas las pruebas se cumplieron tanto en la simulación como en la placa física, con excepción de la prueba de doble núcleo, que solo aplica al hardware real.

Reflexión Final

Esta práctica me dio una visión más completa de cómo funciona un microcontrolador y, en cierta forma, cualquier computadora. Entender la diferencia entre turnarse las tareas en un solo núcleo y ejecutarlas realmente al mismo tiempo en dos núcleos me pareció muy interesante, sobre todo porque está directamente relacionado con la optimización y la manera en que se priorizan los procesos de un programa.

También me quedó claro que el paralelismo no es gratis: en cuanto dos núcleos comparten información aparecen problemas que no existen en un programa secuencial, y herramientas como el lock son indispensables para que los datos sean confiables. Ver el heartbeat parpadeando de forma constante mientras el sensor seguía midiendo y la consola imprimía sin interrupciones fue la mejor prueba de que el sistema realmente no se bloqueaba. Es apenas una introducción a este tema, pero ya deja clara la idea central: repartir tareas distintas para que se ejecuten al mismo tiempo en favor de un mismo objetivo.