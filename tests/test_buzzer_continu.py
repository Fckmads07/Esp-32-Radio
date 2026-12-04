# test_buzzer_continu.py - son continu et fort pour verifier le Passive Buzzer
#
#   Pymakr : clic droit dans ce fichier -> Run file on device
#   ou     : python -m mpremote connect COM6 run tests/test_buzzer_continu.py
#
# Joue 3 sons continus de 5 s chacun, au volume maximal du projet (50 %),
# sur la broche du buzzer de config.py (GPIO 25). Pendant chaque son,
# bouger doucement les fils du buzzer : si le son apparait ou coupe,
# c'est un faux contact.
#
# 2700 Hz est proche de la frequence ou ce genre de buzzer sonne le plus fort.
# Test de diagnostic seulement : time.sleep_ms() est permis ici, pas dans main.py.

from machine import Pin, PWM
import time
import config

SONS = ((2700, "aigu, le plus fort"), (1000, "moyen"), (440, "LA grave"))

bz = PWM(Pin(config.BROCHE_BUZZER), freq=1000, duty_u16=0)
try:
    for freq, nom in SONS:
        print("GPIO %d : %d Hz (%s) pendant 5 s" % (config.BROCHE_BUZZER, freq, nom))
        bz.freq(freq)
        bz.duty_u16(32768)   # 50 % : volume maximal du projet
        time.sleep_ms(5000)
        bz.duty_u16(0)
        time.sleep_ms(1000)
finally:
    bz.duty_u16(0)
    bz.deinit()
print("Test termine.")
