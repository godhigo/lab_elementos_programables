"""Examen 02: MicroPython en Pico 2 W. Solo run() depende del hardware."""

LED_PIN = 13
PWM_PIN = 15
BUTTON_PIN = 16
ADC_PIN = 26
SAMPLE_MS = 100
DEBOUNCE_MS = 30
MAX_LINE = 64
UART_BAUD = 9600


def percent_to_duty(percent):
    return percent * 65535 // 100


def adc_to_percent(raw):
    return raw * 100 // 65535


def handle_command(line, outputs):
    """Valida antes de escribir. outputs aporta GPIO/PWM/STATUS reales."""
    parts = line.strip().split(",")
    command = parts[0]
    if command not in ("PING", "LED", "PWM", "STATUS", "ALL"):
        return "ERR,UNKNOWN_COMMAND"
    expected = 1 if command in ("PING", "STATUS") else 2
    if len(parts) != expected:
        return "ERR,BAD_FORMAT"
    if command == "PING":
        return "PONG"
    if command == "STATUS":
        return outputs.status()
    value = parts[1]
    if not value:
        return "ERR,BAD_FORMAT"
    if command in ("LED", "ALL"):
        if value not in ("0", "1"):
            return "ERR,BAD_VALUE"
        number = int(value)
        if command == "LED":
            outputs.set_led(number)
        else:
            outputs.set_led(number)
            outputs.set_pwm(number * 100)
    else:
        # Solo enteros decimales ASCII; no float, exponentes ni espacios.
        digits = value[1:] if value.startswith("-") else value
        if not digits or any(c < "0" or c > "9" for c in digits):
            return "ERR,BAD_VALUE"
        number = int(value)
        if not 0 <= number <= 100:
            return "ERR,PWM_RANGE"
        outputs.set_pwm(number)
    return "ACK,{},{}".format(command, number)


class LineReceiver:
    """Memoria acotada; descarta hasta fin de línea si la trama es inválida."""

    def __init__(self):
        self.line = ""
        self.invalid = False
        self.after_cr = False

    def feed(self, char):
        if char == "\n" and self.after_cr:
            self.after_cr = False
            return None
        self.after_cr = char == "\r"
        if char in ("\r", "\n"):
            result = (None, "ERR,BAD_FORMAT") if self.invalid else (self.line, None)
            self.line = ""
            self.invalid = False
            return result
        if not " " <= char <= "~" or len(self.line) >= MAX_LINE:
            self.invalid = True
        elif not self.invalid:
            self.line += char
        return None


def run():
    import sys
    import select
    import _thread
    from machine import Pin, ADC, PWM, UART
    from time import sleep_ms, ticks_ms, ticks_diff

    led = Pin(LED_PIN, Pin.OUT, value=0)
    pwm = PWM(Pin(PWM_PIN))
    pwm.freq(1000)
    pwm.duty_u16(0)
    button = Pin(BUTTON_PIN, Pin.IN, Pin.PULL_UP)
    adc = ADC(Pin(ADC_PIN))
    uart = UART(0, baudrate=UART_BAUD, bits=8, parity=None, stop=1,
                tx=Pin(0), rx=Pin(1), timeout=0, timeout_char=0,
                rxbuf=256, txbuf=256)
    lock = _thread.allocate_lock()
    # raw, porcentaje, muestras, ejecutar, terminado, fallo ADC
    shared = [0, 0, 0, True, False, False]

    def acquire_adc():
        try:
            while True:
                with lock:
                    running = shared[3]
                if not running:
                    break
                raw = adc.read_u16()
                percent = adc_to_percent(raw)
                with lock:
                    shared[0] = raw
                    shared[1] = percent
                    shared[2] += 1
                sleep_ms(SAMPLE_MS)
        except Exception:
            with lock:
                shared[5] = True
        finally:
            with lock:
                shared[4] = True

    class Outputs:
        def set_led(self, value):
            led.value(value)

        def set_pwm(self, percent):
            pwm.duty_u16(percent_to_duty(percent))

        def status(self):
            with lock:
                percent, count, failed = shared[1], shared[2], shared[5]
            if failed:
                return "ERR,ADC_READ"
            if count == 0:
                return "ERR,ADC_NOT_READY"
            # Lee el registro PWM; redondea para recuperar el % solicitado.
            actual_pwm = (pwm.duty_u16() * 100 + 32767) // 65535
            return "STATUS,LED={},PWM={},ADC={},BTN={},SAMPLES={}".format(
                led.value(), actual_pwm, percent, button.value(), count)

    outputs = Outputs()
    usb_rx, uart_rx = LineReceiver(), LineReceiver()
    poll = select.poll()
    poll.register(sys.stdin, select.POLLIN)

    def usb_send(message):
        sys.stdout.write(message + "\r\n")

    def uart_send(message):
        uart.write((message + "\r\n").encode())

    def receive(receiver, char, send):
        result = receiver.feed(char)
        if result is not None:
            line, error = result
            send(error if error else handle_command(line, outputs))

    last_raw = button.value()
    stable = 1  # Un botón presionado durante arranque también genera evento.
    changed_at = ticks_ms()
    started = False
    try:
        _thread.start_new_thread(acquire_adc, ())
        started = True
        while True:
            # Presupuesto por vuelta: una ráfaga no monopoliza el botón.
            for _ in range(32):
                events = poll.poll(0)
                if not events:
                    break
                flags = events[0][1]
                if flags & (select.POLLERR | select.POLLHUP):
                    poll.unregister(sys.stdin)
                    break
                if not flags & select.POLLIN:
                    break
                char = sys.stdin.read(1)
                if not char:
                    break
                receive(usb_rx, char, usb_send)
            for _ in range(32):
                if not uart.any():
                    break
                data = uart.read(1)
                if data:
                    receive(uart_rx, chr(data[0]), uart_send)
            now = ticks_ms()
            raw = button.value()
            if raw != last_raw:
                last_raw = raw
                changed_at = now
            elif raw != stable and ticks_diff(now, changed_at) >= DEBOUNCE_MS:
                stable = raw
                if stable == 0:
                    usb_send("EVENT,BTN,0")
                    uart_send("EVENT,BTN,0")
            sleep_ms(2)
    finally:
        # Ctrl-C permite detener Core 1 antes de volver al REPL.
        with lock:
            shared[3] = False
        if started:
            while True:
                with lock:
                    done = shared[4]
                if done:
                    break
                sleep_ms(10)
        led.value(0)
        pwm.duty_u16(0)
        pwm.deinit()
        uart.deinit()


if __name__ == "__main__":
    run()
