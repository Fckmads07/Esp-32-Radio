# boutons.py - push button 2 pin avec anti-rebond logiciel
#
# Cablage : une patte sur le GPIO, l'autre sur GND (Pin.PULL_UP, actif a LOW).
# Aucune attente : appuye() compare le temps avec ticks_ms() / ticks_diff().

from machine import Pin
import time
import config


class Bouton:
    def __init__(self, broche):
        self.pin = Pin(broche, Pin.IN, Pin.PULL_UP)
        self.etat_stable = self.pin.value()
        self.derniere_lecture = self.etat_stable
        self.t_changement = time.ticks_ms()

    def appuye(self, maintenant=None):
        # A appeler a chaque tour de boucle. Renvoie True une seule fois par
        # appui, quand la broche est restee a LOW pendant ANTI_REBOND_MS.
        if maintenant is None:
            maintenant = time.ticks_ms()
        lecture = self.pin.value()
        if lecture != self.derniere_lecture:
            self.derniere_lecture = lecture
            self.t_changement = maintenant
        elif (lecture != self.etat_stable and
              time.ticks_diff(maintenant, self.t_changement) >= config.ANTI_REBOND_MS):
            self.etat_stable = lecture
            return lecture == 0
        return False
