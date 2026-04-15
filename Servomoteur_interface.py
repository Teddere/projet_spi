import tkinter as tk
from tkinter import ttk
import serial
import time

# On configure chaque moteur avec son nom et son angle de départ (90° = position centrale)
moteurs = [
    {'nom': 'Moteur 1', 'angle': 90},
    {'nom': 'Moteur 2', 'angle': 90},
    {'nom': 'Moteur 3', 'angle': 90},
    {'nom': 'Moteur 4', 'angle': 90},
]

DUREE_SESSION = 90  # durée en secondes avant fermeture automatique


# ============================================================
# INTERFACE
# ============================================================

class ApplicationServos:

    def __init__(self, root):
        self.root = root
        self.root.title("Contrôle Servomoteurs")  # titre de la fenêtre
        self.root.geometry("500x580")             # largeur x hauteur en pixels

        # Connexion à l'Arduino — bloque 2s le temps que la carte démarre
        self.arduino = serial.Serial("COM3", 9600, timeout=1)
        time.sleep(2)

        # Copie de la liste globale pour ne pas modifier l'original
        # self. rend la liste accessible depuis toutes les méthodes de la classe
        self.moteurs = [m.copy() for m in moteurs]

        # Quand l'utilisateur clique sur ❌, on appelle on_closing (fermeture propre)
        # sans ça tkinter ferme brutalement sans fermer le port série
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

        # Timestamp de démarrage — sert à calculer le temps restant
        self.temps_depart = time.time()


        # ---------- Cadre principal ----------
        # Boîte invisible qui contient tous les widgets
        # fill="both" + expand=True = occupe toute la fenêtre
        main_frame = ttk.Frame(root, padding=20)
        main_frame.pack(fill="both", expand=True)


        # ---------- Titre et explication ----------
        titre = ttk.Label(main_frame, text="Contrôle des Servomoteurs", font=("Arial", 14, "bold"))
        titre.pack(pady=(0, 5))  # 0px au-dessus, 5px en dessous

        explication = ttk.Label(
            main_frame,
            text="Déplace le slider pour envoyer l'angle en temps réel.\n0° = position minimale   180° = position maximale",
            justify="center"
        )
        explication.pack(pady=(0, 15))  # 15px en dessous pour espacer des sliders


        # ---------- Sliders ----------
        self.scales = []  # liste qui stocke les 4 sliders pour y accéder plus tard (ex: reset)

        # enumerate() donne l'index i (0,1,2,3) ET le dictionnaire m en même temps
        for i, m in enumerate(self.moteurs):

            # LabelFrame = boîte avec un titre sur le bord (ici le nom du moteur)
            frame = ttk.LabelFrame(main_frame, text=m['nom'], padding=10)
            frame.pack(fill="x", pady=6)  # fill="x" = s'étire sur toute la largeur

            scale = tk.Scale(
                frame,
                from_=0,       # valeur minimale
                to=180,        # valeur maximale → remplace ton if 0 <= angle <= 180
                orient="horizontal",
                resolution=1,  # pas de 1 degré
                length=380,    # longueur visuelle du slider en pixels
                # command= appelle send_angle à chaque mouvement
                # idx=i capture l'index au moment de la création (crucial en boucle)
                # sans idx=i, tous les sliders utiliseraient i=3 (dernier de la boucle)
                command=lambda value, idx=i: self.send_angle(idx, value)
            )
            scale.set(m['angle'])      # positionne le curseur à 90° au démarrage
            scale.pack()               # affiche le slider dans le frame
            self.scales.append(scale)  # sauvegarde le slider dans la liste


        # ---------- Boutons ----------
        buttons_frame = ttk.Frame(main_frame)
        buttons_frame.pack(fill="x", pady=15)

        # command= reçoit une référence à la fonction, sans parenthèses
        # avec parenthèses, la fonction s'exécuterait immédiatement au démarrage
        btn_reset = ttk.Button(buttons_frame, text="Réinitialiser (90°)", command=self.reset_angles)
        btn_reset.pack(fill="x", pady=4)


        # ---------- Label d'état ----------
        # Affiche les angles actuels de chaque moteur, mis à jour après chaque envoi
        self.status_label = ttk.Label(
            main_frame,
            text="Prêt.",
            font=("Consolas", 10),
            justify="left"
        )
        self.status_label.pack(anchor="w", pady=(5, 0))  # anchor="w" = aligné à gauche

        # ---------- Label countdown ----------
        # Affiche le temps restant avant fermeture automatique
        self.countdown_label = ttk.Label(
            main_frame,
            text="",
            font=("Consolas", 10, "bold"),
            foreground="red",
            justify="left"
        )
        self.countdown_label.pack(anchor="w", pady=(5, 0))

        # Démarre le compte à rebours — after() est la façon tkinter de faire une boucle
        # sans bloquer l'interface (contrairement à time.sleep)
        self.update_countdown()


    # --------------------------------------------------------
    # MÉTHODES
    # --------------------------------------------------------

    def send_angle(self, index, value):
        """Appelée automatiquement à chaque mouvement de slider."""
        angle = int(float(value))             # le slider renvoie un float, on convertit en int
        self.moteurs[index]['angle'] = angle  # on met à jour la valeur en mémoire

        # On envoie "index,angle\n" ex: "2,45\n" → moteur 3 à 45°
        # L'Arduino sait ainsi quel moteur bouger sans toucher aux autres
        message = str(index) + ',' + str(angle) + '\n'
        self.arduino.write(message.encode())  # encode() convertit le texte en bytes
        time.sleep(0.1)                       # petit délai pour stabiliser la communication

        self.update_status()  # on rafraîchit l'affichage des angles


    def reset_angles(self):
        """Remet tous les sliders à 90°."""
        for scale in self.scales:
            scale.set(90)  # .set() met à jour le curseur ET déclenche command= automatiquement
                           # donc send_angle est appelée → pas besoin d'envoyer manuellement


    def update_status(self):
        """Met à jour le label d'état avec les angles actuels de tous les moteurs."""
        texte = "Angles envoyés :\n"
        for m in self.moteurs:
            # :<10 = aligne le nom sur 10 caractères à gauche
            # :>3  = aligne l'angle sur 3 caractères à droite
            texte += f"  {m['nom']:<10} : {m['angle']:>3}°\n"
        self.status_label.config(text=texte)  # .config() met à jour le texte affiché


    def update_countdown(self):
        """Compte à rebours affiché — appelée toutes les secondes via after()."""
        temps_ecoule = time.time() - self.temps_depart       # secondes écoulées depuis le démarrage
        temps_restant = DUREE_SESSION - int(temps_ecoule)    # secondes restantes

        if temps_restant <= 0:
            # Temps écoulé → on ferme proprement
            self.on_closing()
        else:
            # Met à jour l'affichage du compte à rebours
            self.countdown_label.config(text=f"⏱ Fermeture automatique dans : {temps_restant}s")
            # after(1000, ...) = rappelle update_countdown dans 1000ms (1 seconde)
            # c'est la façon tkinter de faire une boucle sans bloquer l'interface
            self.root.after(1000, self.update_countdown)


    def on_closing(self):
        """Ferme proprement la connexion série avant de quitter."""
        # Remet tous les moteurs à 90° avant de fermer
        # on envoie directement sans passer par les sliders
        for index in range(len(self.moteurs)):
            message = str(index) + ',' + '90' + '\n'
            self.arduino.write(message.encode())
            time.sleep(0.1)  # délai pour que l'Arduino ait le temps de traiter chaque message

        self.arduino.close()  # ferme le port série
        self.root.destroy()   # ferme la fenêtre tkinter


# ============================================================
# LANCEMENT — remplace tout ton ancien bloc while True
# ============================================================

if __name__ == "__main__":
    root = tk.Tk()
    app = ApplicationServos(root)
    root.mainloop()  # démarre la boucle tkinter (remplace ton while True)