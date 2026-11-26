from machine import UART, Pin, Timer
from time import sleep_ms, ticks_ms, ticks_diff
 
# ----- Configuracion -----
UART_ID = 0
TX_PIN, RX_PIN = 0, 1          # jumper entre ambos pines
BAUD = 9600                    # formato 8N1
LINE_TIMEOUT = 1000            # ms maximos para recibir una trama completa
PERIOD_RANGE = (50, 5000)      # limites aceptados para BLINK (ms)
 
uart = UART(UART_ID, baudrate=BAUD, bits=8, parity=None, stop=1,
            tx=Pin(TX_PIN), rx=Pin(RX_PIN))
 
# Cada salida guarda su pin y su timer de parpadeo (None si no parpadea)
outputs = {
    "LED1": {"pin": Pin(13, Pin.OUT, value=0), "timer": None},
    "LED2": {"pin": Pin(14, Pin.OUT, value=0), "timer": None},
}
 
 
# ----- Transporte UART (basado en el starter v3 del profesor) -----
def clear_rx():
    """Descarta bytes que hayan quedado en el buffer de recepcion."""
    while uart.any():
        uart.read()
 
 
def receive_complete_line(timeout_ms=LINE_TIMEOUT):
    """Acumula bytes hasta '\\n'. Si no llega completa a tiempo -> None."""
    buffer = bytearray()
    start = ticks_ms()
    while ticks_diff(ticks_ms(), start) < timeout_ms:
        while uart.any():
            byte = uart.read(1)
            if not byte:
                break
            if byte == b"\n":
                try:
                    return buffer.decode().rstrip("\r")
                except UnicodeError:
                    return ""          # bytes ilegibles: se trata como trama vacia
            buffer.extend(byte)
        sleep_ms(1)
    return None
 
 
def uart_roundtrip(text):
    """Envia la trama por TX y espera a que regrese por RX."""
    clear_rx()
    uart.write((text + "\n").encode())
    return receive_complete_line()
 
 
# ----- Control de salidas -----
def stop_blink(name):
    timer = outputs[name]["timer"]
    if timer:
        timer.deinit()
        outputs[name]["timer"] = None
 
 
def write_led(name, level):
    stop_blink(name)               # una orden directa cancela el parpadeo
    outputs[name]["pin"].value(level)
 
 
def read_led(name):
    return outputs[name]["pin"].value()
 
 
def blink_led(name, period):
    stop_blink(name)
    pin = outputs[name]["pin"]
    timer = Timer(-1)
    timer.init(mode=Timer.PERIODIC, period=period,
               callback=lambda t: pin.toggle())
    outputs[name]["timer"] = timer
 
 
def all_off():
    for name in outputs:
        write_led(name, 0)
 
 
# ----- Comandos (cada uno recibe la lista de argumentos ya limpia) -----
def cmd_ping(args):
    if args:
        return "ERR,BAD_FIELDS"
    return "ACK,PONG"
 
 
def cmd_get(args):
    if len(args) != 1:
        return "ERR,BAD_FIELDS"
    if args[0] != "STATUS":
        return "ERR,BAD_GET"
    return "STATUS,LED1,{},LED2,{}".format(read_led("LED1"), read_led("LED2"))
 
 
def cmd_set(args):
    if len(args) != 2:
        return "ERR,BAD_FIELDS"
    target, value = args
    if target != "ALL" and target not in outputs:
        return "ERR,BAD_DEVICE"
    if value not in ("0", "1"):
        return "ERR,BAD_VALUE"
    names = list(outputs) if target == "ALL" else [target]
    for name in names:
        write_led(name, int(value))
    return "ACK,{},{}".format(target, value)
 
 
def cmd_toggle(args):
    if len(args) != 1:
        return "ERR,BAD_FIELDS"
    name = args[0]
    if name not in outputs:
        return "ERR,BAD_DEVICE"
    write_led(name, 1 - read_led(name))
    return "ACK,{},{}".format(name, read_led(name))
 
 
def cmd_blink(args):
    if len(args) != 2:
        return "ERR,BAD_FIELDS"
    name, period = args
    if name not in outputs:
        return "ERR,BAD_DEVICE"
    low, high = PERIOD_RANGE
    if not period.isdigit() or not low <= int(period) <= high:
        return "ERR,BAD_PERIOD"
    blink_led(name, int(period))
    return "ACK,BLINK,{},{}".format(name, period)
 
 
def cmd_help(args):
    if args:
        return "ERR,BAD_FIELDS"
    return "ACK,HELP: " + " | ".join(USAGE)
 
 
# Tabla de despacho: nombre del comando -> funcion que lo atiende
COMMANDS = {
    "PING": cmd_ping,
    "GET": cmd_get,
    "SET": cmd_set,
    "TOGGLE": cmd_toggle,
    "BLINK": cmd_blink,
    "HELP": cmd_help,
}
 
USAGE = ("PING", "GET,STATUS", "SET,<LED1|LED2|ALL>,<0|1>",
         "TOGGLE,<LED1|LED2>", "BLINK,<LED1|LED2>,<ms>", "HELP")
 
 
def process_frame(frame):
    """Normaliza la trama, busca el comando en la tabla y lo ejecuta."""
    fields = [f.strip() for f in frame.strip().upper().split(",")]
    handler = COMMANDS.get(fields[0])
    if handler is None:
        return "ERR,UNKNOWN_FRAME"
    return handler(fields[1:])
 
 
# ----- Programa principal -----
def main():
    print("-" * 46)
    print(" UART Command Center | UART{} {} 8N1".format(UART_ID, BAUD))
    print(" Escribe HELP para ver los comandos")
    print("-" * 46)
 
    try:
        while True:
            command = input("CMD> ").strip()
            if not command:
                continue
 
            print("USB CMD : " + command)
            echo = uart_roundtrip(command)
 
            if echo is None:
                print("UART RX : SIN DATOS. Revisa el jumper TX -> RX")
            else:
                print("UART RX : " + echo)
                print("RESP    : " + process_frame(echo))
            print("-" * 46)
    except KeyboardInterrupt:
        print("Programa detenido")
    finally:
        all_off()
 
 
main()
 