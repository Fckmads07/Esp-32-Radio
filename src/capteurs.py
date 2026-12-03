# capteurs.py - Analog Rotation Sensor (volume), Photocell Sensor (mode NUIT)
# et PIR Motion Sensor (presence)
#
# Potentiometre et photoresistance en 3,3 V sur l'ADC1 (jamais 5 V).
# Chaque lecture analogique est la moyenne de ADC_NB_LECTURES mesures.

from machine import Pin, ADC
import time
import config


def creer_adc(broche):
    adc = ADC(Pin(broche))
    adc.atten(ADC.ATTN_11DB)   # pleine echelle d'environ 0 a 3,3 V
    return adc


def lire_moyenne(adc):
    total = 0
    for _ in range(config.ADC_NB_LECTURES):
        total += adc.read_u16()
    return total // config.ADC_NB_LECTURES


class Potentiometre:
    def __init__(self, broche):
        self.adc = creer_adc(broche)
        self.fraction = None

    def lire(self):
        # Renvoie la position de 0 a 1. Hysteresis : la valeur ne change que
        # si le bouton bouge d'au moins POT_HYSTERESE (volume stable au LCD).
        f = lire_moyenne(self.adc) / config.DUTY_MAX
        if f <= config.POT_HYSTERESE:
            f = 0.0
        elif f >= 1 - config.POT_HYSTERESE:
            f = 1.0
        if (self.fraction is None or f in (0.0, 1.0) or
                abs(f - self.fraction) >= config.POT_HYSTERESE):
            self.fraction = f
        return self.fraction


class Photoresistance:
    def __init__(self, broche):
        self.adc = creer_adc(broche)
        self.nuit = False
        self.luminosite = 0

    def lire_nuit(self):
        # Luminosite de 0 (noir) a 65535 ; deux seuils differents pour entrer
        # en mode NUIT et pour en sortir (hysteresis : pas de clignotement)
        valeur = lire_moyenne(self.adc)
        if config.LDR_SOMBRE_VALEUR_BASSE:
            self.luminosite = valeur
        else:
            self.luminosite = config.DUTY_MAX - valeur
        if not self.nuit and self.luminosite < config.LDR_SEUIL_BAS:
            self.nuit = True
        elif self.nuit and self.luminosite > config.LDR_SEUIL_HAUT:
            self.nuit = False
        return self.nuit


class Pir:
    def __init__(self, broche):
        self.pin = Pin(broche, Pin.IN)
        self.t_debut = time.ticks_ms()

    def en_chauffe(self, maintenant):
        return time.ticks_diff(maintenant, self.t_debut) < config.PIR_CHAUFFE_MS

    def presence(self, maintenant=None):
        # Pendant la chauffe (~60 s), la sortie n'est pas fiable : on
        # considere qu'il y a quelqu'un pour ne pas partir en VEILLE.
        if maintenant is None:
            maintenant = time.ticks_ms()
        return self.en_chauffe(maintenant) or self.pin.value() == 1
