# test_melodie.py - Livrable 2 : test de melodie.py (analyse RTTTL, liste de
# pistes, lecteur non bloquant, volume, DEL rythme)
#
#   mpremote connect auto fs cp -r src/. :
#   mpremote connect auto run tests/test_melodie.py
#
# Parties 1 a 3 : verifications automatiques (REUSSI / ECHEC).
# Partie 4 : a l'oreille et a l'oeil, environ 35 s :
#   - Au clair de la lune, pause de 2 s, puis reprise sur la meme note ;
#   - piste suivante (Frere Jacques), volume qui monte de 0 a 100 % ;
#   - mode NUIT : volume plafonne a 30 %, DEL rythme tamisee ;
#   - piste precedente, puis fin du test.
# La DEL rythme (GPIO 17) doit s'allumer a chaque note et suivre le volume.
# La partie 3 cree puis efface un dossier melodies_test/ dans la flash.

import os
import time
import config
from melodie import analyser_rtttl, frequence_note, Lecteur

echecs = 0


def verifier(condition, message):
    global echecs
    if condition:
        print("  ok     ", message)
    else:
        echecs += 1
        print("  ECHEC  ", message)


def boucle(lecteur, duree_ms, actions=(), enchainer=False):
    # Boucle non bloquante du test. actions : [(t_ms, fonction), ...] dans
    # l'ordre. Renvoie le nombre de melodies terminees pendant la boucle.
    actions = list(actions)
    terminees = 0
    debut = time.ticks_ms()
    while True:
        ecoule = time.ticks_diff(time.ticks_ms(), debut)
        if ecoule >= duree_ms:
            return terminees
        while actions and ecoule >= actions[0][0]:
            actions.pop(0)[1]()
        if lecteur.mettre_a_jour():
            terminees += 1
            if enchainer:
                lecteur.suivante()
                lecteur.jouer()


def partie_analyse():
    print("1. Analyse RTTTL")
    verifier(frequence_note("a", 4) == 440, "la4 = 440 Hz")
    verifier(frequence_note("c", 5) == 523, "do5 = 523 Hz")

    titre, notes = analyser_rtttl("Test:d=4,o=5,b=120:c,8e6,p,2g#.,a4")
    verifier(titre == "Test", "titre lu")
    verifier(notes == [(523, 500), (1319, 250), (0, 500), (831, 1500), (440, 500)],
             "durees, octaves, silence, diese et point : " + str(notes))
    verifier(analyser_rtttl("T:d=8,o=6,b=120:c.6")[1] == [(1047, 375)],
             "point apres l'octave")
    verifier(analyser_rtttl("T:d=8,o=6,b=120:c6.")[1] == [(1047, 375)],
             "point avant l'octave")
    verifier(analyser_rtttl("Def::c")[1] == [(1047, 952)],
             "valeurs par defaut d=4, o=6, b=63")
    verifier(analyser_rtttl(" Maj : D=8 , O=5 , B=240 : C , P ")[1]
             == [(523, 125), (0, 125)], "espaces et majuscules")

    invalides = (
        "", "Sans deux-points", ":d=4,o=5,b=120:c", "T:d=4,o=5,b=120:",
        "T:d=3,o=5,b=120:c", "T:d=4,o=9,b=120:c", "T:d=4,o=5,b=abc:c",
        "T:z=4:c", "T:d=4,o=5,b=120:x", "T:d=4,o=5,b=120:c9",
        "T:d=4,o=5,b=120:c#x", "T:d=4,o=5,b=120:p#",
    )
    for texte in invalides:
        try:
            analyser_rtttl(texte)
            verifier(False, "refuse : " + repr(texte))
        except ValueError:
            verifier(True, "refuse : " + repr(texte))


def partie_chargement(lecteur):
    print("2. Chargement de", config.DOSSIER_MELODIES)
    nombre = lecteur.charger()
    for i, (titre, chemin) in enumerate(lecteur.pistes):
        print("   {}. {:16s} {}".format(i + 1, titre, chemin))
    verifier(nombre > 0, "{} melodie(s) valide(s)".format(nombre))
    verifier(all(len(t) <= config.LCD_COLONNES for t, _ in lecteur.pistes),
             "titres de 16 caracteres ou moins (LCD)")


def partie_erreurs(lecteur):
    print("3. Fichiers invalides, fin de melodie, ERREUR")
    dossier = "melodies_test"
    fichiers = {
        "a.txt": "# court\nCourt A:d=8,o=5,b=240:c,e,g",
        "b.txt": "ceci n'est pas une melodie",
        "c.txt": "Court C:d=8,o=5,b=240:g,e,c",
    }
    try:
        os.mkdir(dossier)
    except OSError:
        pass
    try:
        for nom, texte in fichiers.items():
            with open(dossier + "/" + nom, "w") as f:
                f.write(texte)

        verifier(lecteur.charger(dossier) == 2, "fichier invalide saute")
        verifier(lecteur.titre == "Court A", "piste 1 = Court A")

        lecteur.regler_volume(0.5)
        lecteur.jouer()
        terminees = boucle(lecteur, 1500, enchainer=True)
        verifier(terminees >= 2, "fin de melodie detectee puis piste suivante"
                 " ({} fins)".format(terminees))

        lecteur.pause()
        lecteur.index = 0
        os.remove(dossier + "/a.txt")
        verifier(lecteur.jouer() and lecteur.titre == "Court C",
                 "piste devenue illisible sautee pendant la lecture")
        boucle(lecteur, 800)
        os.remove(dossier + "/c.txt")
        verifier(not lecteur.jouer() and lecteur.nb_pistes == 0,
                 "plus aucune melodie lisible -> jouer() renvoie False (ERREUR)")
    finally:
        lecteur.arreter_son()
        for nom in fichiers:
            try:
                os.remove(dossier + "/" + nom)
            except OSError:
                pass
        try:
            os.rmdir(dossier)
        except OSError:
            pass


def partie_ecoute(lecteur):
    print("4. Ecoute (environ 35 s)")
    if lecteur.charger() == 0:
        print("  ECHEC   aucune melodie dans", config.DOSSIER_MELODIES)
        return

    def afficher(message):
        return lambda: print("   {:2d}/{} {:16s} vol {:3d} % {}  {}".format(
            lecteur.numero, lecteur.nb_pistes, lecteur.titre,
            lecteur.volume_pourcent, "NUIT" if lecteur.nuit else "    ", message))

    lecteur.regler_volume(0.8)
    lecteur.jouer()
    afficher("lecture")()
    boucle(lecteur, 6000, [
        (3000, lecteur.pause), (3000, afficher("pause")),
        (5000, lecteur.reprendre), (5000, afficher("reprise")),
    ], enchainer=True)

    lecteur.suivante()
    lecteur.regler_volume(0.0)
    afficher("suivante, volume de 0 a 100 %")()
    debut = time.ticks_ms()

    def rampe(ecoule):
        lecteur.regler_volume(ecoule / 10000)

    while True:
        ecoule = time.ticks_diff(time.ticks_ms(), debut)
        if ecoule >= 10000:
            break
        rampe(ecoule)
        if lecteur.mettre_a_jour():
            lecteur.suivante()
            lecteur.jouer()
    afficher("volume 100 %")()

    lecteur.regler_volume(1.0, nuit=True)
    afficher("mode NUIT (plafond 30 %)")()
    verifier(lecteur.volume_pourcent == int(config.VOLUME_NUIT * 100),
             "volume plafonne en NUIT")
    boucle(lecteur, 6000, enchainer=True)

    lecteur.regler_volume(1.0, nuit=False)
    lecteur.precedente()
    afficher("precedente, retour au mode normal")()
    boucle(lecteur, 8000, enchainer=True)


def principal():
    lecteur = Lecteur()
    try:
        partie_analyse()
        partie_chargement(lecteur)
        partie_erreurs(lecteur)
        partie_ecoute(lecteur)
    finally:
        lecteur.eteindre()
    print("REUSSI" if echecs == 0 else "ECHEC : {} verification(s)".format(echecs))


principal()
