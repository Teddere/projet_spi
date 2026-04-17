# -*- coding: utf-8 -*-
"""
╔══════════════════════════════════════════════════════════════════╗
║   SIMULATEUR DE CHAMP MAGNÉTIQUE + CONTRÔLE ARDUINO — v2       ║
║   Corrections :                                                  ║
║     - Zone carte réduite à ±3 cm (lignes de champ lisibles)    ║
║     - Cadrans agrandis                                           ║
║     - Demi-cercle 0°–180° (plage réelle des servomoteurs)       ║
║                                                                  ║
║   Lancement : python simulateur_arduino_v2.py                    ║
║   Dépendances : pip install numpy matplotlib pyserial            ║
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


# ════════════════════════════════════════════════════════════════
#  BLOC 2 — BACKEND FIXE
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

# ── Zone carte réduite à ±3 cm pour des lignes de champ lisibles ──
L_ZONE   = 0.03          # ±3 cm  (était ±6 cm)
N_GRILLE = 80            # résolution (réduite pour garder les performances)
x_lin  = np.linspace(-L_ZONE, L_ZONE, N_GRILLE)
y_lin  = np.linspace(-L_ZONE, L_ZONE, N_GRILLE)
X_GRID, Y_GRID = np.meshgrid(x_lin, y_lin)

COULEURS = ["#E53935", "#43A047", "#1E88E5", "#FB8C00"]
NOMS     = ["Aimant 1\n(bas-gauche)",
            "Aimant 2\n(haut-gauche)",
            "Aimant 3\n(haut-droit)",
            "Aimant 4\n(bas-droit)"]


# ════════════════════════════════════════════════════════════════
#  BLOC 3 — CALCUL DU CHAMP
# ════════════════════════════════════════════════════════════════

def compute_B_dipole(x, y, x0, y0, m, theta):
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
    Bx_tot = np.zeros_like(X, dtype=float)
    By_tot = np.zeros_like(Y, dtype=float)
    for i, (x0, y0) in enumerate(POSITIONS_FIXES):
        Bx, By = compute_B_dipole(X, Y, x0, y0, M_FIXE, thetas[i])
        Bx_tot += np.nan_to_num(Bx)
        By_tot += np.nan_to_num(By)
    return Bx_tot, By_tot


# ════════════════════════════════════════════════════════════════
#  BLOC 4 — WIDGET DEMI-CERCLE (0°–180°)
# ════════════════════════════════════════════════════════════════
#
#  Remplace le cadran complet par un demi-cercle.
#  Les servomoteurs ne vont que de 0° à 180°, donc on limite
#  visuellement et fonctionnellement la plage à 0°–180°.
#
#  Convention : 0° = droite, 90° = haut, 180° = gauche
#  (convention mathématique standard, cohérente avec les cadrans d'avant)

class DemiCadranAngle(tk.Canvas):
    """
    Widget demi-cercle cliquable pour sélectionner un angle entre 0° et 180°.

    Le demi-cercle est dessiné sur la moitié supérieure du canvas.
    0° est à droite, 90° en haut, 180° à gauche.
    Si l'utilisateur clique en dessous du diamètre, l'angle est clampé
    à 0° ou 180° selon le côté.
    """

    RAYON  = 65    # rayon du demi-cercle (plus grand qu'avant)
    TAILLE_W = 160 # largeur du canvas
    TAILLE_H = 110 # hauteur du canvas (demi-cercle + label)

    def __init__(self, parent, couleur="#2E5FA3",
                 angle_initial=90.0, callback=None, **kwargs):
        super().__init__(parent,
                         width=self.TAILLE_W, height=self.TAILLE_H,
                         bg="#1A2B4A", highlightthickness=0,
                         **kwargs)
        self.couleur   = couleur
        self.callback  = callback
        self._angle_deg = float(np.clip(angle_initial, 0, 180))

        # Centre du demi-cercle : bas du canvas (sur le diamètre)
        self.cx = self.TAILLE_W // 2
        self.cy = self.TAILLE_H - 22   # laisse de la place pour le label en bas

        self._dessiner()
        self.bind("<Button-1>",  self._on_clic)
        self.bind("<B1-Motion>", self._on_clic)


    def _dessiner(self):
        self.delete("all")
        cx, cy, R = self.cx, self.cy, self.RAYON

        # ── Arc demi-cercle supérieur (0°→180° en convention mathématique) ──
        # create_arc : angles en degrés, 0°=Est, sens antihoraire
        self.create_arc(
            cx - R, cy - R, cx + R, cy + R,
            start=0, extent=180,
            outline=self.couleur, width=2,
            style=tk.ARC
        )

        # ── Diamètre horizontal ───────────────────────────────
        self.create_line(cx - R, cy, cx + R, cy,
                         fill=self.couleur, width=1, dash=(4, 3))

        # ── Graduations sur le demi-cercle ────────────────────
        for deg in range(0, 181, 10):
            rad = np.radians(deg)
            if deg % 30 == 0:
                r_int, ep = R - 10, 2
            else:
                r_int, ep = R - 5, 1
            x1 = cx + r_int * np.cos(rad)
            y1 = cy - r_int * np.sin(rad)   # y inversé tkinter
            x2 = cx + R * np.cos(rad)
            y2 = cy - R * np.sin(rad)
            self.create_line(x1, y1, x2, y2, fill=self.couleur, width=ep)

        # ── Labels cardinaux ──────────────────────────────────
        for deg, txt in [(0, "0°"), (90, "90°"), (180, "180°")]:
            rad = np.radians(deg)
            xL = cx + (R - 22) * np.cos(rad)
            yL = cy - (R - 22) * np.sin(rad)
            self.create_text(xL, yL, text=txt,
                             fill="#CCCCCC", font=("Helvetica", 7, "bold"))

        # ── Point central ─────────────────────────────────────
        self.create_oval(cx - 5, cy - 5, cx + 5, cy + 5,
                         fill=self.couleur, outline="")

        # ── Aiguille ──────────────────────────────────────────
        rad = np.radians(self._angle_deg)
        xA  = cx + (R - 12) * np.cos(rad)
        yA  = cy - (R - 12) * np.sin(rad)
        self.create_line(cx, cy, xA, yA,
                         fill="white", width=3,
                         arrow=tk.LAST, arrowshape=(12, 14, 5))

        # ── Zone "servo" : arc coloré indiquant l'angle choisi ──
        self.create_arc(
            cx - (R-14), cy - (R-14), cx + (R-14), cy + (R-14),
            start=0, extent=self._angle_deg,
            outline="", fill=self.couleur,
            style="pie"
        )

        # ── Valeur numérique ──────────────────────────────────
        self.create_text(cx, cy + 15,
                         text=f"{self._angle_deg:.0f}°",
                         fill="white", font=("Courier", 11, "bold"))


    def _on_clic(self, event):
        """
        Calcule l'angle depuis le clic.
        Si le clic est sous le diamètre, on le force à 0° ou 180°.
        """
        dx = event.x - self.cx
        dy = -(event.y - self.cy)   # convention mathématique (y vers le haut)

        if dy < 0:
            # Clic sous le diamètre → on force au bord le plus proche
            self._angle_deg = 0.0 if dx >= 0 else 180.0
        else:
            angle_rad = np.arctan2(dy, dx)
            self._angle_deg = float(np.clip(np.degrees(angle_rad), 0, 180))

        self._dessiner()
        if self.callback:
            self.callback()


    def get_angle_rad(self):
        return np.radians(self._angle_deg)

    def get_angle_deg(self):
        return self._angle_deg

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

    PORT_SERIE = "COM4"    # ← modifie si besoin
    BAUD_RATE  = 9600

    def __init__(self, root):
        self.root = root
        self.root.title("Simulateur champ magnétique + Contrôle Arduino — v2")
        self.root.configure(bg=self.BG_FONCE)
        self.root.resizable(True, True)

        self.arduino = None
        self._connecter_arduino()
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

        self._creer_entete()

        corps = tk.Frame(root, bg=self.BG_FONCE)
        corps.pack(fill=tk.BOTH, expand=True, padx=12, pady=6)

        self._creer_colonne_cadrans(corps)
        self._creer_colonne_droite(corps)

        self.var_statut = tk.StringVar(value="Prêt — cliquez sur un demi-cadran pour changer l'angle")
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
            print(f"⚠ Port {self.PORT_SERIE} introuvable. Ports disponibles :")
            for p in ports:
                print(f"   {p.device} — {p.description}")
            if ports:
                try:
                    self.arduino = serial.Serial(ports[0].device, self.BAUD_RATE, timeout=1)
                    time.sleep(2)
                    print(f"✓ Arduino connecté sur {ports[0].device}")
                except serial.SerialException as e:
                    print(f"✗ Impossible de se connecter : {e}")
                    self.arduino = None
            else:
                print("✗ Aucun port série trouvé — mode simulation seule")
                self.arduino = None


    def _envoyer_angles_arduino(self, angles_deg):
        """Envoie les angles directement (0°–180°) à l'Arduino dans un thread."""
        if self.arduino is None:
            return

        def _envoyer():
            for index, deg in enumerate(angles_deg):
                angle_servo = int(round(np.clip(deg, 0, 180)))
                message = f"{index},{angle_servo}\n"
                try:
                    self.arduino.write(message.encode())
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
                 text="⚡ Simulateur de champ magnétique planaire — v2",
                 font=("Helvetica", 14, "bold"),
                 bg=self.BLEU, fg=self.BLANC).pack()
        tk.Label(entete,
                 text=f"4 aimants en carré 5cm×5cm  |  m = {M_FIXE} A·m²  |  "
                      f"Angles : 0°–180° (plage servo)  |  Zone carte : ±3 cm",
                 font=("Helvetica", 9),
                 bg=self.BLEU, fg="#BBDEFB").pack()
        couleur_led = "#69F0AE" if self.arduino else "#FF5252"
        texte_conn  = (f"🔌 Arduino connecté — {self.arduino.port}"
                       if self.arduino else "⚠ Arduino non connecté — mode simulation seule")
        tk.Label(entete, text=texte_conn,
                 font=("Helvetica", 9, "bold"),
                 bg=self.BLEU, fg=couleur_led).pack(pady=(4, 0))


    def _creer_colonne_cadrans(self, parent):
        """Colonne gauche : 4 demi-cadrans en grille 2×2."""
        col_gauche = tk.Frame(parent, bg=self.BG_FONCE)
        col_gauche.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 12))

        tk.Label(col_gauche,
                 text="Angles des aimants  (0° – 180°)",
                 font=("Helvetica", 11, "bold"),
                 bg=self.BG_FONCE, fg=self.BLANC).pack(pady=(0, 4))

        tk.Label(col_gauche,
                 text="Cliquez sur le demi-cadran → angle servo envoyé à l'Arduino",
                 font=("Helvetica", 8, "italic"),
                 bg=self.BG_FONCE, fg=self.GRIS).pack(pady=(0, 8))

        grille = tk.Frame(col_gauche, bg=self.BG_FONCE)
        grille.pack()

        angles_initiaux  = [45.0, 135.0, 45.0, 135.0]   # 0–180 uniquement
        positions_grille = [(1, 0), (0, 0), (0, 1), (1, 1)]

        self.cadrans      = []
        self.labels_servo = []

        for i in range(4):
            row, col = positions_grille[i]

            cadre = tk.Frame(grille, bg=COULEURS[i], relief=tk.FLAT, bd=0)
            cadre.grid(row=row, column=col, padx=6, pady=6)

            tk.Label(cadre, text=NOMS[i],
                     font=("Helvetica", 8, "bold"),
                     bg=COULEURS[i], fg=self.BLANC,
                     padx=6, pady=3).pack(fill=tk.X)

            cadran = DemiCadranAngle(
                cadre,
                couleur       = COULEURS[i],
                angle_initial = angles_initiaux[i],
                callback      = self.calculer
            )
            cadran.pack(padx=4, pady=(4, 0))
            self.cadrans.append(cadran)

            var_servo = tk.StringVar(value=f"→ Servo : {int(angles_initiaux[i])}°")
            tk.Label(cadre, textvariable=var_servo,
                     font=("Courier", 8, "bold"),
                     bg=COULEURS[i], fg=self.BLANC, pady=3).pack()
            self.labels_servo.append(var_servo)

        # ── Boutons ───────────────────────────────────────────
        tk.Button(col_gauche,
                  text="↺  Réinitialiser les angles",
                  font=("Helvetica", 9),
                  bg="#455A64", fg=self.BLANC,
                  activebackground="#37474F",
                  relief=tk.FLAT, cursor="hand2", pady=6,
                  command=self.reinitialiser).pack(fill=tk.X, pady=(14, 4))

        tk.Button(col_gauche,
                  text="⏹  Servos à 90° (neutre)",
                  font=("Helvetica", 9),
                  bg="#B71C1C", fg=self.BLANC,
                  activebackground="#7F0000",
                  relief=tk.FLAT, cursor="hand2", pady=6,
                  command=self.reset_servos_neutre).pack(fill=tk.X, pady=4)


    def _creer_colonne_droite(self, parent):
        """Colonne droite : carte de champ (±3 cm) + résultats."""
        col_droite = tk.Frame(parent, bg=self.BG_FONCE)
        col_droite.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        tk.Label(col_droite,
                 text="Carte du champ magnétique — zone ±3 cm",
                 font=("Helvetica", 11, "bold"),
                 bg=self.BG_FONCE, fg=self.BLANC).pack(pady=(0, 4))

        # Figure un peu plus grande pour compenser la zone réduite
        self.fig, self.ax = plt.subplots(figsize=(5.5, 4.5))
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
    #  CALCUL + ENVOI
    # ────────────────────────────────────────────────────────────

    def calculer(self):
        thetas     = [c.get_angle_rad() for c in self.cadrans]
        angles_deg = [c.get_angle_deg() for c in self.cadrans]

        for i, deg in enumerate(angles_deg):
            self.labels_servo[i].set(f"→ Servo : {int(round(deg))}°")

        self._envoyer_angles_arduino(angles_deg)

        pt = np.array([[0.0]])
        Bx_c, By_c = compute_B_total(pt, pt, thetas)
        Bx = Bx_c[0, 0]
        By = By_c[0, 0]
        B_norm    = np.sqrt(Bx**2 + By**2)
        direction = np.degrees(np.arctan2(By, Bx)) % 360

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

        self._tracer_carte(thetas, Bx, By, B_norm, direction)

        etat = f"Arduino {'✓' if self.arduino else '✗ (simulation)'}"
        self.var_statut.set(
            f"{etat}  |  |B| = {B_norm*1e6:.1f} µT  |  "
            f"Direction = {direction:.1f}°  |  {orient}  |  " +
            "  ".join([f"A{i+1}={int(d)}°" for i, d in enumerate(angles_deg)])
        )


    def _tracer_carte(self, thetas, Bx_c, By_c, B_norm_c, direction_c):
        self.ax.clear()

        Bx, By = compute_B_total(X_GRID, Y_GRID, thetas)
        B_norm = np.sqrt(Bx**2 + By**2)

        self.ax.pcolormesh(X_GRID * 100, Y_GRID * 100,
                           np.log10(B_norm + 1e-20),
                           cmap='inferno', shading='auto', alpha=0.9)

        self.ax.streamplot(X_GRID * 100, Y_GRID * 100,
                           np.nan_to_num(Bx), np.nan_to_num(By),
                           color='white', linewidth=0.9,
                           density=1.8, arrowsize=1.0)

        r_cm = R * 100
        self.ax.plot([-r_cm, -r_cm,  r_cm,  r_cm, -r_cm],
                     [-r_cm,  r_cm,  r_cm, -r_cm, -r_cm],
                     '--', color='cyan', linewidth=1.0, alpha=0.6)

        for i, (x0, y0) in enumerate(POSITIONS_FIXES):
            x0_cm, y0_cm = x0 * 100, y0 * 100
            self.ax.plot(x0_cm, y0_cm, '*',
                         color=COULEURS[i], markersize=16, zorder=5)
            dx = np.cos(thetas[i]) * 0.7
            dy = np.sin(thetas[i]) * 0.7
            self.ax.annotate('', xy=(x0_cm + dx, y0_cm + dy),
                             xytext=(x0_cm, y0_cm),
                             arrowprops=dict(arrowstyle='->',
                                             color=COULEURS[i], lw=2.5),
                             zorder=6)
            self.ax.text(x0_cm + 0.2, y0_cm + 0.2,
                         f"A{i+1}", color=COULEURS[i],
                         fontsize=9, fontweight='bold', zorder=7)

        self.ax.plot(0, 0, 'w+', markersize=16, markeredgewidth=2.5, zorder=8)

        if B_norm_c > 1e-10:
            dx_res = np.cos(np.radians(direction_c)) * 0.8
            dy_res = np.sin(np.radians(direction_c)) * 0.8
            self.ax.annotate('', xy=(dx_res, dy_res), xytext=(0, 0),
                             arrowprops=dict(arrowstyle='->',
                                             color='lime', lw=3,
                                             mutation_scale=20),
                             zorder=9)
            self.ax.text(0.15, -0.6,
                         f"|B|={B_norm_c*1e6:.0f}µT",
                         color='lime', fontsize=8, fontweight='bold', zorder=9)

        # Zone réduite : ±3 cm
        lim = L_ZONE * 100
        self.ax.set_xlim(-lim, lim)
        self.ax.set_ylim(-lim, lim)
        self.ax.set_xlabel("x [cm]", color='white', fontsize=9)
        self.ax.set_ylabel("y [cm]", color='white', fontsize=9)
        self.ax.set_title("Champ magnétique — zone ±3 cm",
                           color='white', fontsize=9, pad=6)
        self.ax.tick_params(colors='white', labelsize=8)
        self.ax.set_aspect('equal')
        for spine in self.ax.spines.values():
            spine.set_edgecolor('#333333')
        self.ax.set_facecolor(self.BG_MOYEN)
        self.fig.patch.set_facecolor(self.BG_FONCE)
        self.fig.tight_layout()
        self.canvas_mpl.draw()


    def reinitialiser(self):
        for cadran, angle in zip(self.cadrans, [45.0, 135.0, 45.0, 135.0]):
            cadran.set_angle_deg(angle)
        self.calculer()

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
