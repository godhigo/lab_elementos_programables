# Práctica 9: Comunicación Serial UART y Centro de Comandos

## Propósito de la Sesión

El objetivo de esta práctica fue construir un pequeño "centro de comandos" capaz de controlar actuadores (LEDs) y consultar su estado mediante mensajes de texto estructurados. Lo importante del reto es que esos mensajes no se interpretan directamente desde la consola, sino que primero viajan por el periférico UART real de la Raspberry Pi Pico 2 W, de modo que el sistema solo responde si la información realmente cruzó el canal de comunicación serial.

## Disposición del Hardware

El montaje es sencillo y se organizó de la siguiente manera:

*   **Canal UART:** Se utilizó uno de los módulos UART por hardware del microcontrolador, conectando su pin de transmisión directamente con su propio pin de recepción mediante un cable (configuración *loopback*).
*   **Actuadores:** Dos LEDs, cada uno con su resistencia limitadora, funcionan como las salidas que el sistema puede encender, apagar o consultar.

*Nota:* El loopback permite validar el UART sin necesidad de un adaptador USB–Serial externo, ya que todo lo que la placa transmite vuelve a entrar por su propio receptor.

## Fundamentos Teóricos

Para entender el funcionamiento de la práctica fue necesario repasar los siguientes conceptos:

*   **UART (Universal Asynchronous Receiver-Transmitter):** Es un periférico que envía los datos bit por bit a través de una sola línea, sin compartir una señal de reloj. Por esa razón se considera asíncrono: ambos extremos únicamente acuerdan de antemano la velocidad y el formato de los datos.
*   **TX y RX:** TX es la línea que transmite y RX la que recibe. Cuando se comunican dos dispositivos, las líneas se cruzan (la transmisión de uno llega a la recepción del otro) y ambos deben compartir tierra.
*   **Baud Rate:** Indica cuántos bits por segundo se envían. Si emisor y receptor no trabajan a la misma velocidad, el receptor toma las muestras en momentos incorrectos y obtiene datos sin sentido.
*   **Formato 8N1:** Es la estructura más común para cada byte: 8 bits de datos, sin bit de paridad y con 1 bit de parada. Sumando el bit de inicio, cada byte ocupa 10 bits en la línea.
*   **Trama:** Es un mensaje completo con una estructura previamente acordada. En esta práctica las tramas están formadas por campos separados por comas y terminan con un salto de línea, que le indica al receptor que el mensaje ya llegó completo.
*   **Respuestas de confirmación:** Cada trama recibe una contestación que indica qué ocurrió: una confirmación cuando el comando es válido y se ejecutó, una respuesta con datos cuando se trata de una consulta, o un mensaje de error que explica el motivo del rechazo.

## Lógica de Operación

El flujo del sistema sigue estos pasos:

1.  **Captura del comando:** El operador escribe una instrucción desde la consola de la computadora, la cual llega a la placa por USB.
2.  **Transmisión por UART:** El programa envía ese texto a través del transmisor UART. Es importante recalcar que la consola (USB/REPL) y el UART son interfaces distintas: lo que se manda por el UART sale físicamente por los pines y no aparece en la consola.
3.  **Recepción y validación:** El receptor UART recoge la trama que regresó por el cable. Si no se recibe nada (por ejemplo, al retirar el jumper), el sistema lo reporta y no ejecuta ninguna acción.
4.  **Interpretación (parser):** La trama se separa en campos y se valida: tipo de comando, dispositivo, valor y número de campos. El parser no distingue entre mayúsculas y minúsculas y tolera espacios alrededor de cada campo.
5.  **Ejecución y respuesta:** Si la trama es válida, se actúa sobre los LEDs y se devuelve una confirmación; si no lo es, se responde con un código de error específico.

El protocolo se diseñó por niveles: comandos básicos para comprobar la comunicación, encender o apagar cada LED y consultar el estado; un segundo nivel para controlar ambos LEDs a la vez; y un nivel avanzado que agrega alternar el estado, hacer parpadear un LED a un periodo configurable y mostrar una lista de ayuda con los comandos disponibles.

## Obstáculos y Resoluciones

*   **Tramas incompletas:** Al principio se leía el contenido del UART en cuanto aparecía el primer byte, lo que a veces entregaba mensajes cortados a la mitad. Para corregirlo se implementó una recepción robusta que lee byte por byte, acumula los datos y solo entrega la trama cuando llega el salto de línea final. Si el mensaje no se completa dentro de un tiempo límite, se descarta.
*   **Restos de pruebas anteriores:** Antes de cada envío se limpia el búfer de recepción para que no se mezclen datos sobrantes con la nueva trama.
*   **Parpadeo sin bloqueo:** Para que un LED pudiera parpadear mientras el programa seguía esperando nuevos comandos, se reutilizaron los temporizadores periódicos vistos en la Sesión 4. Cualquier comando posterior que modifique ese LED detiene el parpadeo.

## Resultados

Se elaboró una tabla de pruebas que cubre tanto los comandos válidos de cada nivel como los distintos casos de error (campos incompletos, dispositivos inexistentes, valores fuera de rango, periodos inválidos y texto libre). Todas las pruebas obtuvieron la respuesta esperada.

## Reflexión Final

Esta práctica me hizo darme cuenta de que lo que aparece en la consola no es necesariamente lo que sale por los pines del microcontrolador. La consola funciona por USB, mientras que el UART es un periférico independiente que transmite bits por un cable físico, y con algo tan simple como un jumper se puede comprobar que realmente funciona. Ver que lo recibido coincidía exactamente con lo enviado, y que al retirar el cable el sistema dejaba de responder, fue la evidencia más clara de que la comunicación era real.

Lo que más me gustó fue diseñar el protocolo: definir qué hace válida a una trama, cuántos campos debe tener y qué error devolver en cada situación. Es la misma lógica que usan las APIs o cualquier sistema que se comunica con otro, solo que aquí a nivel de bytes. También entendí por qué no basta con leer "lo que haya llegado", sino que hay que esperar el carácter que marca el final del mensaje. Por último, poder reutilizar los temporizadores de sesiones anteriores para el parpadeo y ver que el sistema seguía respondiendo sin bloquearse me ayudó a conectar lo aprendido a lo largo del curso.