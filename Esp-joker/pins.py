# pins.py - ESP32 DevKit (ELEGOO ESP-32, WROOM)
from machine import Pin as _Pin

class Pins:
    OUT = _Pin.OUT
    IN = _Pin.IN
    PULL_UP = _Pin.PULL_UP
    PULL_DOWN = _Pin.PULL_DOWN

    LED = 2          # onboard blue LED
    BOOT = 0         # BOOT button

    # Default I2C
    SDA = 21
    SCL = 22

    # Default SPI (VSPI)
    SCK = 18
    MOSI = 23
    MISO = 19
    CS = 5

    # Default UART2
    TX2 = 17
    RX2 = 16

    # Pins that are safe for general use
    GPIO = [4, 13, 14, 16, 17, 18, 19, 21, 22, 23, 25, 26, 27, 32, 33]

    # Analog input (ADC1). Pins 34 to 39 are input-only.
    ADC = [32, 33, 34, 35, 36, 39]

    # Avoid GPIO 6 to 11: they connect to the internal flash.