# -*- coding: utf-8 -*-
"""
╔══════════════════════════════════════════════════════════════════╗
║   SIMULATEUR DE CHAMP MAGNÉTIQUE + CONTRÔLE ARDUINO              ║
║   Projet L3 SPI — Électromagnétisme                              ║
║                                                                  ║
║   Lancement : python simulateur_arduino.py                       ║
║   Dépendances : pip install numpy matplotlib pyserial            ║
╚══════════════════════════════════════════════════════════════════╝

STRUCTURE :
───────────
BLOC 1 → Imports
BLOC 2 → Constantes physiques et positions (BACKEND fixe)
BLOC 3 → Fonctions de calcul du champ
BLOC 4 → Widget CadranAngle (le cadran horloge cliquable)
BLOC 5 → Classe principale SimulateurApp (avec envoi Arduino)
BLOC 6 → Lancement
"""

# ════════════════════════════════════════════════════════════════
#  BLOC 1 — IMPORTS
# ════════════════════════════════════════════════════════════════

import tkinter as tk
from tkinter import ttk
import numpy as np

from matplotlib.patches import Rectangle
import matplotlib.transforms as transforms

import serial
import serial.tools.list_ports
import time
import threading
import matplotlib
matplotlib.use("TkAgg")
import matplotlib.pyplot as plt

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg


# ════════════════════════════════════════════════════════════════
#  BLOC 2 — BACKEND FIXE (positions + aimantation)
# ════════════════════════════════════════════════════════════════

R = 0.025   # demi-côté du carré = 2.5 cm

POSITIONS_FIXES = [
    (-R, -R),   # Aimant 1 — coin bas-gauche
    (-R, +R),   # Aimant 2 — coin haut-gauche
    (+R, +R),   # Aimant 3 — coin haut-droit
    (+R, -R),   # Aimant 4 — coin bas-droit
]

M_FIXE = 1.0
MU0_OVER_4PI = 1e-7

L_ZONE = 0.06
N_GRILLE = 120
x_lin = np.linspace(-L_ZONE, L_ZONE, N_GRILLE)
y_lin = np.linspace(-L_ZONE, L_ZONE, N_GRILLE)
X_GRID, Y_GRID = np.meshgrid(x_lin, y_lin)

COULEURS = ["#E53935", "#43A047", "#1E88E5", "#FB8C00"]
NOMS     = ["Aimant 1\n(bas-gauche)",
            "Aimant 2\n(haut-gauche)",
            "Aimant 3\n(haut-droit)",
            "Aimant 4\n(bas-droit)"]

# ── Conversion angle magnétique → angle servo ────────────────────
# Les servos acceptent 0°–180°. L'angle magnétique est en 0°–360°.
# On mappe 0°–360° → 0°–180° en prenant le modulo 180°.
# Tu peux adapter cette fonction selon la mécanique de tes aimants.
def angle_magnetique_vers_servo(deg_magnetique):
    """
    Convertit un angle magnétique (0–360°) en angle servo (0–180°).
    Adapte cette logique selon comment tes aimants sont montés.

    Stratégie par défaut : modulo 180° (demi-tour suffit pour inverser le pôle)
    """
    return int(round(deg_magnetique % 180))


# ════════════════════════════════════════════════════════════════
#  BLOC 3 — FONCTIONS DE CALCUL
# ════════════════════════════════════════════════════════════════

def compute_B_dipole(x, y, x0, y0, m, theta):
    """Champ d'un dipôle magnétique au point (x, y)."""
    mx = m * np.cos(theta)
    my = m * np.sin(theta)
    rx = x - x0
    ry = y - y0
    r  = np.sqrt(rx**2 + ry**2)
    r  = np.where(r < 1e-10, np.nan, r)
    m_dot_r = mx * rx + my * ry
    pre = MU0_OVER_4PI / r**5
    Bx  = pre * (3 * m_dot_r * rx - mx * r**2)
    By  = pre * (3 * m_dot_r * ry - my * r**2)
    return Bx, By


def compute_B_total(X, Y, thetas):
    """Champ total des 4 aimants par superposition."""
    Bx_tot = np.zeros_like(X, dtype=float)
    By_tot = np.zeros_like(Y, dtype=float)
    for i, (x0, y0) in enumerate(POSITIONS_FIXES):
        Bx, By = compute_B_dipole(X, Y, x0, y0, M_FIXE, thetas[i])
        Bx_tot += np.nan_to_num(Bx)
        By_tot += np.nan_to_num(By)
    return Bx_tot, By_tot


# ════════════════════════════════════════════════════════════════
#  BLOC 4 — WIDGET CADRAN HORLOGE
# ════════════════════════════════════════════════════════════════

class CadranAngle(tk.Canvas):
    """Widget cadran horloge cliquable pour sélectionner un angle."""

    RAYON  = 45
    TAILLE = 110

    def __init__(self, parent, couleur="#2E5FA3",
                 angle_initial=0.0, callback=None, **kwargs):
        super().__init__(parent,
                         width=self.TAILLE, height=self.TAILLE,
                         bg="#1A2B4A", highlightthickness=0,
                         **kwargs)
        self.couleur   = couleur
        self.callback  = callback
        self._angle_deg = angle_initial
        self.cx = self.TAILLE // 2
        self.cy = self.TAILLE // 2
        self._dessiner()
        self.bind("<Button-1>",  self._on_clic)
        self.bind("<B1-Motion>", self._on_clic)

    def _dessiner(self):
        self.delete("all")
        cx, cy, R = self.cx, self.cy, self.RAYON

        self.create_oval(cx - R, cy - R, cx + R, cy + R,
                         outline=self.couleur, width=2, fill="#0D1B2A")

        for deg in range(0, 360, 10):
            rad_deg = np.radians(deg)
            if deg % 30 == 0:
                r_int, r_ext, ep = R - 8, R, 2
            else:
                r_int, r_ext, ep = R - 4, R, 1
            x1 = cx + r_int * np.cos(rad_deg)
            y1 = cy - r_int * np.sin(rad_deg)
            x2 = cx + r_ext * np.cos(rad_deg)
            y2 = cy - r_ext * np.sin(rad_deg)
            self.create_line(x1, y1, x2, y2, fill=self.couleur, width=ep)

        for deg, txt in {0: "0°", 90: "90°", 180: "180°", 270: "270°"}.items():
            rad_deg = np.radians(deg)
            xL = cx + (R - 18) * np.cos(rad_deg)
            yL = cy - (R - 18) * np.sin(rad_deg)
            self.create_text(xL, yL, text=txt, fill="#AAAAAA", font=("Helvetica", 6))

        self.create_oval(cx - 4, cy - 4, cx + 4, cy + 4,
                         fill=self.couleur, outline="")

        rad = np.radians(self._angle_deg)
        xA = cx + (R - 10) * np.cos(rad)
        yA = cy - (R - 10) * np.sin(rad)
        self.create_line(cx, cy, xA, yA, fill=self.couleur, width=3,
                         arrow=tk.LAST, arrowshape=(10, 12, 4))

        self.create_text(cx, cy + R + 14,
                         text=f"{self._angle_deg:.0f}°",
                         fill="white", font=("Courier", 10, "bold"))

    def _on_clic(self, event):
        dx = event.x - self.cx
        dy = event.y - self.cy
        angle_rad = np.arctan2(-dy, dx)
        self._angle_deg = np.degrees(angle_rad) % 360
        self._dessiner()
        if self.callback:
            self.callback()

    def get_angle_rad(self):
        return np.radians(self._angle_deg)

    def get_angle_deg(self):
        return self._angle_deg

    def set_angle_deg(self, deg):
        self._angle_deg = deg % 360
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

    # Port série — modifie si besoin (Linux: "/dev/ttyACM0", Mac: "/dev/cu.usbmodemXXXX")
    PORT_SERIE  = "COM3"
    BAUD_RATE   = 9600

    def __init__(self, root):
        self.root = root
        self.root.title("Simulateur champ magnétique + Contrôle Arduino")
        self.root.configure(bg=self.BG_FONCE)
        self.root.resizable(True, True)

        # ── Connexion Arduino ─────────────────────────────────
        self.arduino = None          # None = pas connecté
        self._connecter_arduino()

        # ── Fermeture propre ──────────────────────────────────
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

        # ── Construction de l'interface ───────────────────────
        self._creer_entete()

        corps = tk.Frame(root, bg=self.BG_FONCE)
        corps.pack(fill=tk.BOTH, expand=True, padx=12, pady=6)

        self._creer_colonne_cadrans(corps)
        self._creer_colonne_droite(corps)

        # ── Barre de statut ───────────────────────────────────
        self.var_statut = tk.StringVar(value="Prêt — cliquez sur un cadran pour changer l'angle")
        tk.Label(root, textvariable=self.var_statut,
                 font=("Helvetica", 9), anchor='w',
                 bg=self.BG_MOYEN, fg=self.GRIS,
                 pady=5, padx=10).pack(fill=tk.X, side=tk.BOTTOM)

        # ── Calcul initial + envoi Arduino ────────────────────
        self.calculer()


    # ────────────────────────────────────────────────────────────
    #  CONNEXION ARDUINO
    # ────────────────────────────────────────────────────────────

    def _connecter_arduino(self):
        """
        Tente de se connecter à l'Arduino.
        Si le port défini est introuvable, liste les ports dispo et essaie le premier.
        """
        try:
            self.arduino = serial.Serial(self.PORT_SERIE, self.BAUD_RATE, timeout=1)
            time.sleep(2)   # attend que l'Arduino redémarre après connexion
            print(f"✓ Arduino connecté sur {self.PORT_SERIE}")
        except serial.SerialException:
            # Le port défini n'est pas disponible → on cherche automatiquement
            ports = list(serial.tools.list_ports.comports())
            print(f"⚠ Port {self.PORT_SERIE} introuvable. Ports disponibles :")
            for p in ports:
                print(f"   {p.device} — {p.description}")

            if ports:
                try:
                    self.arduino = serial.Serial(ports[0].device, self.BAUD_RATE, timeout=1)
                    time.sleep(2)
                    print(f"✓ Arduino connecté automatiquement sur {ports[0].device}")
                except serial.SerialException as e:
                    print(f"✗ Impossible de se connecter : {e}")
                    self.arduino = None
            else:
                print("✗ Aucun port série trouvé — mode simulation seule activé")
                self.arduino = None


    def _envoyer_angles_arduino(self, angles_deg):
        """
        Envoie les 4 angles aux servomoteurs via le port série.

        Format envoyé : "index,angle_servo\n"
        ex: "0,45\n" puis "1,90\n" etc.

        L'envoi se fait dans un thread séparé pour ne pas bloquer l'interface.
        """
        if self.arduino is None:
            return   # mode simulation seule, on n'envoie rien

        def _envoyer():
            for index, deg_mag in enumerate(angles_deg):
                angle_servo = angle_magnetique_vers_servo(deg_mag)
                message = f"{index},{angle_servo}\n"
                try:
                    self.arduino.write(message.encode())
                    time.sleep(0.05)   # petit délai inter-message
                except serial.SerialException as e:
                    print(f"⚠ Erreur envoi moteur {index} : {e}")

        # Thread daemon = s'arrête automatiquement quand le programme ferme
        t = threading.Thread(target=_envoyer, daemon=True)
        t.start()


    # ────────────────────────────────────────────────────────────
    #  INTERFACE
    # ────────────────────────────────────────────────────────────

    def _creer_entete(self):
        """Bandeau titre + indicateur de connexion Arduino."""
        entete = tk.Frame(self.root, bg=self.BLEU, pady=10)
        entete.pack(fill=tk.X)

        tk.Label(entete,
                 text="⚡ Simulateur de champ magnétique planaire",
                 font=("Helvetica", 14, "bold"),
                 bg=self.BLEU, fg=self.BLANC).pack()

        tk.Label(entete,
                 text=f"4 aimants en carré 5cm×5cm  |  m = {M_FIXE} A·m²  |  "
                      f"Positions fixes — seuls les angles sont modifiables",
                 font=("Helvetica", 9),
                 bg=self.BLEU, fg="#BBDEFB").pack()

        # Indicateur connexion Arduino
        if self.arduino:
            couleur_led = "#69F0AE"   # vert = connecté
            texte_conn  = f"🔌 Arduino connecté — {self.arduino.port}"
        else:
            couleur_led = "#FF5252"   # rouge = déconnecté (mode simulation)
            texte_conn  = "⚠ Arduino non connecté — mode simulation seule"

        tk.Label(entete, text=texte_conn,
                 font=("Helvetica", 9, "bold"),
                 bg=self.BLEU, fg=couleur_led).pack(pady=(4, 0))


    def _creer_colonne_cadrans(self, parent):
        """Colonne gauche : 4 cadrans en grille 2×2 + infos servo."""
        col_gauche = tk.Frame(parent, bg=self.BG_FONCE)
        col_gauche.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 12))

        tk.Label(col_gauche,
                 text="Angles des aimants",
                 font=("Helvetica", 11, "bold"),
                 bg=self.BG_FONCE, fg=self.BLANC).pack(pady=(0, 4))

        tk.Label(col_gauche,
                 text="Cliquez sur un cadran → angle envoyé à l'Arduino",
                 font=("Helvetica", 8, "italic"),
                 bg=self.BG_FONCE, fg=self.GRIS).pack(pady=(0, 8))

        # ── Grille 2×2 ────────────────────────────────────────
        grille = tk.Frame(col_gauche, bg=self.BG_FONCE)
        grille.pack()

        angles_initiaux  = [45.0, 135.0, 225.0, 315.0]
        positions_grille = [(1, 0), (0, 0), (0, 1), (1, 1)]

        self.cadrans     = []
        self.labels_servo = []   # affiche l'angle servo en temps réel

        for i in range(4):
            row, col = positions_grille[i]

            cadre = tk.Frame(grille, bg=COULEURS[i], relief=tk.FLAT, bd=0)
            cadre.grid(row=row, column=col, padx=5, pady=5)

            tk.Label(cadre, text=NOMS[i],
                     font=("Helvetica", 8, "bold"),
                     bg=COULEURS[i], fg=self.BLANC,
                     padx=6, pady=3).pack(fill=tk.X)

            cadran = CadranAngle(
                cadre,
                couleur       = COULEURS[i],
                angle_initial = angles_initiaux[i],
                callback      = self.calculer
            )
            cadran.pack(padx=4, pady=(4, 0))
            self.cadrans.append(cadran)

            # Label angle servo sous chaque cadran
            var_servo = tk.StringVar(value=f"Servo : {angle_magnetique_vers_servo(angles_initiaux[i])}°")
            lbl = tk.Label(cadre, textvariable=var_servo,
                           font=("Courier", 8),
                           bg=COULEURS[i], fg=self.BLANC, pady=2)
            lbl.pack()
            self.labels_servo.append(var_servo)

        # ── Boutons ───────────────────────────────────────────
        tk.Button(col_gauche,
                  text="↺  Réinitialiser (angles par défaut)",
                  font=("Helvetica", 9),
                  bg="#455A64", fg=self.BLANC,
                  activebackground="#37474F",
                  relief=tk.FLAT, cursor="hand2", pady=6,
                  command=self.reinitialiser).pack(fill=tk.X, pady=(12, 4))

        tk.Button(col_gauche,
                  text="⏹  Servos à 90° (position neutre)",
                  font=("Helvetica", 9),
                  bg="#B71C1C", fg=self.BLANC,
                  activebackground="#7F0000",
                  relief=tk.FLAT, cursor="hand2", pady=6,
                  command=self.reset_servos_neutre).pack(fill=tk.X, pady=4)


    def _creer_colonne_droite(self, parent):
        """Colonne droite : carte de champ + résultats numériques."""
        col_droite = tk.Frame(parent, bg=self.BG_FONCE)
        col_droite.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        tk.Label(col_droite,
                 text="Carte du champ magnétique",
                 font=("Helvetica", 11, "bold"),
                 bg=self.BG_FONCE, fg=self.BLANC).pack(pady=(0, 4))

        self.fig, self.ax = plt.subplots(figsize=(5.5, 4.2))
        self.fig.patch.set_facecolor(self.BG_FONCE)
        self.ax.set_facecolor(self.BG_MOYEN)

        self.canvas_mpl = FigureCanvasTkAgg(self.fig, master=col_droite)
        self.canvas_mpl.get_tk_widget().pack(fill=tk.BOTH, expand=True)

        ttk.Separator(col_droite, orient='horizontal').pack(fill=tk.X, pady=8)

        tk.Label(col_droite,
                 text="Champ résultant au centre (0, 0)",
                 font=("Helvetica", 11, "bold"),
                 bg=self.BG_FONCE, fg=self.BLANC).pack(pady=(0, 6))

        cadre_res = tk.Frame(col_droite, bg=self.BLEU_CLAIR, relief=tk.FLAT)
        cadre_res.pack(fill=tk.X, ipady=8, ipadx=10)

        self.var_Bx        = tk.StringVar(value="—")
        self.var_By        = tk.StringVar(value="—")
        self.var_Bnorm     = tk.StringVar(value="—")
        self.var_direction = tk.StringVar(value="—")
        self.var_orient    = tk.StringVar(value="")

        for label, var, unite, couleur in [
            ("Bx",        self.var_Bx,        "µT",  "#1565C0"),
            ("By",        self.var_By,        "µT",  "#6A1B9A"),
            ("|B| max",   self.var_Bnorm,     "µT",  "#1B5E20"),
            ("Direction", self.var_direction, "°",   "#E65100"),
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
    #  CALCUL + ENVOI ARDUINO
    # ────────────────────────────────────────────────────────────

    def calculer(self):
        """
        Appelé automatiquement à chaque clic sur un cadran.
        1. Lit les angles des cadrans
        2. Envoie les angles aux servomoteurs Arduino
        3. Calcule et affiche le champ magnétique
        """
        # ── 1. Lecture des angles ─────────────────────────────
        thetas     = [c.get_angle_rad() for c in self.cadrans]
        angles_deg = [c.get_angle_deg() for c in self.cadrans]

        # ── 2. Mise à jour labels servo + envoi Arduino ───────
        for i, deg in enumerate(angles_deg):
            servo_angle = angle_magnetique_vers_servo(deg)
            self.labels_servo[i].set(f"Servo : {servo_angle}°")

        self._envoyer_angles_arduino(angles_deg)

        # ── 3. Calcul au centre (0,0) ─────────────────────────
        pt = np.array([[0.0]])
        Bx_c, By_c = compute_B_total(pt, pt, thetas)
        Bx = Bx_c[0, 0]
        By = By_c[0, 0]

        B_norm    = np.sqrt(Bx**2 + By**2)
        direction = np.degrees(np.arctan2(By, Bx)) % 360

        # ── 4. Affichage des résultats ────────────────────────
        self.var_Bx.set(f"{Bx * 1e6:+.1f}")
        self.var_By.set(f"{By * 1e6:+.1f}")
        self.var_Bnorm.set(f"{B_norm * 1e6:.1f}")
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

        # ── 5. Carte de champ ─────────────────────────────────
        self._tracer_carte(thetas, Bx, By, B_norm, direction)

        # ── Barre de statut ───────────────────────────────────
        etat_arduino = f"Arduino {'✓' if self.arduino else '✗ (simulation)'}"
        self.var_statut.set(
            f"{etat_arduino}  |  |B| = {B_norm*1e6:.1f} µT  |  "
            f"Direction = {direction:.1f}°  |  {orient}  |  "
            "Servos : " +
            "  ".join([f"A{i+1}={angle_magnetique_vers_servo(d)}°"
                       for i, d in enumerate(angles_deg)])
        )


    def _tracer_carte(self, thetas, Bx_c, By_c, B_norm_c, direction_c):
        """Met à jour la carte de champ matplotlib."""
        self.ax.clear()

        Bx, By = compute_B_total(X_GRID, Y_GRID, thetas)
        B_norm = np.sqrt(Bx**2 + By**2)

        self.ax.pcolormesh(X_GRID * 100, Y_GRID * 100,
                           np.log10(B_norm + 1e-20),
                           cmap='inferno', shading='auto', alpha=0.9)

        self.ax.streamplot(X_GRID * 100, Y_GRID * 100,
                           np.nan_to_num(Bx), np.nan_to_num(By),
                           color='white', linewidth=0.8,
                           density=1.5, arrowsize=0.8)

        r_cm = R * 100
        self.ax.plot([-r_cm, -r_cm,  r_cm,  r_cm, -r_cm],
                     [-r_cm,  r_cm,  r_cm, -r_cm, -r_cm],
                     '--', color='white', linewidth=0.8, alpha=0.4)

        for i, (x0, y0) in enumerate(POSITIONS_FIXES):
            x0_cm, y0_cm = x0 * 100, y0 * 100

            # ── AIMANT RECTANGULAIRE ──
            largeur = 1.6   # cm
            hauteur = 0.6   # cm

            rect = Rectangle(
                (-largeur/2, -hauteur/2),
                largeur,
                hauteur,
                facecolor=COULEURS[i],
                edgecolor='white',
                linewidth=1.2
            )
            # rotation + position
            t = transforms.Affine2D() \
                .rotate(thetas[i]) \
                .translate(x0_cm, y0_cm) + self.ax.transData

            rect.set_transform(t)
            rect.set_zorder(5)

            self.ax.add_patch(rect)

            # ── flèche direction (inchangé) ──
            dx = np.cos(thetas[i]) * 1.2
            dy = np.sin(thetas[i]) * 1.2

            self.ax.annotate('', xy=(x0_cm + dx, y0_cm + dy),
                             xytext=(x0_cm, y0_cm),
                             arrowprops=dict(arrowstyle='->',
                                             color=COULEURS[i], lw=2.5),
                             zorder=6)
            self.ax.text(x0_cm + 0.4, y0_cm + 0.4,
                         f"A{i+1}", color=COULEURS[i],
                         fontsize=8, fontweight='bold', zorder=7)

        self.ax.plot(0, 0, 'w+', markersize=16, markeredgewidth=2.5, zorder=8)

        if B_norm_c > 1e-10:
            dx_res = np.cos(np.radians(direction_c)) * 1.5
            dy_res = np.sin(np.radians(direction_c)) * 1.5
            self.ax.annotate('', xy=(dx_res, dy_res), xytext=(0, 0),
                             arrowprops=dict(arrowstyle='->',
                                             color='lime', lw=3,
                                             mutation_scale=20),
                             zorder=9)
            self.ax.text(0.3, -1.2,
                         f"|B|={B_norm_c*1e6:.0f}µT",
                         color='lime', fontsize=8, fontweight='bold', zorder=9)

        self.ax.set_xlim(-L_ZONE * 100, L_ZONE * 100)
        self.ax.set_ylim(-L_ZONE * 100, L_ZONE * 100)
        self.ax.set_xlabel("x [cm]", color='white', fontsize=9)
        self.ax.set_ylabel("y [cm]", color='white', fontsize=9)
        self.ax.set_title("Champ magnétique — zone ±6 cm",
                           color='white', fontsize=9, pad=6)
        self.ax.tick_params(colors='white', labelsize=8)
        for spine in self.ax.spines.values():
            spine.set_edgecolor('#333333')
        self.ax.set_facecolor(self.BG_MOYEN)
        self.fig.patch.set_facecolor(self.BG_FONCE)
        self.fig.tight_layout()
        self.canvas_mpl.draw()


    # ────────────────────────────────────────────────────────────
    #  BOUTONS
    # ────────────────────────────────────────────────────────────

    def reinitialiser(self):
        """Remet les angles initiaux sur tous les cadrans."""
        for cadran, angle in zip(self.cadrans, [45.0, 135.0, 225.0, 315.0]):
            cadran.set_angle_deg(angle)
        self.calculer()

    def reset_servos_neutre(self):
        """Envoie 90° (position neutre) à tous les servos sans changer les cadrans."""
        if self.arduino:
            for index in range(4):
                try:
                    self.arduino.write(f"{index},90\n".encode())
                    time.sleep(0.1)
                except serial.SerialException:
                    pass
        self.var_statut.set("✓ Tous les servos remis à 90° (position neutre)")


    def on_closing(self):
        """Ferme proprement : remet les servos à 90° puis ferme la connexion."""
        self.reset_servos_neutre()
        time.sleep(0.5)   # laisse le temps d'envoyer les derniers messages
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
