# melodie.py - analyse RTTTL, liste de pistes et lecteur de notes non bloquant
#
# Format RTTTL : Titre:d=4,o=5,b=120:c,e,g,8c6,p,2g#.
#   d = duree par defaut (1, 2, 4, 8, 16, 32), o = octave par defaut,
#   b = tempo (noires par minute). Une note : [duree]nom[#][.][octave][.]
#   ou p = silence ; le point allonge la note de moitie.
#
# Un fichier .txt de melodies/ contient une melodie RTTTL. Les lignes qui
# commencent par # sont des commentaires (source, domaine public...).
#
# Utilisation dans la boucle principale (aucun sleep) :
#   lecteur = Lecteur()
#   if lecteur.charger() == 0: -> ERREUR
#   lecteur.jouer()
#   while True:
#       lecteur.regler_volume(fraction_pot, nuit)
#       if lecteur.mettre_a_jour():      # melodie finie
#           lecteur.suivante()
#           if not lecteur.jouer(): -> ERREUR

import os
import gc
import time
from machine import Pin, PWM
import config

DUREES = (1, 2, 4, 8, 16, 32)
OCTAVE_MIN = 3
OCTAVE_MAX = 8
TEMPO_MIN = 10
TEMPO_MAX = 900

# Demi-tons a partir de do
_DEMI_TONS = {
    "c": 0, "c#": 1, "d": 2, "d#": 3, "e": 4, "f": 5,
    "f#": 6, "g": 7, "g#": 8, "a": 9, "a#": 10, "b": 11, "h": 11,
}


def frequence_note(nom, octave):
    # La4 = 440 Hz ; chaque demi-ton multiplie la frequence par 2 ** (1/12)
    ecart = _DEMI_TONS[nom] - 9 + (octave - 4) * 12
    return int(440 * 2 ** (ecart / 12) + 0.5)


def _analyser_note(jeton, duree_defaut, octave_defaut, ronde_ms):
    i = 0
    while i < len(jeton) and jeton[i].isdigit():
        i += 1
    duree = int(jeton[:i]) if i else duree_defaut
    if duree not in DUREES:
        raise ValueError("duree invalide : " + jeton)
    if i >= len(jeton):
        raise ValueError("note manquante : " + jeton)

    nom = jeton[i]
    i += 1
    if i < len(jeton) and jeton[i] == "#":
        nom += "#"
        i += 1
    pointee = False
    if i < len(jeton) and jeton[i] == ".":
        pointee = True
        i += 1
    octave = octave_defaut
    if i < len(jeton) and jeton[i].isdigit():
        octave = int(jeton[i])
        i += 1
    if i < len(jeton) and jeton[i] == ".":
        pointee = True
        i += 1
    if i != len(jeton):
        raise ValueError("note invalide : " + jeton)

    duree_ms = ronde_ms // duree
    if pointee:
        duree_ms += duree_ms // 2
    if nom == "p":
        return (0, duree_ms)
    if nom not in _DEMI_TONS:
        raise ValueError("note inconnue : " + jeton)
    if not OCTAVE_MIN <= octave <= OCTAVE_MAX:
        raise ValueError("octave invalide : " + jeton)
    return (frequence_note(nom, octave), duree_ms)


def analyser_rtttl(texte):
    # Renvoie (titre, [(frequence_hz, duree_ms), ...]) ; frequence 0 = silence.
    # Leve ValueError si le texte n'est pas une melodie RTTTL valide.
    parties = texte.strip().split(":")
    if len(parties) != 3:
        raise ValueError("format attendu : titre:parametres:notes")
    titre = parties[0].strip()
    if not titre:
        raise ValueError("titre vide")

    reglages = {"d": 4, "o": 6, "b": 63}   # valeurs par defaut du format
    for parametre in parties[1].split(","):
        parametre = parametre.strip().lower()
        if not parametre:
            continue
        morceaux = parametre.split("=", 1)
        cle = morceaux[0].strip()
        valeur = morceaux[1] if len(morceaux) == 2 else ""
        if cle not in reglages:
            raise ValueError("parametre inconnu : " + parametre)
        try:
            reglages[cle] = int(valeur.strip())
        except ValueError:
            raise ValueError("parametre invalide : " + parametre)

    if reglages["d"] not in DUREES:
        raise ValueError("d invalide")
    if not OCTAVE_MIN <= reglages["o"] <= OCTAVE_MAX:
        raise ValueError("o invalide")
    if not TEMPO_MIN <= reglages["b"] <= TEMPO_MAX:
        raise ValueError("b invalide")

    ronde_ms = 240000 // reglages["b"]   # 4 noires par ronde
    notes = []
    for jeton in parties[2].split(","):
        jeton = jeton.strip().lower()
        if jeton:
            notes.append(_analyser_note(jeton, reglages["d"], reglages["o"],
                                        ronde_ms))
    if not notes:
        raise ValueError("aucune note")
    return titre, notes


def lire_fichier(chemin):
    # Leve OSError (fichier absent) ou ValueError (contenu invalide)
    with open(chemin) as fichier:
        lignes = [ligne.strip() for ligne in fichier.read().split("\n")]
    texte = "".join(l for l in lignes if l and not l.startswith("#"))
    return analyser_rtttl(texte)


def duty_volume(fraction):
    # Fraction du potentiometre (0 a 1) -> duty_u16 du buzzer, max 50 %,
    # avec une courbe de correction (l'oreille n'est pas lineaire)
    return int(config.DUTY_MAX * config.VOLUME_MAX
               * fraction ** config.VOLUME_GAMMA)


class Lecteur:
    def __init__(self, buzzer=None, del_rythme=None):
        if buzzer is None:
            buzzer = PWM(Pin(config.BROCHE_BUZZER))
            buzzer.freq(440)
        if del_rythme is None:
            del_rythme = PWM(Pin(config.BROCHE_DEL_RYTHME))
            del_rythme.freq(config.DEL_FREQ_PWM)
        self.buzzer = buzzer
        self.del_rythme = del_rythme
        self.buzzer.duty_u16(0)
        self.del_rythme.duty_u16(0)

        self.pistes = []          # [(titre, chemin), ...] validees au chargement
        self.index = 0
        self.en_lecture = False
        self.volume = 0.5         # fraction effective (apres plafond NUIT)
        self.nuit = False
        self._duty_buzzer = duty_volume(self.volume)
        self._duty_del = 0
        self._calculer_duty_del()

        self._notes = []
        self._index_note = -1
        self._fin_note = 0
        self._debut_silence = 0
        self._son_actif = False

    # --- Liste de pistes ---------------------------------------------------

    def charger(self, dossier=config.DOSSIER_MELODIES):
        # Valide chaque fichier .txt ; un fichier invalide est saute.
        # Renvoie le nombre de pistes valides (0 -> etat ERREUR).
        self.arreter_son()
        self.pistes = []
        self.index = 0
        self._notes = []
        try:
            noms = sorted(os.listdir(dossier))
        except OSError:
            print("Dossier introuvable :", dossier)
            noms = []
        for nom in noms:
            if not nom.endswith(".txt"):
                continue
            chemin = dossier + "/" + nom
            try:
                titre, _ = lire_fichier(chemin)
                self.pistes.append((titre, chemin))
            except (OSError, ValueError, MemoryError) as erreur:
                print("Melodie sautee :", chemin, "-", erreur)
            gc.collect()
        return len(self.pistes)

    @property
    def nb_pistes(self):
        return len(self.pistes)

    @property
    def numero(self):
        # Numero de piste pour le LCD (1 a nb_pistes, 0 si aucune)
        return self.index + 1 if self.pistes else 0

    @property
    def titre(self):
        return self.pistes[self.index][0] if self.pistes else ""

    @property
    def volume_pourcent(self):
        return int(self.volume * 100 + 0.5)

    def _ouvrir_piste(self):
        # Relit la piste courante ; une piste devenue illisible est retiree
        # et on passe a la suivante. False si plus aucune piste n'est lisible.
        self._notes = []
        gc.collect()
        while self.pistes:
            titre, chemin = self.pistes[self.index]
            try:
                self._notes = lire_fichier(chemin)[1]
                return True
            except (OSError, ValueError, MemoryError) as erreur:
                print("Melodie illisible, sautee :", chemin, "-", erreur)
                del self.pistes[self.index]
                if self.index >= len(self.pistes):
                    self.index = 0
        return False

    # --- Commandes ---------------------------------------------------------

    def jouer(self):
        # Joue la piste courante depuis le debut. False -> etat ERREUR.
        self.arreter_son()
        if not self._ouvrir_piste():
            self.en_lecture = False
            return False
        self._index_note = -1
        self._fin_note = time.ticks_ms()
        self.en_lecture = True
        return True

    def pause(self):
        self.en_lecture = False
        self.arreter_son()

    def reprendre(self):
        # Reprend au debut de la note interrompue. False -> etat ERREUR.
        if not self._notes:
            return self.jouer()
        self._index_note = max(-1, self._index_note - 1)
        self._fin_note = time.ticks_ms()
        self.en_lecture = True
        return True

    def suivante(self):
        return self._changer_piste(1)

    def precedente(self):
        return self._changer_piste(-1)

    def _changer_piste(self, sens):
        # Change de piste ; si une melodie jouait, la nouvelle demarre.
        if not self.pistes:
            return False
        self.index = (self.index + sens) % len(self.pistes)
        if self.en_lecture:
            return self.jouer()
        self.arreter_son()
        self._notes = []          # reprendre() demarrera la nouvelle piste
        return True

    def regler_volume(self, fraction, nuit=False):
        # fraction : position du potentiometre (0 a 1). En mode NUIT, le
        # volume est plafonne a VOLUME_NUIT et la DEL rythme est tamisee.
        fraction = min(max(fraction, 0.0), 1.0)
        if nuit:
            fraction = min(fraction, config.VOLUME_NUIT)
        if fraction == self.volume and nuit == self.nuit:
            return
        self.volume = fraction
        self.nuit = nuit
        self._duty_buzzer = duty_volume(fraction)
        self._calculer_duty_del()
        if self._son_actif:
            self.buzzer.duty_u16(self._duty_buzzer)
            self.del_rythme.duty_u16(self._duty_del)

    def _calculer_duty_del(self):
        # La DEL rythme suit le volume de la note (pleine echelle de la DEL)
        facteur = config.DEL_FACTEUR_NUIT if self.nuit else 1.0
        self._duty_del = int(config.DUTY_MAX * facteur
                             * self.volume ** config.VOLUME_GAMMA)

    def arreter_son(self):
        self.buzzer.duty_u16(0)
        self.del_rythme.duty_u16(0)
        self._son_actif = False

    def eteindre(self):
        # A appeler a l'arret du programme
        self.en_lecture = False
        self.arreter_son()
        self.buzzer.deinit()
        self.del_rythme.deinit()

    # --- Boucle principale -------------------------------------------------

    def mettre_a_jour(self, maintenant=None):
        # A appeler a chaque tour de boucle. Ne bloque jamais : on verifie
        # seulement si la note courante est finie. Renvoie True une fois,
        # quand la melodie vient de se terminer.
        if not self.en_lecture:
            return False
        if maintenant is None:
            maintenant = time.ticks_ms()

        if self._son_actif and time.ticks_diff(maintenant, self._debut_silence) >= 0:
            self.arreter_son()

        retard = time.ticks_diff(maintenant, self._fin_note)
        if retard < 0:
            return False
        if retard > config.RETARD_MAX_MS:
            self._fin_note = maintenant   # boucle trop lente : on se recale

        self._index_note += 1
        if self._index_note >= len(self._notes):
            self.en_lecture = False
            self.arreter_son()
            self._notes = []
            return True

        frequence, duree = self._notes[self._index_note]
        if frequence:
            self.buzzer.freq(frequence)
            self.buzzer.duty_u16(self._duty_buzzer)
            self.del_rythme.duty_u16(self._duty_del)
            self._son_actif = True
        else:
            self.arreter_son()
        duree_son = duree * (100 - config.ARTICULATION_POURCENT) // 100
        self._debut_silence = time.ticks_add(self._fin_note, duree_son)
        self._fin_note = time.ticks_add(self._fin_note, duree)
        return False
