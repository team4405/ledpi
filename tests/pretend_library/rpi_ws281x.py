"""Stands in for the rpi-ws281x 5.0.0 package, which works only on a Raspberry Pi.

It has the parts that led_pi/real_strip.py uses, written from the package's own source. It
prints what the strip would get, in the order it is sent. It can't show that the real
package and a real strip work. Only the bench test can.

PRETEND_BEGIN_ERROR makes begin() fail like the real one, such as "-5 (mmap() failed)".
"""

import atexit
import os


class ws:
    """The numbers that say in which order an LED gets its colors."""

    WS2811_STRIP_RGB = 0x00100800
    WS2811_STRIP_GRB = 0x00081000
    WS2811_STRIP_BRG = 0x00001008
    SK6812_STRIP_GRBW = 0x18081000


class PixelStrip:
    def __init__(self, num, pin, freq_hz=800000, dma=10, invert=False,
                 brightness=255, channel=0, strip_type=None, gamma=None):
        self._pin = pin
        self._brightness = brightness
        self._type = strip_type
        self._leds = [0] * num
        self._started = False
        self._last = None
        atexit.register(self._cleanup)

    def begin(self):
        if error := os.environ.get("PRETEND_BEGIN_ERROR"):
            raise RuntimeError(f"ws2811_init failed with code {error}")
        self._started = True
        print("The library has started.", flush=True)

    def __setitem__(self, led, color):
        if type(color) is not int:
            raise TypeError("in method 'ws2811_led_set', argument 3 of type 'uint32_t'")
        self._leds[led] = color

    def show(self):
        order = [self._type >> shift & 0xFF for shift in (16, 8, 0)]
        if self._type & 0xF0000000:
            order.append(self._type >> 24)
        sent = [
            bytes((color >> shift & 0xFF) * (self._brightness + 1) >> 8 for shift in order).hex()
            for color in self._leds
        ]
        if sent != self._last:
            print(f"GPIO {self._pin} sent {' '.join(sent)}", flush=True)
        self._last = sent

    def _cleanup(self):
        if not self._started:  # The real one crashes Python here.
            print("Segmentation fault", flush=True)
            os._exit(139)
        print("The library has stopped.", flush=True)
