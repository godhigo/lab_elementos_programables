# -------------------------------------------------------------------------
#  Sesion 08 - Procesamiento multitarea
#  Reto 08: Monitor de sensor critico con planificador cooperativo (Wokwi)
#  Diego Navarro Sanchez
#
#  Un solo nucleo: el ciclo principal revisa el reloj y ejecuta la tarea
#  a la que ya le toca. Ninguna tarea se duerme, asi que ninguna bloquea
#  a las demas.
# -------------------------------------------------------------------------
 
from machine import Pin, ADC
from time import ticks_ms, ticks_diff, ticks_add, sleep_ms
 
# ----- Conexiones -----
pot = ADC(Pin(28))                         # GP28 / ADC2 - senal del potenciometro
btn = Pin(19, Pin.IN, Pin.PULL_UP)         # GP19 - boton a GND (libre=1, presionado=0)
 
status_leds = {
    "NORMAL":  Pin(17, Pin.OUT, value=0),  # GP17 - verde
    "WARNING": Pin(16, Pin.OUT, value=0),  # GP16 - amarillo
    "ALARM":   Pin(15, Pin.OUT, value=0),  # GP15 - rojo
}
alive_led = Pin(18, Pin.OUT, value=0)      # GP18 - azul (heartbeat)
 
# ----- Ajustes -----
LIMIT_WARNING = 50      # % desde el que se considera WARNING
LIMIT_ALARM = 75        # % desde el que se considera ALARM
WINDOW = 8              # muestras del promedio movil
 
# ----- Datos que comparten las tareas -----
data = {
    "raw": 0,
    "avg": 0,
    "pct": 0.0,
    "state": "INIT",
    "count": 0,         # muestras tomadas desde el ultimo reinicio
    "ack": False,       # la alarma ya fue reconocida por el operador
}
 
samples = []            # ventana del filtro
blink_on = False        # fase del parpadeo del LED rojo
prev_btn = 1            # lectura anterior del boton (para detectar el flanco)
count_at_last_log = 0   # para calcular muestras por segundo
 
 
# ----- Funciones de apoyo -----
def smooth(value):
    """Promedio movil: agrega la muestra nueva y descarta la mas antigua."""
    samples.append(value)
    if len(samples) > WINDOW:
        samples.pop(0)
    return sum(samples) // len(samples)
 
 
def level_of(pct):
    """Convierte el porcentaje en un estado, revisando del umbral mas alto al mas bajo."""
    if pct >= LIMIT_ALARM:
        return "ALARM"
    if pct >= LIMIT_WARNING:
        return "WARNING"
    return "NORMAL"
 
 
# ----- Tareas -----
def task_sensor():
    """Critica: solo mide y actualiza datos (nada de print ni LEDs)."""
    raw = pot.read_u16()
    avg = smooth(raw)
    pct = avg * 100 / 65535
    state = level_of(pct)
 
    if state != "ALARM":
        data["ack"] = False     # la condicion desaparecio: el ACK ya no aplica
 
    data["raw"], data["avg"], data["pct"], data["state"] = raw, avg, pct, state
    data["count"] += 1
 
 
def task_button():
    """Cuenta solo el flanco 1 -> 0; leer cada 50 ms tambien absorbe el rebote."""
    global prev_btn, count_at_last_log
    now_btn = btn.value()
 
    if prev_btn == 1 and now_btn == 0:
        if data["state"] == "ALARM":
            data["ack"] = True
            print("[BTN] Alarma reconocida -> ACK = True")
        else:
            data["count"] = 0
            count_at_last_log = 0
            print("[BTN] Fuera de ALARM -> contador de muestras en 0")
 
    prev_btn = now_btn
 
 
def task_leds():
    """Indicadores de estado + heartbeat."""
    global blink_on
    alive_led.toggle()          # si deja de cambiar, algo se bloqueo
 
    state = data["state"]
    for name, led in status_leds.items():
        if name != state:
            led.off()
        elif name == "ALARM" and not data["ack"]:
            blink_on = not blink_on
            led.value(blink_on)     # alarma sin reconocer: parpadea
        else:
            led.on()                # NORMAL, WARNING o ALARM reconocida: fijo
 
 
def task_log():
    """Reporte para el operador una vez por segundo."""
    global count_at_last_log
    per_second = data["count"] - count_at_last_log
    count_at_last_log = data["count"]
 
    print("raw={:5d} | filt={:5d} | {:5.1f}% | {:7s} | muestras={} | rate={}/s | ack={}".format(
        data["raw"], data["avg"], data["pct"], data["state"],
        data["count"], per_second, data["ack"]))
 
 
# ----- Planificador cooperativo -----
# Cada entrada: [funcion, periodo en ms, siguiente ejecucion]
start = ticks_ms()
schedule = [
    [task_sensor, 20, start],      # 50 Hz
    [task_button, 50, start],      # 20 Hz
    [task_leds, 200, start],       # 5 Hz
    [task_log, 1000, start],       # 1 Hz
]
 
 
def run():
    print("Reto 08 - Monitor multitarea (Wokwi, 1 nucleo)")
    print("Umbrales: WARNING >= {}% | ALARM >= {}% | Filtro: {} muestras".format(
        LIMIT_WARNING, LIMIT_ALARM, WINDOW))
    print("Boton: en ALARM reconoce | fuera de ALARM reinicia el contador")
 
    try:
        while True:
            now = ticks_ms()
            for entry in schedule:
                func, period, due = entry
                if ticks_diff(now, due) >= 0:
                    func()
                    entry[2] = ticks_add(now, period)
            sleep_ms(1)     # pausa minima para no girar en vacio
    except KeyboardInterrupt:
        print("Programa detenido")
    finally:
        alive_led.off()
        for led in status_leds.values():
            led.off()
 
 
run()
 