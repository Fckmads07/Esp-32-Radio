# test_ecran_buzzer_pir.py - test guide des 3 modules branches : ecran, buzzer, PIR
#
#   python -m mpremote connect COM6 run tests/test_ecran_buzzer_pir.py
#   ou Pymakr : clic droit -> Run file on device
#
# L'ecran (OLED SSD1306 en I2C, 0x3C, provisoire : le projet prevoit le LCD
# 16x2) affiche les consignes en gros caracteres :
#   1. ECRAN  : tout blanc 2 s, puis texte en gros -> verifier a l'oeil ;
#   2. BUZZER : do-mi-sol-do                       -> verifier a l'oreille ;
#   3. PIR    : rester immobile 3 s, puis bouger la main (10 s au plus).
# Bilan a la fin, sur l'ecran et dans le terminal.
# Test de diagnostic seulement : sleep_ms() est permis ici, pas dans main.py.

from machine import Pin, I2C, PWM
import framebuf
import time
import config

PIR_ATTENTE_MS = 10000

# --- ecran -----------------------------------------------------------------
ecran = None
try:
    import ssd1306
    i2c = I2C(0, sda=Pin(config.BROCHE_SDA), scl=Pin(config.BROCHE_SCL), freq=config.I2C_FREQ)
    print("I2C :", [hex(a) for a in i2c.scan()])
    ecran = ssd1306.SSD1306_I2C(128, 64, i2c, addr=0x3C)
    ecran.write_cmd(0x81); ecran.write_cmd(0xFF)   # contraste max
except Exception as e:
    print("Ecran absent :", e)

_buf = bytearray(8)
_fb = framebuf.FrameBuffer(_buf, 8, 8, framebuf.MONO_HLSB)

def _gros(t, x, y, e):
    """Ecrit t avec la police 8x8 agrandie e fois."""
    for i, c in enumerate(t):
        _fb.fill(0)
        _fb.text(c, 0, 0, 1)
        for py in range(8):
            for px in range(8):
                if _fb.pixel(px, py):
                    ecran.fill_rect(x + (i * 8 + px) * e, y + py * e, e, e, 1)

def afficher(l1, l2="", l3=""):
    """2 lignes en gros (8 caracteres max) + 1 petite ligne en bas."""
    print("[ecran]", l1, "|", l2, "|", l3)
    if ecran is None:
        return
    ecran.fill(0)
    _gros(l1[:8], 0, 0, 2)
    _gros(l2[:8], 0, 22, 2)
    ecran.text(l3[:16], 0, 54)
    ecran.show()

# --- 1. ecran --------------------------------------------------------------
if ecran is not None:
    ecran.fill(1); ecran.show(); time.sleep_ms(2000)
afficher("ECRAN", "OK ?", "lis-tu ceci ?")
time.sleep_ms(3000)

# --- 2. buzzer -------------------------------------------------------------
afficher("BUZZER", "ecoute", "GPIO%d" % config.BROCHE_BUZZER)
bz = PWM(Pin(config.BROCHE_BUZZER), freq=523, duty_u16=0)
for f in (523, 659, 784, 1047):
    bz.freq(f); bz.duty_u16(30000); time.sleep_ms(350)
    bz.duty_u16(0); time.sleep_ms(50)
time.sleep_ms(500)

# --- 3. PIR ----------------------------------------------------------------
pir = Pin(config.BROCHE_PIR, Pin.IN)
# attendre que la sortie retombe a 0 (temps de maintien du module), sinon
# une detection d'avant le test passerait pour un succes
t0 = time.ticks_ms()
while pir.value() and time.ticks_diff(time.ticks_ms(), t0) < 20000:
    afficher("RESTE", "IMMOBILE", "PIR encore a 1")
    time.sleep_ms(300)
afficher("RESTE", "IMMOBILE", "PIR a 0 - 2 s")
time.sleep_ms(2000)
t0 = time.ticks_ms()
pir_ok = False
while time.ticks_diff(time.ticks_ms(), t0) < PIR_ATTENTE_MS:
    reste = (PIR_ATTENTE_MS - time.ticks_diff(time.ticks_ms(), t0) + 999) // 1000
    afficher("BOUGE", "LA MAIN", "PIR GPIO%d %ds" % (config.BROCHE_PIR, reste))
    if pir.value():
        pir_ok = True
        break
    time.sleep_ms(200)

if pir_ok:
    for f in (2000, 2600):                 # petit bip de confirmation
        bz.freq(f); bz.duty_u16(20000); time.sleep_ms(80); bz.duty_u16(0)
bz.deinit()

# --- bilan -----------------------------------------------------------------
print("\nBILAN : ecran", "repond" if ecran else "ABSENT",
      "| buzzer : verifier a l'oreille | PIR", "OK" if pir_ok else "RIEN")
afficher("BILAN", "PIR " + ("OK" if pir_ok else "RIEN"), "ecran+buzzer: toi")
