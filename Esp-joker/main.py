from machine import Pin, SoftI2C
from time import sleep
from ssd1306 import SSD1306_I2C
 
# Arduino Nano ESP32: SDA = A4, SCL (SCK) = A5
i2c = SoftI2C(scl=Pin(22), sda=Pin(21), freq=400000)
print("I2C devices:", [hex(a) for a in i2c.scan()])
 
oled = SSD1306_I2C(128, 32, i2c)  # OLED 0.91" = 128x32, address 0x3C
  
oled.fill(0)
oled.text("Hello ESP32!", 0, 0)
oled.text("OLED 0.91 OK", 0, 12)
oled.show() 

count = 0
while True:
    oled.fill_rect(0, 24, 128, 8, 0)
    oled.fill_rect(0, 24, 128, 8, 0)
    oled.text("Count: {}".format(count), 0, 24)
    oled.show()
    count += 1
    sleep(1)