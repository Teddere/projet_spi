# -*- coding: utf-8 -*-
"""
╔══════════════════════════════════════════════════════════════════╗
║   SIMULATEUR DE CHAMP MAGNÉTIQUE + CONTRÔLE ARDUINO — v3       ║
║                                                                  ║
║   NOUVEAUTÉ : calcul du champ via magpylib                      ║
║   au lieu de la formule dipôle à la main.                       ║
║                                                                  ║
║   Ce que magpylib apporte :                                      ║
║     - Aimants cubiques réels (Cuboid) au lieu de dipôles        ║
║     - Physique plus précise, surtout près des aimants           ║
║     - API propre : position + rotation = orientation complète   ║
║     - Visualisation 3D bonus avec halbach.show(backend='plotly')║
║                                                                  ║
║   Dépendances :                                                  ║
║     pip install numpy matplotlib pyserial magpylib              ║
║                                                                  ║
║   Lancement : python simulateur_magpylib.py                     ║
╚══════════════════════════════════════════════════════════════════╝
"""

# ════════════════════════════════════════════════════════════════
#  BLOC 1 — IMPORTS
# ════════════════════════════════════════════════════════════════

import tkinter as tk
from tkinter import ttk
import numpy as np
import serial
import serial.tools.list_ports
import time
import threading
import matplotlib
matplotlib.use("TkAgg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

# ── magpylib : bibliothèque de calcul de champ magnétique ────────
#
#  magpylib modélise des aimants permanents réels (Cuboid, Cylinder,
#  Sphere…) et calcule le champ B en n'importe quel point de l'espace.
#
#  Avantage vs. formule dipôle à la main :
#    • Plus précis près des aimants (pas d'approximation champ lointain)
#    • Gestion native des rotations 3D (rotate_from_angax)
#    • Vectorisé : getB([liste de points]) → array (N, 3) en une passe
#
import magpylib as magpy


# ════════════════════════════════════════════════════════════════
#  BLOC 2 — CONSTANTES PHYSIQUES ET GÉOMÉTRIQUES
# ════════════════════════════════════════════════════════════════

# ── Géométrie du carré d'aimants ─────────────────────────────────
R_M   = 0.025          # demi-côté du carré en mètres (2.5 cm)
R_CM  = R_M * 100      # même chose en centimètres (2.5 cm)
#
# Les 4 aimants sont placés aux coins d'un carré 5cm × 5cm.
# On stocke les ANGLES ANGULAIRES (en degrés) de chaque coin
# pour que magpylib puisse les positionner avec rotate_from_angax.
#
#   coin bas-gauche  = 225° (ou -135°)
#   coin haut-gauche = 135°
#   coin haut-droit  =  45°
#   coin bas-droit   = -45° (ou 315°)
#
ANGLES_COINS_DEG = [225.0, 135.0, 45.0, 315.0]   # un par aimant


# ── Taille physique de chaque aimant cubique (en cm, unité magpylib) ─
DIM_AIMANT = (0.5, 0.5, 0.5)   # cube 5mm × 5mm × 5mm

# ── Polarisation initiale (vecteur unitaire selon +X avant rotation) ─
#
#  magpylib "polarisation" = direction du moment magnétique.
#  On part de (1, 0, 0) ; rotate_from_angax tournera ensuite
#  l'aimant selon l'angle choisi par l'utilisateur.
#
POL_INITIALE = (1.0, 0.0, 0.0)

# ── Grille de calcul ─────────────────────────────────────────────
L_ZONE   = 0.03         # ±3 cm en mètres
L_ZONE_CM = L_ZONE * 100   # ±3 en centimètres (pour les axes)
N_GRILLE = 60           # résolution de la grille (60×60)

x_lin  = np.linspace(-L_ZONE_CM, L_ZONE_CM, N_GRILLE)
y_lin  = np.linspace(-L_ZONE_CM, L_ZONE_CM, N_GRILLE)
X_GRID_CM, Y_GRID_CM = np.meshgrid(x_lin, y_lin)   # en cm

# ── Apparence ─────────────────────────────────────────────────────
COULEURS = ["#E53935", "#43A047", "#1E88E5", "#FB8C00"]
NOMS     = ["Aimant 1\n(bas-gauche)",
            "Aimant 2\n(haut-gauche)",
            "Aimant 3\n(haut-droit)",
            "Aimant 4\n(bas-droit)"]


# ════════════════════════════════════════════════════════════════
#  BLOC 3 — CALCUL DU CHAMP AVEC MAGPYLIB
# ════════════════════════════════════════════════════════════════

def creer_collection_aimants(angles_deg_utilisateur):
    """
    Crée une magpy.Collection de 4 aimants cubiques
    en fonction des angles choisis par l'utilisateur.

    Paramètres
    ----------
    angles_deg_utilisateur : list[float]
        Angles des aimants en degrés, entre 0° et 180°.
        Correspond à l'orientation du moment magnétique
        dans le plan XY.

    Retour
    ------
    magpy.Collection
        Collection prête à l'emploi pour getB().

    Explication de la double rotation
    ----------------------------------
    Pour placer l'aimant i :

      1. rotate_from_angax(ANGLES_COINS_DEG[i], 'z', anchor=0)
         → déplace l'aimant sur son coin du carré
           (rotation autour de l'origine = le centre)

      2. rotate_from_angax(angles_deg_utilisateur[i], 'z')
         → oriente le moment magnétique de l'aimant
           selon le choix de l'utilisateur (0°–180°)
           (rotation autour du propre centre de l'aimant)

    C'est exactement le même principe que dans le code Halbach
    de référence, mais ici les 4 positions sont fixes
    (les coins d'un carré) et seule l'orientation varie.
    """
    collection = magpy.Collection()

    for i in range(4):
            # 1. Création de l'aimant
            aimant = magpy.magnet.Cuboid(
                dimension    = DIM_AIMANT,
                polarization = POL_INITIALE,
                position     = (R_CM, 0, 0)
            )
    
            # 2. Placement au coin (Rotation autour du centre global)
            aimant.rotate_from_angax(
                angle  = ANGLES_COINS_DEG[i],
                axis   = 'z',
                anchor = 0
            )
    
            # 3. Orientation spécifique demandée :
            # On veut qu'à 90°, le Nord pointe vers le centre (soit 180° par rapport au coin).
            # L'angle de base pour pointer vers le centre depuis un coin est : ANGLES_COINS_DEG[i] + 180
            # Pour que le curseur 90° donne cet angle, on fait : (angle_utilisateur - 90)
            
            angle_final = (angles_deg_utilisateur[i] - 90) + (ANGLES_COINS_DEG[i] + 180)
    
            aimant.rotate_from_angax(
                angle = angle_final,
                axis  = 'z'
            )
    
            collection.add(aimant)
            
    return collection



def compute_B_total_magpy(X_cm, Y_cm, angles_deg):
    """
    Calcule le champ B en tous les points de la grille (X_cm, Y_cm)
    pour les angles donnés, en utilisant magpylib.

    Paramètres
    ----------
    X_cm, Y_cm : np.ndarray 2D
        Coordonnées des points d'observation, en centimètres.
    angles_deg : list[float]
        Angles des 4 aimants en degrés.

    Retour
    ------
    Bx, By : np.ndarray 2D
        Composantes du champ en Tesla.

    Note sur les unités magpylib
    ----------------------------
    magpylib travaille en :
      - Positions    : millimètres  (mais configurable)
      - Polarisation : Tesla (vecteur B_r de l'aimant)
      - Champ retourné : Tesla

    Dans notre cas on a configuré les positions en cm
    (R_CM = 2.5) et dimension en cm (0.5, 0.5, 0.5).
    magpylib est cohérent tant que toutes les longueurs
    sont dans la même unité — ce qui est notre cas.
    """
    # ── Créer la collection avec les angles courants ──────────────
    collection = creer_collection_aimants(angles_deg)

    # ── Préparer le tableau de points d'observation ───────────────
    #    magpylib attend un array (N, 3) : [x, y, z]
    #    On travaille dans le plan z=0
    X_flat = X_cm.ravel()
    Y_flat = Y_cm.ravel()
    Z_flat = np.zeros_like(X_flat)
    points = np.column_stack([X_flat, Y_flat, Z_flat])   # shape (N, 3)

    # ── Appel magpylib : une seule passe vectorisée ───────────────
    #    Retourne un array (N, 3) : [Bx, By, Bz] en Tesla
    B = collection.getB(points)   # shape (N, 3)

    # ── Extraire Bx et By, reformater en grille ───────────────────
    Bx = B[:, 0].reshape(X_cm.shape)
    By = B[:, 1].reshape(Y_cm.shape)

    return Bx, By


def compute_B_centre_magpy(angles_deg):
    """
    Calcule le champ B au point central (0, 0, 0).

    Retour
    ------
    Bx, By : float  (en Tesla)
    """
    # Créer les aimants
    collection = creer_collection_aimants(angles_deg)

    # Calcul du champ au centre
    B = collection.getB((0, 0, 0))  # peut être shape (3,) ou (1,3)

    # Assurer un format 2D (robuste)
    B = np.atleast_2d(B)

    # Retour Bx, By
    return float(B[0, 0]), float(B[0, 1])


# ════════════════════════════════════════════════════════════════
#  BLOC 4 — WIDGET DEMI-CERCLE (0°–180°)
# ════════════════════════════════════════════════════════════════

class DemiCadranAngle(tk.Canvas):
    """
    Widget demi-cercle cliquable pour sélectionner un angle entre 0° et 180°.
    0° = droite, 90° = haut, 180° = gauche (convention mathématique standard).
    """

    RAYON    = 65
    TAILLE_W = 160
    TAILLE_H = 110

    def __init__(self, parent, couleur="#2E5FA3",
                 angle_initial=90.0, callback=None, **kwargs):
        super().__init__(parent,
                         width=self.TAILLE_W, height=self.TAILLE_H,
                         bg="#1A2B4A", highlightthickness=0, **kwargs)
        self.couleur   = couleur
        self.callback  = callback
        self._angle_deg = float(np.clip(angle_initial, 0, 180))

        self.cx = self.TAILLE_W // 2
        self.cy = self.TAILLE_H - 22

        self._dessiner()
        self.bind("<Button-1>",  self._on_clic)
        self.bind("<B1-Motion>", self._on_clic)

    def _dessiner(self):
        self.delete("all")
        cx, cy, R = self.cx, self.cy, self.RAYON

        self.create_arc(cx - R, cy - R, cx + R, cy + R,
                        start=0, extent=180,
                        outline=self.couleur, width=2, style=tk.ARC)
        self.create_line(cx - R, cy, cx + R, cy,
                         fill=self.couleur, width=1, dash=(4, 3))

        for deg in range(0, 181, 10):
            rad = np.radians(deg)
            r_int = R - (10 if deg % 30 == 0 else 5)
            ep    = 2 if deg % 30 == 0 else 1
            self.create_line(cx + r_int * np.cos(rad), cy - r_int * np.sin(rad),
                             cx + R * np.cos(rad),     cy - R * np.sin(rad),
                             fill=self.couleur, width=ep)

        for deg, txt in [(0, "0°"), (90, "90°"), (180, "180°")]:
            rad = np.radians(deg)
            self.create_text(cx + (R - 22) * np.cos(rad),
                             cy - (R - 22) * np.sin(rad),
                             text=txt, fill="#CCCCCC",
                             font=("Helvetica", 7, "bold"))

        self.create_oval(cx - 5, cy - 5, cx + 5, cy + 5,
                         fill=self.couleur, outline="")

        # Secteur coloré (angle actuel)
        self.create_arc(cx - (R-14), cy - (R-14), cx + (R-14), cy + (R-14),
                        start=0, extent=self._angle_deg,
                        outline="", fill=self.couleur, style="pieslice")

        # Aiguille
        rad = np.radians(self._angle_deg)
        xA  = cx + (R - 12) * np.cos(rad)
        yA  = cy - (R - 12) * np.sin(rad)
        self.create_line(cx, cy, xA, yA, fill="white", width=3,
                         arrow=tk.LAST, arrowshape=(12, 14, 5))

        self.create_text(cx, cy + 15, text=f"{self._angle_deg:.0f}°",
                         fill="white", font=("Courier", 11, "bold"))

    def _on_clic(self, event):
        dx = event.x - self.cx
        dy = -(event.y - self.cy)
        if dy < 0:
            self._angle_deg = 0.0 if dx >= 0 else 180.0
        else:
            self._angle_deg = float(np.clip(np.degrees(np.arctan2(dy, dx)), 0, 180))
        self._dessiner()
        if self.callback:
            self.callback()

    def get_angle_rad(self):  return np.radians(self._angle_deg)
    def get_angle_deg(self):  return self._angle_deg
    def set_angle_deg(self, deg):
        self._angle_deg = float(np.clip(deg, 0, 180))
        self._dessiner()


# ════════════════════════════════════════════════════════════════
#  BLOC 5 — APPLICATION PRINCIPALE
# ════════════════════════════════════════════════════════════════

class SimulateurApp:

    BG_FONCE   = "#1A2B4A"
    BG_MOYEN   = "#0D1B2A"
    BLEU       = "#2E5FA3"
    BLEU_CLAIR = "#D6E4F7"
    BLANC      = "#FFFFFF"
    GRIS       = "#90CAF9"

    PORT_SERIE = "COM4"
    BAUD_RATE  = 9600

    def __init__(self, root):
        self.root = root
        self.root.title("Simulateur champ magnétique (magpylib) + Arduino — v3")
        self.root.configure(bg=self.BG_FONCE)
        self.root.resizable(True, True)

        self.arduino = None
        self._connecter_arduino()
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

        self._creer_entete()
        import matplotlib.pyplot as plt # Assure-toi que c'est importé
        plt.ioff()

        corps = tk.Frame(root, bg=self.BG_FONCE)
        corps.pack(fill=tk.BOTH, expand=True, padx=12, pady=6)

        self._creer_colonne_cadrans(corps)
        self._creer_colonne_droite(corps)

        self.var_statut = tk.StringVar(value="Prêt — magpylib actif")
        tk.Label(root, textvariable=self.var_statut,
                 font=("Helvetica", 9), anchor='w',
                 bg=self.BG_MOYEN, fg=self.GRIS,
                 pady=5, padx=10).pack(fill=tk.X, side=tk.BOTTOM)

        self.calculer()


    # ────────────────────────────────────────────────────────────
    #  CONNEXION ARDUINO
    # ────────────────────────────────────────────────────────────

    def _connecter_arduino(self):
        try:
            self.arduino = serial.Serial(self.PORT_SERIE, self.BAUD_RATE, timeout=1)
            time.sleep(2)
            print(f"✓ Arduino connecté sur {self.PORT_SERIE}")
        except serial.SerialException:
            ports = list(serial.tools.list_ports.comports())
            if ports:
                try:
                    self.arduino = serial.Serial(ports[0].device, self.BAUD_RATE, timeout=1)
                    time.sleep(2)
                    print(f"✓ Arduino connecté sur {ports[0].device}")
                except serial.SerialException:
                    self.arduino = None
            else:
                print("✗ Aucun port série — mode simulation seule")
                self.arduino = None

    def _envoyer_angles_arduino(self, angles_deg):
        if self.arduino is None:
            return
        def _envoyer():
            for index, deg in enumerate(angles_deg):
                msg = f"{index},{int(round(np.clip(deg, 0, 180)))}\n"
                try:
                    self.arduino.write(msg.encode())
                    time.sleep(0.05)
                except serial.SerialException as e:
                    print(f"⚠ Erreur envoi moteur {index} : {e}")
        threading.Thread(target=_envoyer, daemon=True).start()


    # ────────────────────────────────────────────────────────────
    #  INTERFACE
    # ────────────────────────────────────────────────────────────

    def _creer_entete(self):
        entete = tk.Frame(self.root, bg=self.BLEU, pady=10)
        entete.pack(fill=tk.X)
        tk.Label(entete,
                 text="⚡ Simulateur de champ magnétique planaire — v3 (magpylib)",
                 font=("Helvetica", 14, "bold"),
                 bg=self.BLEU, fg=self.BLANC).pack()
        tk.Label(entete,
                 text="Aimants Cuboid réels  |  Calcul via magpylib.getB()  |  "
                      "Angles : 0°–180° (plage servo)  |  Zone : ±3 cm",
                 font=("Helvetica", 9),
                 bg=self.BLEU, fg="#BBDEFB").pack()
        couleur_led = "#69F0AE" if self.arduino else "#FF5252"
        texte_conn  = (f"🔌 Arduino connecté — {self.arduino.port}"
                       if self.arduino else "⚠ Arduino non connecté — mode simulation seule")
        tk.Label(entete, text=texte_conn, font=("Helvetica", 9, "bold"),
                 bg=self.BLEU, fg=couleur_led).pack(pady=(4, 0))

    def _creer_colonne_cadrans(self, parent):
        col = tk.Frame(parent, bg=self.BG_FONCE)
        col.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 12))

        tk.Label(col, text="Angles des aimants  (0° – 180°)",
                 font=("Helvetica", 11, "bold"),
                 bg=self.BG_FONCE, fg=self.BLANC).pack(pady=(0, 4))
        tk.Label(col, text="Cliquez → angle envoyé à l'Arduino via magpylib",
                 font=("Helvetica", 8, "italic"),
                 bg=self.BG_FONCE, fg=self.GRIS).pack(pady=(0, 8))

        grille = tk.Frame(col, bg=self.BG_FONCE)
        grille.pack()

        angles_initiaux  = [90.0, 90.0, 90.0, 90.0] 
        #doit correspondre aux angles_initiaux mis sur le code arduino
        positions_grille = [(1, 0), (0, 0), (0, 1), (1, 1)]

        self.cadrans      = []
        self.labels_servo = []

        for i in range(4):
            row, col_g = positions_grille[i]
            cadre = tk.Frame(grille, bg=COULEURS[i], relief=tk.FLAT, bd=0)
            cadre.grid(row=row, column=col_g, padx=6, pady=6)
            tk.Label(cadre, text=NOMS[i], font=("Helvetica", 8, "bold"),
                     bg=COULEURS[i], fg=self.BLANC, padx=6, pady=3).pack(fill=tk.X)
            cadran = DemiCadranAngle(cadre, couleur=COULEURS[i],
                                     angle_initial=angles_initiaux[i],
                                     callback=self.calculer)
            cadran.pack(padx=4, pady=(4, 0))
            self.cadrans.append(cadran)
            var = tk.StringVar(value=f"→ Servo : {int(angles_initiaux[i])}°")
            tk.Label(cadre, textvariable=var, font=("Courier", 8, "bold"),
                     bg=COULEURS[i], fg=self.BLANC, pady=3).pack()
            self.labels_servo.append(var)


        tk.Button(col, text="⏹  Servos à 90° (neutre)",
                  font=("Helvetica", 9), bg="#B71C1C", fg=self.BLANC,
                  activebackground="#7F0000", relief=tk.FLAT,
                  cursor="hand2", pady=6,
                  command=self.reset_servos_neutre).pack(fill=tk.X, pady=4)

    def _creer_colonne_droite(self, parent):
        col = tk.Frame(parent, bg=self.BG_FONCE)
        col.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        tk.Label(col, text="Carte du champ magnétique — zone ±3 cm",
                 font=("Helvetica", 11, "bold"),
                 bg=self.BG_FONCE, fg=self.BLANC).pack(pady=(0, 4))

        self.fig, self.ax = plt.subplots(figsize=(5.5, 4.5))
        self.fig.patch.set_facecolor(self.BG_FONCE)
        self.ax.set_facecolor(self.BG_MOYEN)

        self.canvas_mpl = FigureCanvasTkAgg(self.fig, master=col)
        self.canvas_mpl.get_tk_widget().pack(fill=tk.BOTH, expand=True)

        ttk.Separator(col, orient='horizontal').pack(fill=tk.X, pady=8)

        tk.Label(col, text="Champ résultant au centre (0, 0)",
                 font=("Helvetica", 11, "bold"),
                 bg=self.BG_FONCE, fg=self.BLANC).pack(pady=(0, 6))

        cadre_res = tk.Frame(col, bg=self.BLEU_CLAIR, relief=tk.FLAT)
        cadre_res.pack(fill=tk.X, ipady=8, ipadx=10)

        self.var_Bx        = tk.StringVar(value="—")
        self.var_By        = tk.StringVar(value="—")
        self.var_Bnorm     = tk.StringVar(value="—")
        self.var_direction = tk.StringVar(value="—")
        self.var_orient    = tk.StringVar(value="")

        for label, var, unite, couleur in [
            ("Bx",        self.var_Bx,        "T",  "#1565C0"),
            ("By",        self.var_By,        "T",  "#6A1B9A"),
            ("|B| max",   self.var_Bnorm,     "T",  "#1B5E20"),
            ("Direction", self.var_direction, "°",  "#E65100"),
        ]:
            ligne = tk.Frame(cadre_res, bg=self.BLEU_CLAIR)
            ligne.pack(fill=tk.X, padx=15, pady=3)
            tk.Label(ligne, text=f"{label} =",
                     font=("Helvetica", 11, "bold"),
                     bg=self.BLEU_CLAIR, fg="#1A2B4A",
                     width=11, anchor='e').pack(side=tk.LEFT)
            tk.Label(ligne, textvariable=var,
                     font=("Courier", 12, "bold"),
                     bg=self.BLEU_CLAIR, fg=couleur,
                     width=14, anchor='e').pack(side=tk.LEFT)
            tk.Label(ligne, text=f"  {unite}",
                     font=("Helvetica", 10),
                     bg=self.BLEU_CLAIR, fg="#555555").pack(side=tk.LEFT)

        tk.Label(cadre_res, textvariable=self.var_orient,
                 font=("Helvetica", 9, "italic"),
                 bg=self.BLEU_CLAIR, fg="#555555").pack(pady=(2, 4))


    # ────────────────────────────────────────────────────────────
    #  CALCUL + TRACÉ + ENVOI
    # ────────────────────────────────────────────────────────────

    def calculer(self):
        angles_deg = [c.get_angle_deg() for c in self.cadrans]

        for i, deg in enumerate(angles_deg):
            self.labels_servo[i].set(f"→ Servo : {int(round(deg))}°")

        self._envoyer_angles_arduino(angles_deg)

        # ── Champ au centre via magpylib ──────────────────────────
        Bx, By = compute_B_centre_magpy(angles_deg)
        B_norm    = np.sqrt(Bx**2 + By**2)
        direction = np.degrees(np.arctan2(By, Bx)) % 360

        # Valeurs en Tesla (magpylib retourne des Tesla)
        self.var_Bx.set(f"{Bx:+.4f}")
        self.var_By.set(f"{By:+.4f}")
        self.var_Bnorm.set(f"{B_norm:.4f}")
        self.var_direction.set(f"{direction:.1f}")

        if   direction < 22.5  or direction >= 337.5: orient = "→  Est"
        elif direction < 67.5:                         orient = "↗️  Nord-Est"
        elif direction < 112.5:                        orient = "↑  Nord"
        elif direction < 157.5:                        orient = "↖️  Nord-Ouest"
        elif direction < 202.5:                        orient = "←  Ouest"
        elif direction < 247.5:                        orient = "↙️  Sud-Ouest"
        elif direction < 292.5:                        orient = "↓  Sud"
        else:                                          orient = "↘️  Sud-Est"
        self.var_orient.set(f"Le champ au centre pointe vers {orient}")

        self._tracer_carte(angles_deg, Bx, By, B_norm, direction)

        etat = f"Arduino {'✓' if self.arduino else '✗ (sim)'}"
        self.var_statut.set(
            f"{etat}  |  |B| = {B_norm:.4f} T  |  "
            f"Dir = {direction:.1f}°  |  {orient}  |  " +
            "  ".join([f"A{i+1}={int(d)}°" for i, d in enumerate(angles_deg)])
        )

    def _tracer_carte(self, angles_deg, Bx_c, By_c, B_norm_c, direction_c):
        self.ax.clear()

        # ── Calcul du champ sur toute la grille via magpylib ──────
        Bx, By = compute_B_total_magpy(X_GRID_CM, Y_GRID_CM, angles_deg)
        B_norm = np.sqrt(Bx**2 + By**2)

        # Carte de couleur (log-scale pour mieux voir les variations)
        self.ax.pcolormesh(X_GRID_CM, Y_GRID_CM,
                           np.log10(B_norm + 1e-20),
                           cmap='inferno', shading='auto', alpha=0.9)

        # Lignes de champ
        self.ax.streamplot(X_GRID_CM, Y_GRID_CM,
                           np.nan_to_num(Bx), np.nan_to_num(By),
                           color='white', linewidth=0.9,
                           density=1.8, arrowsize=1.0)

        # Carré des aimants
        self.ax.plot([-R_CM, -R_CM,  R_CM,  R_CM, -R_CM],
                     [-R_CM,  R_CM,  R_CM, -R_CM, -R_CM],
                     '--', color='cyan', linewidth=1.0, alpha=0.6)

        # ── Positions des aimants (recalculées depuis ANGLES_COINS_DEG) ─
        for i in range(4):
            rad_coin = np.radians(ANGLES_COINS_DEG[i])
            x0 = R_CM * np.cos(rad_coin)
            y0 = R_CM * np.sin(rad_coin)

            self.ax.plot(x0, y0, '*', color=COULEURS[i], markersize=16, zorder=5)

 # --- À REMPLACER dans _tracer_carte ---
            # Flèche d'orientation de l'aimant (doit suivre la même logique que le calcul)
            angle_fleche_deg = (angles_deg[i] - 90) + (ANGLES_COINS_DEG[i] + 180)
            rad_fleche = np.radians(angle_fleche_deg)
            
            dx = np.cos(rad_fleche) * 0.7
            dy = np.sin(rad_fleche) * 0.7
            # --------------------------------------
            self.ax.annotate('', xy=(x0 + dx, y0 + dy), xytext=(x0, y0),
                             arrowprops=dict(arrowstyle='->', color=COULEURS[i], lw=2.5),
                             zorder=6)
            self.ax.text(x0 + 0.2, y0 + 0.2, f"A{i+1}",
                         color=COULEURS[i], fontsize=9, fontweight='bold', zorder=7)

        # Centre
        self.ax.plot(0, 0, 'w+', markersize=16, markeredgewidth=2.5, zorder=8)

        if B_norm_c > 1e-10:
            dx_res = np.cos(np.radians(direction_c)) * 0.8
            dy_res = np.sin(np.radians(direction_c)) * 0.8
            self.ax.annotate('', xy=(dx_res, dy_res), xytext=(0, 0),
                             arrowprops=dict(arrowstyle='->', color='lime',
                                             lw=3, mutation_scale=20), zorder=9)
            self.ax.text(0.15, -0.6, f"|B|={B_norm_c:.3f} T",
                         color='lime', fontsize=8, fontweight='bold', zorder=9)

        self.ax.set_xlim(-L_ZONE_CM, L_ZONE_CM)
        self.ax.set_ylim(-L_ZONE_CM, L_ZONE_CM)
        self.ax.set_xlabel("x [cm]", color='white', fontsize=9)
        self.ax.set_ylabel("y [cm]", color='white', fontsize=9)
        self.ax.set_title("Champ magnétique (magpylib Cuboid) — zone ±3 cm",
                          color='white', fontsize=9, pad=6)
        self.ax.tick_params(colors='white', labelsize=8)
        self.ax.set_aspect('equal')
        for spine in self.ax.spines.values():
            spine.set_edgecolor('#333333')
        self.ax.set_facecolor(self.BG_MOYEN)
        self.fig.patch.set_facecolor(self.BG_FONCE)
        self.fig.tight_layout()
        self.canvas_mpl.draw()

    # ────────────────────────────────────────────────────────────
    #  ACTIONS UTILITAIRES
    # ────────────────────────────────────────────────────────────
        
    def reset_servos_neutre(self):
        if self.arduino:
            for index in range(4):
                try:
                    self.arduino.write(f"{index},90\n".encode())
                    time.sleep(0.1)
                except serial.SerialException:
                    pass
        for c in self.cadrans:
            c.set_angle_deg(90)
        self.calculer()
        self.var_statut.set("✓ Tous les servos remis à 90°")
        

    def on_closing(self):
        self.reset_servos_neutre()
        time.sleep(0.5)
        if self.arduino:
            self.arduino.close()
        self.root.destroy()


# ════════════════════════════════════════════════════════════════
#  BLOC 6 — LANCEMENT
# ════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    root = tk.Tk()
    app  = SimulateurApp(root)
    root.mainloop()