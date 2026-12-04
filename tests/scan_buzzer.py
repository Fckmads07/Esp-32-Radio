# scan_buzzer.py - retrouver la broche ou le Passive Buzzer est vraiment branche
#
#   python -m mpremote connect COM6 run tests/scan_buzzer.py
#
# Joue un bip de 1 kHz (rapport cyclique 50 %) sur chaque broche de sortie
# possible, l'une apres l'autre, en affichant le numero de la broche.
# Quand le buzzer sonne, noter la broche affichee a ce moment.
#
# Broches exclues : 21/22 (ecran I2C), 14 (sortie du PIR : ne jamais la
# piloter), 1/3 (USB serie), 6 a 11 (flash), 34 a 39 (entrees seulement :
# un buzzer branche la ne peut PAS sonner).

from machine import Pin, PWM
import time

BROCHES = (25, 26, 27, 32, 33, 13, 12, 15, 2, 4, 5, 16, 17, 18, 19, 23)

print("Ecoute bien : chaque broche bipe 1,5 s")
for b in BROCHES:
    print("GPIO", b, "...")
    p = PWM(Pin(b), freq=1000, duty_u16=32768)
    time.sleep_ms(1500)
    p.duty_u16(0)
    p.deinit()
    Pin(b, Pin.IN)
    time.sleep_ms(700)
print("Fin du balayage. Si rien n'a sonne : verifier le GND du buzzer,")
print("ou le fil est sur une broche 34-39 (entree seulement).")
