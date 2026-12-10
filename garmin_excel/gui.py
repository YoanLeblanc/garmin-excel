"""Fenêtre de l'appli « Excel vers Garmin »."""

from __future__ import annotations

import queue
import sys
import threading
import tkinter as tk
import traceback
from datetime import date, datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from .excel import read_workbook
from .garmin import (JOURS, TOLERANCE_ALLURE_S, GarminService, app_dir, friendly_error,
                     planned_date, to_garmin_json, workout_name)
from .seance import describe_session, fmt_duration

TITLE = "Excel vers Garmin"
IS_MAC = sys.platform == "darwin"
FONT = "Helvetica Neue" if IS_MAC else "Segoe UI"
SIZE = 13 if IS_MAC else 10  # le Mac compte les tailles de police plus petites
DEFAULT_DAYS = {1: 1, 2: 3, 3: 6}  # mardi, jeudi, dimanche
CHECK, UNCHECK = "☑", "☐"


def log_error(exc: BaseException) -> None:
    try:
        with open(app_dir() / "erreurs.log", "a", encoding="utf-8") as f:
            f.write(f"\n--- {datetime.now():%Y-%m-%d %H:%M:%S}\n")
            f.write("".join(traceback.format_exception(exc)))
    except OSError:
        pass


class LoginDialog(tk.Toplevel):
    def __init__(self, master):
        super().__init__(master)
        self.title("Connexion à Garmin Connect")
        self.resizable(False, False)
        self.transient(master)
        self.result = None
        frm = ttk.Frame(self, padding=16)
        frm.pack(fill="both", expand=True)
        ttk.Label(frm, text="Adresse e-mail du compte Garmin :").grid(row=0, column=0, sticky="w")
        self.email = ttk.Entry(frm, width=36)
        self.email.grid(row=1, column=0, sticky="we", pady=(2, 10))
        ttk.Label(frm, text="Mot de passe Garmin :").grid(row=2, column=0, sticky="w")
        self.password = ttk.Entry(frm, width=36, show="•")
        self.password.grid(row=3, column=0, sticky="we", pady=(2, 10))
        ttk.Label(frm, foreground="#555", wraplength=300, justify="left",
                  text="Le mot de passe n'est pas enregistré : seule la connexion est "
                       "mémorisée sur cet ordinateur pour ne pas avoir à le retaper.").grid(
            row=4, column=0, sticky="w", pady=(0, 10))
        btns = ttk.Frame(frm)
        btns.grid(row=5, column=0, sticky="e")
        ttk.Button(btns, text="Annuler", command=self.destroy).pack(side="right")
        ttk.Button(btns, text="Se connecter", command=self._ok).pack(side="right", padx=6)
        self.bind("<Return>", lambda e: self._ok())
        self.bind("<Escape>", lambda e: self.destroy())
        self.email.focus_set()
        self.grab_set()

    def _ok(self):
        email, pwd = self.email.get().strip(), self.password.get()
        if not email or not pwd:
            messagebox.showwarning(TITLE, "Remplis l'adresse e-mail et le mot de passe.", parent=self)
            return
        self.result = (email, pwd)
        self.destroy()


class App:
    def __init__(self, root: tk.Tk, initial_file: str | None = None):
        self.root = root
        self.sessions = []
        self.checked: dict[str, bool] = {}
        self.garmin = GarminService()
        self.events: queue.Queue = queue.Queue()
        self.busy = False

        root.title(TITLE)
        w = min(1050, root.winfo_screenwidth() - 40)
        h = min(780, root.winfo_screenheight() - 80)
        root.geometry(f"{w}x{h}+{max((root.winfo_screenwidth() - w) // 2, 0)}+10")
        root.minsize(760, 520)
        if not IS_MAC:  # sur Mac, le thème natif « aqua » est déjà le bon
            try:
                ttk.Style().theme_use("vista")
            except tk.TclError:
                pass
        style = ttk.Style()
        style.configure("Big.TButton", font=(FONT, SIZE + 1, "bold"), padding=8)
        style.configure("Step.TLabel", font=(FONT, SIZE + 1, "bold"))

        main = ttk.Frame(root, padding=12)
        main.pack(fill="both", expand=True)

        # --- 1. Fichier
        ttk.Label(main, text="1. Choisis le fichier Excel des séances", style="Step.TLabel").pack(anchor="w")
        row = ttk.Frame(main)
        row.pack(fill="x", pady=(4, 6))
        ttk.Button(row, text="Choisir le fichier…", command=self.choose_file).pack(side="left")
        self.file_label = ttk.Label(row, text="Aucun fichier choisi", foreground="#555")
        self.file_label.pack(side="left", padx=10)

        opts = ttk.Frame(main)
        opts.pack(fill="x", pady=(0, 6))
        self.day_vars = {}
        for n in (1, 2, 3):
            ttk.Label(opts, text=f"Séance {n} le").pack(side="left")
            var = tk.StringVar(value=JOURS[DEFAULT_DAYS[n]])
            cb = ttk.Combobox(opts, textvariable=var, values=JOURS, width=9, state="readonly")
            cb.pack(side="left", padx=(4, 14))
            cb.bind("<<ComboboxSelected>>", lambda e: self.refresh_table())
            self.day_vars[n] = var
        ttk.Label(opts, text="Séances sans date : le").pack(side="left")
        self.free_date = tk.StringVar(value=date.today().strftime("%d/%m/%Y"))
        ent = ttk.Entry(opts, textvariable=self.free_date, width=11)
        ent.pack(side="left", padx=(4, 0))
        ent.bind("<FocusOut>", lambda e: self.refresh_table())
        ent.bind("<Return>", lambda e: self.refresh_table())

        # Le bas de la fenêtre est placé avant le tableau pour toujours rester visible.
        foot = ttk.Frame(main)
        foot.pack(side="bottom", fill="x")

        # --- Tableau + détail
        mid = ttk.PanedWindow(main, orient="horizontal")
        mid.pack(fill="both", expand=True, pady=4)
        left = ttk.Frame(mid)
        cols = ("send", "date", "name", "duree", "etat")
        self.tree = ttk.Treeview(left, columns=cols, show="headings", selectmode="browse")
        for c, label, w, anchor in (("send", "Envoyer", 64, "center"), ("date", "Date", 120, "w"),
                                    ("name", "Nom dans Garmin", 260, "w"),
                                    ("duree", "Durée ≈", 70, "center"), ("etat", "État", 120, "w")):
            self.tree.heading(c, text=label)
            self.tree.column(c, width=w, anchor=anchor, stretch=(c == "name"))
        sb = ttk.Scrollbar(left, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="left", fill="y")
        self.tree.tag_configure("warn", foreground="#b00020")
        self.tree.tag_configure("off", foreground="#888")
        self.tree.bind("<Button-1>", self.on_click)
        self.tree.bind("<space>", lambda e: self.toggle(self.tree.focus()))
        self.tree.bind("<<TreeviewSelect>>", lambda e: self.show_detail())
        mid.add(left, weight=3)

        right = ttk.Frame(mid)
        ttk.Label(right, text="Ce qui sera sur la montre :").pack(anchor="w")
        # Couleurs fixées : lisible aussi quand le Mac est en mode sombre.
        self.detail = tk.Text(right, wrap="word", width=40, font=(FONT, SIZE),
                              relief="flat", background="#f7f7f7", foreground="#111111",
                              padx=8, pady=6)
        self.detail.pack(fill="both", expand=True)
        self.detail.tag_configure("warn", foreground="#b00020")
        self.detail.tag_configure("muted", foreground="#666")
        self.detail.tag_configure("bold", font=(FONT, SIZE, "bold"))
        self.detail.configure(state="disabled")
        mid.add(right, weight=2)

        sel = ttk.Frame(foot)
        sel.pack(fill="x")
        ttk.Button(sel, text="Tout cocher", command=lambda: self.set_all(True)).pack(side="left")
        ttk.Button(sel, text="Tout décocher", command=lambda: self.set_all(False)).pack(side="left", padx=6)
        self.count_label = ttk.Label(sel, text="")
        self.count_label.pack(side="left", padx=10)

        # --- 2. Compte
        ttk.Separator(foot).pack(fill="x", pady=8)
        ttk.Label(foot, text="2. Connecte-toi à Garmin Connect", style="Step.TLabel").pack(anchor="w")
        acc = ttk.Frame(foot)
        acc.pack(fill="x", pady=(4, 6))
        self.login_btn = ttk.Button(acc, text="Se connecter…", command=self.ask_login)
        self.login_btn.pack(side="left")
        self.logout_btn = ttk.Button(acc, text="Se déconnecter", command=self.logout)
        self.account_label = ttk.Label(acc, text="Vérification de la connexion…", foreground="#555")
        self.account_label.pack(side="left", padx=10)

        # --- 3. Envoi
        ttk.Label(foot, text="3. Envoie les séances cochées", style="Step.TLabel").pack(anchor="w", pady=(6, 0))
        bottom = ttk.Frame(foot)
        bottom.pack(fill="x", pady=(4, 0))
        self.send_btn = ttk.Button(bottom, text="Envoyer vers Garmin Connect", style="Big.TButton",
                                   command=self.send)
        self.send_btn.pack(side="left")
        self.progress = ttk.Progressbar(bottom, mode="determinate", length=220)
        self.progress.pack(side="left", padx=12)
        self.status = ttk.Label(bottom, text="", wraplength=520, justify="left")
        self.status.pack(side="left", fill="x", expand=True)

        root.after(100, self.poll_events)
        self.run_bg(self._resume, self._after_resume)
        if initial_file:
            root.after(200, lambda: self.load_file(initial_file))
        self.update_buttons()

    # ------------------------------------------------------------------ fond
    def run_bg(self, work, done=None):
        def target():
            try:
                result = work()
                self.events.put(("done", done, result))
            except BaseException as exc:  # noqa: BLE001
                log_error(exc)
                self.events.put(("error", None, exc))
        threading.Thread(target=target, daemon=True).start()

    def poll_events(self):
        try:
            while True:
                kind, fn, payload = self.events.get_nowait()
                if kind == "done" and fn:
                    fn(payload)
                elif kind == "error":
                    self.busy = False
                    self.update_buttons()
                    self.set_status(friendly_error(payload), error=True)
                    messagebox.showerror(TITLE, friendly_error(payload))
                elif kind == "call":
                    fn(payload)
        except queue.Empty:
            pass
        self.root.after(100, self.poll_events)

    def set_status(self, text, error=False):
        self.status.configure(text=text, foreground="#b00020" if error else "")

    # ---------------------------------------------------------------- fichier
    def choose_file(self):
        path = filedialog.askopenfilename(
            title="Choisir le fichier Excel des séances",
            filetypes=[("Fichiers Excel", "*.xlsx *.xlsm"), ("Tous les fichiers", "*.*")])
        if path:
            self.load_file(path)

    def load_file(self, path):
        try:
            sessions = read_workbook(path)
        except PermissionError:
            messagebox.showerror(TITLE, "Le fichier est ouvert dans Excel ou protégé.\n"
                                        "Ferme-le dans Excel puis réessaie.")
            return
        except Exception as exc:  # noqa: BLE001
            log_error(exc)
            messagebox.showerror(TITLE, "Impossible de lire ce fichier.\n"
                                        "Vérifie que c'est bien un fichier Excel (.xlsx).\n\n"
                                        f"Détail : {exc}")
            return
        if not sessions:
            messagebox.showwarning(TITLE, "Aucune séance trouvée dans ce fichier.\n\n"
                                          "Il faut une colonne dont le titre commence par "
                                          "« séance » (séance 1, séance 2…), ou une cellule "
                                          "qui décrit une séance.")
            return
        self.sessions = sessions
        self.file_label.configure(text=Path(path).name, foreground="")
        today = date.today()
        self.checked = {}
        for i, s in enumerate(sessions):
            when = self.date_of(s)
            self.checked[str(i)] = s.ok and (when is None or when >= today)
        self.refresh_table()
        children = self.tree.get_children()
        if children:
            self.tree.yview_moveto(0)
            self.tree.selection_set(children[0])
            self.tree.focus(children[0])
        bad = sum(1 for s in sessions if not s.ok)
        msg = f"{len(sessions)} séance(s) trouvée(s)."
        if bad:
            msg += f" {bad} séance(s) en rouge contiennent une ligne non comprise : elles sont décochées."
        past = sum(1 for i, s in enumerate(sessions) if s.ok and not self.checked[str(i)])
        if past:
            msg += f" {past} séance(s) déjà passée(s) sont décochées."
        self.set_status(msg)

    def days(self):
        return {n: JOURS.index(v.get()) for n, v in self.day_vars.items()}

    def parsed_free_date(self):
        txt = self.free_date.get().strip()
        if not txt:
            return None
        for fmt in ("%d/%m/%Y", "%d/%m/%y", "%d-%m-%Y", "%Y-%m-%d"):
            try:
                return datetime.strptime(txt, fmt).date()
            except ValueError:
                pass
        return None

    def date_of(self, s):
        return planned_date(s, self.days(), self.parsed_free_date())

    def refresh_table(self):
        sel = self.tree.selection()
        self.tree.delete(*self.tree.get_children())
        for i, s in enumerate(self.sessions):
            when = self.date_of(s)
            date_txt = f"{JOURS[when.weekday()][:3]}. {when:%d/%m/%Y}" if when else "(sans date)"
            etat = "OK" if s.ok else "⚠ à vérifier"
            on = self.checked.get(str(i), False)
            tags = ("warn",) if not s.ok else (() if on else ("off",))
            self.tree.insert("", "end", iid=str(i), tags=tags, values=(
                CHECK if on else UNCHECK, date_txt, workout_name(s),
                fmt_duration(round(s.estimated_s() / 60) * 60), etat))
        if sel and self.tree.exists(sel[0]):
            self.tree.selection_set(sel[0])
        n = sum(1 for v in self.checked.values() if v)
        self.count_label.configure(text=f"{n} séance(s) cochée(s) sur {len(self.sessions)}")
        self.update_buttons()

    def on_click(self, event):
        if self.tree.identify_region(event.x, event.y) != "cell":
            return
        iid = self.tree.identify_row(event.y)
        if iid and self.tree.identify_column(event.x) == "#1":
            self.toggle(iid)

    def toggle(self, iid):
        if not iid:
            return
        s = self.sessions[int(iid)]
        if not self.checked.get(iid) and not s.ok:
            if not messagebox.askyesno(TITLE, "Cette séance contient une ligne que l'appli n'a pas "
                                              "comprise (voir à droite).\nL'envoyer quand même sans "
                                              "cette ligne ?"):
                return
        self.checked[iid] = not self.checked.get(iid, False)
        self.refresh_table()

    def set_all(self, value):
        for i, s in enumerate(self.sessions):
            self.checked[str(i)] = value and s.ok
        self.refresh_table()

    def show_detail(self):
        sel = self.tree.selection()
        self.detail.configure(state="normal")
        self.detail.delete("1.0", "end")
        if sel:
            s = self.sessions[int(sel[0])]
            self.detail.insert("end", workout_name(s) + "\n", "bold")
            when = self.date_of(s)
            self.detail.insert("end", (f"Le {JOURS[when.weekday()]} {when:%d/%m/%Y}" if when
                                       else "Sans date : rangée dans « Entraînements »") + "\n\n", "muted")
            for n in s.notes:
                self.detail.insert("end", f"Note : {n}\n", "muted")
            for line in describe_session(s):
                self.detail.insert("end", line + "\n")
            for w in s.warnings:
                self.detail.insert("end", "\n⚠ " + w, "warn")
            self.detail.insert("end", "\n\nTexte de l'Excel (" + s.cell + ") :\n", "muted")
            self.detail.insert("end", s.source_text, "muted")
        self.detail.configure(state="disabled")

    # ---------------------------------------------------------------- compte
    def _resume(self):
        if self.garmin.resume():
            return self.garmin.display_name() or "compte Garmin"
        return None

    def _after_resume(self, name):
        self.set_account(name)

    def set_account(self, name):
        if name:
            self.account_label.configure(text=f"Connecté : {name}", foreground="#1b7f3b")
            self.login_btn.pack_forget()
            self.logout_btn.pack(side="left", before=self.account_label)
        else:
            self.account_label.configure(text="Non connecté", foreground="#555")
            self.logout_btn.pack_forget()
            self.login_btn.pack(side="left", before=self.account_label)
        self.update_buttons()

    def ask_mfa_threadsafe(self):
        """Appelé par la connexion (en arrière-plan) si Garmin demande un code."""
        box = {}
        ready = threading.Event()

        def ask(_):
            from tkinter import simpledialog
            box["code"] = simpledialog.askstring(
                TITLE, "Garmin t'a envoyé un code de vérification (e-mail ou SMS).\n"
                       "Saisis-le ici :", parent=self.root)
            ready.set()

        self.events.put(("call", ask, None))
        ready.wait()
        code = (box.get("code") or "").strip()
        if not code:
            raise RuntimeError("Code de vérification non saisi.")
        return code

    def ask_login(self):
        dlg = LoginDialog(self.root)
        self.root.wait_window(dlg)
        if not dlg.result:
            return
        email, pwd = dlg.result
        self.busy = True
        self.update_buttons()
        self.set_status("Connexion à Garmin Connect…")

        def work():
            self.garmin.login(email, pwd, self.ask_mfa_threadsafe)
            return self.garmin.display_name() or email

        def done(name):
            self.busy = False
            self.set_account(name)
            self.set_status("Connexion réussie. Elle est mémorisée sur cet ordinateur.")

        self.run_bg(work, done)

    def logout(self):
        if messagebox.askyesno(TITLE, "Se déconnecter de Garmin sur cet ordinateur ?"):
            self.garmin.logout()
            self.set_account(None)

    def update_buttons(self):
        connected = self.garmin.api is not None
        n = sum(1 for v in self.checked.values() if v)
        self.send_btn.configure(state="normal" if connected and n and not self.busy else "disabled")
        self.login_btn.configure(state="disabled" if self.busy else "normal")

    # ----------------------------------------------------------------- envoi
    def send(self):
        todo = [(i, s) for i, s in enumerate(self.sessions) if self.checked.get(str(i))]
        if not todo:
            return
        txt = self.free_date.get().strip()
        if txt and self.parsed_free_date() is None and any(s.week_start is None for _, s in todo):
            messagebox.showwarning(TITLE, "La date « séances sans date » n'est pas valide.\n"
                                          "Écris-la comme 15/12/2026, ou vide la case.")
            return
        if not messagebox.askyesno(TITLE, f"Envoyer {len(todo)} séance(s) vers Garmin Connect ?"):
            return
        self.busy = True
        self.update_buttons()
        self.progress.configure(maximum=len(todo), value=0)
        self.set_status("Vérification des séances déjà présentes dans Garmin…")
        days, free = self.days(), self.parsed_free_date()
        jobs = [(i, s, to_garmin_json(s, TOLERANCE_ALLURE_S), planned_date(s, days, free))
                for i, s in todo]

        def check():
            return self.garmin.existing_names()

        self.run_bg(check, lambda existing: self._send_jobs(jobs, existing))

    def _send_jobs(self, jobs, existing):
        dupes = [j for j in jobs if j[2]["workoutName"] in existing]
        if dupes:
            again = messagebox.askyesno(
                TITLE, f"{len(dupes)} séance(s) portent déjà le même nom dans Garmin Connect "
                       f"(envoyées une fois déjà ?).\n\n"
                       "Oui : les envoyer quand même (elles seront en double).\n"
                       "Non : ne pas les renvoyer.")
            if not again:
                jobs = [j for j in jobs if j[2]["workoutName"] not in existing]
        skipped = 0 if not dupes else len(dupes) - sum(1 for j in jobs if j in dupes)
        if not jobs:
            self.busy = False
            self.update_buttons()
            self.set_status("Rien à envoyer : toutes les séances cochées sont déjà dans Garmin.")
            return
        self.progress.configure(maximum=len(jobs), value=0)

        def work():
            sent, failures = [], []
            for k, (i, s, workout, when) in enumerate(jobs, 1):
                self.events.put(("call", lambda p: (self.progress.configure(value=p[0]),
                                                    self.set_status(p[1])),
                                 (k - 1, f"Envoi {k}/{len(jobs)} : {workout['workoutName']}")))
                try:
                    self.garmin.send(workout, when)
                    sent.append(i)
                except Exception as exc:  # noqa: BLE001
                    log_error(exc)
                    failures.append((workout["workoutName"], friendly_error(exc)))
                    if "Connexion refusée" in failures[-1][1] or "trop d'essais" in failures[-1][1]:
                        break
            return sent, failures

        def done(result):
            sent, failures = result
            self.busy = False
            self.progress.configure(value=len(jobs))
            for i in sent:
                self.checked[str(i)] = False
            self.refresh_table()
            msg = f"{len(sent)} séance(s) envoyée(s) dans Garmin Connect."
            if skipped:
                msg += f" {skipped} déjà présente(s), non renvoyée(s)."
            if failures:
                msg += f"\n{len(failures)} échec(s) :\n" + "\n".join(f"• {n} : {e}" for n, e in failures[:5])
                messagebox.showwarning(TITLE, msg)
            else:
                messagebox.showinfo(TITLE, msg + "\n\nElles sont dans le calendrier Garmin Connect. "
                                                 "Synchronise ta montre (appli Garmin Connect sur le "
                                                 "téléphone) pour les y retrouver.")
            self.set_status(msg.split("\n")[0], error=bool(failures))

        self.run_bg(work, done)


def main():
    initial = sys.argv[1] if len(sys.argv) > 1 else None
    root = tk.Tk()
    App(root, initial)
    root.mainloop()


if __name__ == "__main__":
    main()
