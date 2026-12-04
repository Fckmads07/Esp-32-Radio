# test_pot_volume.py - le potentiometre regle le volume d'une melodie
#
#   python -m mpremote connect COM6 run tests/test_pot_volume.py
#   ou Pymakr : clic droit -> Run file on device
#
# Utilise les vraies classes du projet : capteurs.Potentiometre et
# melodie.Lecteur (lecteur non bloquant). Pendant 30 s, une melodie joue en
# boucle et le volume suit le potentiometre. L'ecran (OLED SSD1306 0x3C,
# provisoire : le projet prevoit le LCD 16x2) affiche le volume en gros.
#
# A verifier :
#   1. le volume va de 0 % (silence) a 100 % d'un bout a l'autre ;
#   2. pas de saut ni de valeur qui tremble quand on ne touche a rien ;
#   3. la melodie ne saute pas pendant qu'on tourne (code non bloquant).
#
# Cablage du potentiometre (3 pattes, face a soi) : gauche -> GND,
# milieu -> D34, droite -> 3V3. Jamais de 3V3 ni de GND sur la patte du milieu.

from machine import Pin, I2C
import framebuf
import time
import config
import capteurs
import melodie

DUREE_MS = 30000

# --- ecran -----------------------------------------------------------------
ecran = None
try:
    import ssd1306
    i2c = I2C(0, sda=Pin(config.BROCHE_SDA), scl=Pin(config.BROCHE_SCL), freq=config.I2C_FREQ)
    ecran = ssd1306.SSD1306_I2C(128, 64, i2c, addr=0x3C)
except Exception as e:
    print("Ecran absent :", e)

_buf = bytearray(8)
_fb = framebuf.FrameBuffer(_buf, 8, 8, framebuf.MONO_HLSB)

def _gros(t, x, y, e):
    for i, c in enumerate(t):
        _fb.fill(0)
        _fb.text(c, 0, 0, 1)
        for py in range(8):
            for px in range(8):
                if _fb.pixel(px, py):
                    ecran.fill_rect(x + (i * 8 + px) * e, y + py * e, e, e, 1)

def afficher(volume, brut, reste):
    if ecran is None:
        return
    ecran.fill(0)
    _gros("VOLUME", 0, 0, 2)
    _gros("%3d %%" % volume, 0, 20, 3)
    ecran.text("adc %5d  %2ds" % (brut, reste), 0, 54)
    ecran.show()

# --- test ------------------------------------------------------------------
pot = capteurs.Potentiometre(config.BROCHE_POT)
lecteur = melodie.Lecteur()
if lecteur.charger() == 0:
    print("Aucune melodie valide dans", config.DOSSIER_MELODIES)
    raise SystemExit
lecteur.jouer()
print("Melodie :", lecteur.titre, "- tourne le potentiometre pendant 30 s")

t0 = time.ticks_ms()
t_capteur = t0
t_ecran = t0
vmin, vmax = 100, 0
dernier = None
try:
    while True:
        maintenant = time.ticks_ms()
        if time.ticks_diff(maintenant, t0) >= DUREE_MS:
            break
        if lecteur.mettre_a_jour(maintenant):   # melodie finie -> on la rejoue
            lecteur.jouer()
        if time.ticks_diff(maintenant, t_capteur) >= config.CAPTEURS_PERIODE_MS:
            t_capteur = maintenant
            lecteur.regler_volume(pot.lire())
            v = lecteur.volume_pourcent
            vmin = min(vmin, v)
            vmax = max(vmax, v)
            if v != dernier:
                print("%5.1f s  volume %3d %%" % (time.ticks_diff(maintenant, t0) / 1000, v))
                dernier = v
        if time.ticks_diff(maintenant, t_ecran) >= config.LCD_RAFRAICHISSEMENT_MS:
            t_ecran = maintenant
            reste = (DUREE_MS - time.ticks_diff(maintenant, t0) + 999) // 1000
            afficher(lecteur.volume_pourcent, capteurs.lire_moyenne(pot.adc), reste)
finally:
    lecteur.eteindre()

print("Bilan : volume min %d %%, max %d %%" % (vmin, vmax))
if ecran is not None:
    ecran.fill(0)
    _gros("FINI", 0, 0, 2)
    ecran.text("vol %d-%d %%" % (vmin, vmax), 0, 30)
    ecran.show()
