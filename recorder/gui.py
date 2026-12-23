# Musik-Recorder
# Copyright © by eMBeOeL 2026 – unterstützt von Vibe. Alle Rechte vorbehalten.
# Nicht autorisiertes Kopieren, Verändern oder Weiterverbreiten ist untersagt.
"""Tkinter-GUI: Tab "Aufnahme" (Loopback + Wartemodus) und Tab "Bearbeitung"."""


def run():
    import logging
    import queue
    import subprocess
    import tempfile
    import threading
    import time
    import tkinter as tk
    from pathlib import Path
    from tkinter import filedialog, messagebox, ttk

    import numpy as np

    from . import capture, editor, lyricsync_launcher, tags_lookup, updater
    from . import __version__ as app_version

    class App(tk.Tk):
        def __init__(self):
            super().__init__()
            self.title(f"Musik-Recorder {app_version}")
            self.geometry("900x880")
            self.minsize(800, 720)
            self._set_icon()

            self.events = queue.Queue()
            self.recorder = capture.LoopbackRecorder(self.events)
            self.audio = None
            self.audio_path = None
            self.sel_start = 0.0
            self.sel_end = 0.0

            self.status = tk.StringVar(value="Bereit.")
            self.time_var = tk.StringVar(value="00:00")
            self.duration_var = tk.StringVar(value="")
            self._state = "idle"
            self._got_wave = False
            self.level_var = tk.DoubleVar(value=-60.0)
            self.meter_var = tk.DoubleVar(value=0.0)
            self.state_var = tk.StringVar(value="idle")

            notebook = ttk.Notebook(self)
            self.notebook = notebook
            notebook.pack(fill="both", expand=True, padx=8, pady=8)
            self.tab_rec = ttk.Frame(notebook)
            self.tab_edit = ttk.Frame(notebook)
            notebook.add(self.tab_rec, text="Aufnahme")
            notebook.add(self.tab_edit, text="Bearbeitung")

            # Wichtig: Statusleiste ZUERST packen, damit sie garantiert am
            # unteren Fensterrand innerhalb des Fensters liegt (sonst
            # verdraengt der hohe Notebook-Inhalt den Update-Button nach
            # unter die Fensterkante und er ist unanklickbar).
            self._build_statusbar()
            self._build_rec_tab()
            self._build_edit_tab()
            self._tag_memory = self._load_tag_memory()
            self.after(80, self._poll_events)
            self.after(1500, self._auto_start_monitor)

        def _tag_memory_path(self):
            return Path.home() / ".musik-recorder-tags.json"

        def _load_tag_memory(self):
            try:
                import json
                data = json.loads(self._tag_memory_path().read_text("utf-8"))
                if isinstance(data, dict):
                    data.setdefault("genres", [])
                    return data
            except Exception:
                pass
            return {"genres": []}

        def _remember_tags(self, tags):
            import json
            memory = self._tag_memory
            for key in ("artist", "album", "year", "comment"):
                if tags.get(key):
                    memory[key] = tags[key]
            genre = (tags.get("genre") or "").strip()
            if genre:
                memory["genre"] = genre
                genres = memory.setdefault("genres", [])
                if genre not in genres:
                    genres.append(genre)
                    del genres[:-25]
            try:
                self._tag_memory_path().write_text(
                    json.dumps(memory, ensure_ascii=False, indent=1), "utf-8")
            except Exception:
                pass

        def _auto_start_monitor(self):
            if not capture.HAS_SOUNDCARD:
                self.status.set("Hinweis: 'soundcard' fehlt – Überwachung kann "
                                "nicht automatisch starten.")
                return
            self.refresh_devices(keep_selection=True)
            if not self._devices:
                self.status.set("Hinweis: kein Aufnahmegerät gefunden – "
                                "Überwachung bitte manuell starten.")
                return
            self.start_wait()
            self.status.set("Überwachung läuft – Aufnahme beginnt, sobald Musik spielt.")

        def _set_icon(self):
            icon_path = Path(__file__).resolve().parent.parent / "assets" / "icon.png"
            if not icon_path.exists():
                return
            try:
                self._icon = tk.PhotoImage(file=icon_path)
                self.iconphoto(True, self._icon)
            except Exception:
                pass

        # ---------- Aufnahme-Tab ----------

        def _make_scrollable(self, parent):
            """Legt einen scrollbaren Innenrahmen an (gegen Abschneiden)."""
            canvas = tk.Canvas(parent, highlightthickness=0)
            vsb = ttk.Scrollbar(parent, orient="vertical", command=canvas.yview)
            canvas.configure(yscrollcommand=vsb.set)
            canvas.pack(side="left", fill="both", expand=True)
            vsb.pack(side="right", fill="y")
            inner = ttk.Frame(canvas)
            inner_id = canvas.create_window((0, 0), window=inner, anchor="nw")
            inner.bind("<Configure>",
                       lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
            canvas.bind("<Configure>",
                        lambda e: canvas.itemconfigure(inner_id, width=e.width))
            def wheel(event):
                delta = -1 if getattr(event, "delta", 0) > 0 or getattr(event, "num", 0) == 4 else 1
                canvas.yview_scroll(delta, "units")
            def bind_wheel(_event=None):
                canvas.bind_all("<Button-4>", wheel)
                canvas.bind_all("<Button-5>", wheel)
                canvas.bind_all("<MouseWheel>", wheel)
            def unbind_wheel(_event=None):
                canvas.unbind_all("<Button-4>")
                canvas.unbind_all("<Button-5>")
                canvas.unbind_all("<MouseWheel>")
            canvas.bind("<Enter>", bind_wheel)
            canvas.bind("<Leave>", unbind_wheel)
            return inner

        def _build_rec_tab(self):
            frame = self._make_scrollable(self.tab_rec)
            frame.columnconfigure(1, weight=1)

            ttk.Label(frame, text="Ausgabegerät (Loopback):").grid(
                row=0, column=0, sticky="w", padx=8, pady=(12, 4))
            self.device_box = ttk.Combobox(frame, state="readonly", width=55)
            self.device_box.grid(row=0, column=1, sticky="we", padx=8, pady=(12, 4))
            ttk.Button(frame, text="Geräte neu laden",
                       command=self.refresh_devices).grid(
                row=0, column=2, padx=8, pady=(12, 4))

            ttk.Label(frame, text="Ordner:").grid(row=1, column=0, sticky="w", padx=8)
            self.dir_var = tk.StringVar(value=str(Path.home() / "Musik"))
            ttk.Entry(frame, textvariable=self.dir_var).grid(
                row=1, column=1, sticky="we", padx=8)
            ttk.Button(frame, text="…", width=3,
                       command=self.choose_dir).grid(row=1, column=2, padx=8)

            opts = ttk.LabelFrame(frame, text="Wartemodus")
            opts.grid(row=2, column=0, columnspan=3, sticky="we", padx=8, pady=10)
            opts.columnconfigure(1, weight=1)

            self.wait_mode = tk.BooleanVar(value=True)
            ttk.Checkbutton(opts, text="Aufnahme erst starten, wenn Musik läuft",
                            variable=self.wait_mode).grid(
                row=0, column=0, columnspan=3, sticky="w", padx=8, pady=4)

            ttk.Label(opts, text="Schwellwert (dB):").grid(row=1, column=0, sticky="w", padx=8)
            self.threshold = tk.DoubleVar(value=-40.0)
            ttk.Scale(opts, from_=-60, to=-10, variable=self.threshold,
                      command=lambda _e: self._update_threshold_label()).grid(
                row=1, column=1, sticky="we", padx=8)
            self.threshold_label = ttk.Label(opts, text="-40 dB", width=8)
            self.threshold_label.grid(row=1, column=2, padx=8)

            ttk.Label(opts, text="Stille-Zeit bis Stop (s):").grid(row=2, column=0, sticky="w", padx=8)
            self.silence = tk.DoubleVar(value=3.0)
            ttk.Spinbox(opts, from_=0.5, to=30, increment=0.5,
                        textvariable=self.silence, width=6).grid(row=2, column=1, sticky="w", padx=8)

            settings = ttk.Frame(frame)
            settings.grid(row=3, column=0, columnspan=3, sticky="we", padx=8, pady=2)
            ttk.Label(settings, text="Abtastrate:").pack(side="left")
            self.samplerate = tk.IntVar(value=48000)
            ttk.Combobox(settings, textvariable=self.samplerate, state="readonly",
                         values=[44100, 48000, 96000], width=7).pack(side="left", padx=(2, 12))
            ttk.Label(settings, text="Kanäle:").pack(side="left")
            self.channels = tk.StringVar(value="Auto")
            ttk.Combobox(settings, textvariable=self.channels, state="readonly",
                         values=["Auto", "1", "2"], width=6).pack(side="left", padx=(2, 12))
            ttk.Label(settings, text="Qualität:").pack(side="left")
            self.quality_box = ttk.Combobox(settings, state="readonly", width=16,
                                            values=["Gut (16 bit)", "Sehr gut (24 bit)"])
            self.quality_box.current(1)
            self.quality_box.pack(side="left", padx=2)

            gainrow = ttk.Frame(frame)
            gainrow.grid(row=4, column=0, columnspan=3, sticky="we", padx=8, pady=2)
            ttk.Label(gainrow, text="Aufnahme-Pegel (dB):").pack(side="left")
            self.gain = tk.DoubleVar(value=0.0)
            self.gain_scale = ttk.Scale(gainrow, from_=-20, to=20,
                                        variable=self.gain,
                                        command=lambda _e: self._update_gain_label())
            self.gain_scale.pack(side="left", fill="x", expand=True, padx=(8, 8))
            self.gain_label = ttk.Label(gainrow, text="0 dB", width=6)
            self.gain_label.pack(side="left")

            checks = ttk.Frame(frame)

            checks.grid(row=5, column=0, columnspan=3, sticky="we", padx=8, pady=2)
            self.continue_after_track = tk.BooleanVar(value=True)
            ttk.Checkbutton(checks, text="Nach Liedende: im Wartemodus weiter warten",
                            variable=self.continue_after_track).pack(side="left", padx=(0, 12))
            self.normalize_rec = tk.BooleanVar(value=True)
            ttk.Checkbutton(checks, text="Lautstärke angleichen (−1 dB)",
                            variable=self.normalize_rec).pack(side="left")
            update_btn2 = ttk.Button(checks, text="Update prüfen",
                                     command=self.check_update)
            update_btn2.pack(side="left", padx=(16, 0))
            self._update_buttons.append(update_btn2)

            buttons = ttk.Frame(frame)
            buttons.grid(row=6, column=0, columnspan=3, pady=8)
            self.start_btn = ttk.Button(buttons, text="Überwachung starten (Wartemodus)",
                                        command=self.start_wait)
            self.start_btn.pack(side="left", padx=4)
            self.rec_btn = ttk.Button(buttons, text="Sofort aufnehmen",
                                      command=self.start_now)
            self.rec_btn.pack(side="left", padx=4)
            self.stop_btn = ttk.Button(buttons, text="Stop",
                                       command=self.stop_rec, state="disabled")
            self.stop_btn.pack(side="left", padx=4)

            meter = ttk.LabelFrame(frame, text="Pegel")
            meter.grid(row=7, column=0, columnspan=3, sticky="we", padx=8, pady=4)
            meter.columnconfigure(0, weight=1)
            self.meter_bar = ttk.Progressbar(meter, maximum=60,
                                             variable=self.meter_var)
            self.meter_bar.pack(fill="x", padx=8, pady=8)

            live = ttk.LabelFrame(frame, text="Live-Wellenform")
            live.grid(row=8, column=0, columnspan=3, sticky="we", padx=8, pady=4)
            live.columnconfigure(0, weight=1)
            self.live_canvas = tk.Canvas(live, bg="#222831", height=200)
            self._live_hint()
            self.live_canvas.grid(row=0, column=0, sticky="we", padx=8, pady=(4, 2))
            ttk.Label(live, text="Aufnahmezeit:").grid(
                row=1, column=0, sticky="w", padx=8, pady=(0, 4))
            ttk.Label(live, textvariable=self.time_var, font=("TkDefaultFont", 12, "bold")).grid(
                row=1, column=0, sticky="e", padx=8, pady=(0, 4))
            ttk.Label(live, text="Gesamtdauer:").grid(
                row=2, column=0, sticky="w", padx=8, pady=(0, 4))
            ttk.Label(live, textvariable=self.duration_var,
                      font=("TkDefaultFont", 10, "bold"), foreground="#f6ad55").grid(
                row=2, column=0, sticky="e", padx=8, pady=(0, 4))

            listbtns = ttk.Frame(frame)
            listbtns.grid(row=9, column=0, columnspan=3, sticky="we", padx=8, pady=(8, 2))
            ttk.Label(listbtns, text="Aufnahmen:").pack(side="left")
            ttk.Button(listbtns, text="Auswahl im Editor öffnen",
                       command=self._open_selected).pack(side="left", padx=6)
            ttk.Button(listbtns, text="Auswahl löschen",
                       command=self.delete_selected).pack(side="left", padx=(0, 6))
            ttk.Button(listbtns, text="Liste leeren (Dateien bleiben)",
                       command=self.clear_list).pack(side="left")

            self.file_list = tk.Listbox(frame, height=5)
            self.file_list.grid(row=10, column=0, columnspan=3, sticky="wes",
                                padx=8, pady=(2, 4))
            frame.rowconfigure(10, weight=1)
            self.file_list.bind("<Double-1>", self._open_selected)

            self.refresh_devices()
            self._update_threshold_label()
            self.after(1500, self._log_ui_state)

        def _log_ui_state(self):
            log = logging.getLogger(__name__)
            self.update_idletasks()
            log.info("UI-Diagnose: Bildschirm %dx%d, Fenster %dx%d (gemappt=%s)",
                     self.winfo_screenwidth(), self.winfo_screenheight(),
                     self.winfo_width(), self.winfo_height(), self.winfo_ismapped())
            widgets = [
                ("pegel", getattr(self, "meter_bar", None)),
                ("live-wellenform", getattr(self, "live_canvas", None)),
                ("aufnahmezeit", getattr(self, "time_var", None)),
                ("gesamtdauer", getattr(self, "duration_var", None)),
                ("dateiliste", getattr(self, "file_list", None)),
                ("update-button", getattr(self, "update_btn", None)),
                ("qualitaet", getattr(self, "quality_box", None)),
            ]
            for name, widget in widgets:
                if widget is None:
                    log.info("UI-Diagnose: %s FEHLT (nicht erstellt)", name)
                    continue
                if hasattr(widget, "winfo_ismapped"):
                    rel_y = widget.winfo_rooty() - self.winfo_rooty()
                    log.info("UI-Diagnose: %s sichtbar=%s groesse=%dx%d y=%d "
                             "(fensterrelativ)",
                             name, widget.winfo_ismapped(), widget.winfo_width(),
                             widget.winfo_height(), rel_y)
                else:
                    log.info("UI-Diagnose: %s vorhanden (Wert=%r)",
                             name, widget.get())

        def _update_threshold_label(self):
            if hasattr(self, "threshold_label"):
                self.threshold_label.config(text=f"{self.threshold.get():.0f} dB")

        def _update_gain_label(self):
            if hasattr(self, "gain_label"):
                self.gain_label.config(text=f"{self.gain.get():+.0f} dB")

        def _audio_duration_text(self, path):
            try:
                from mutagen import File as mutagen_file
                info = mutagen_file(str(path))
                if info is None or info.info.length <= 0:
                    return ""
                secs = int(round(info.info.length))
                return f"{secs // 60}:{secs % 60:02d}"
            except Exception:
                return ""

        def _live_hint(self, text=None):
            self.live_canvas.delete("all")
            self.live_canvas.update_idletasks()
            w = max(self.live_canvas.winfo_width(), 400)
            h = max(self.live_canvas.winfo_height(), 180)
            self.live_canvas.create_text(
                w // 2, h // 2, fill="#8a93a5",
                text=text or "Während der Aufnahme erscheint hier die Wellenform",
                font=("TkDefaultFont", 11))

        def refresh_devices(self, keep_selection=False):
            previous = self.device_box.get() if keep_selection else None
            devices = capture.list_output_devices()
            self._devices = devices
            names = [name for _id, name, _ch in devices] or \
                    ["(keine Loopback-Geräte gefunden)"]
            self.device_box["values"] = names
            if devices:
                target = None
                def_id, def_name = capture.default_output()
                if def_id is not None:
                    for i, (d_id, _n, _c) in enumerate(devices):
                        if d_id == def_id:
                            target = i
                            break
                if target is None and def_name:
                    for i, (d_id, n, _c) in enumerate(devices):
                        clean = n.replace("Monitor of ", "").strip()
                        if n == def_name or clean == def_name or def_name in n:
                            target = i
                            break
                if target is None and keep_selection and previous in names:
                    target = names.index(previous)
                if target is None:
                    target = 0
                self.device_box.current(target)
                logging.getLogger(__name__).info(
                    "Geraetewahl: '%s' (Standard-Ausgabe: %s)",
                    self.device_box.get(), def_name or "unbekannt")
                self.status.set(
                    f"Geräteliste aktualisiert ({len(devices)} Geräte) – "
                    "Auswahl: " + self.device_box.get())

        def choose_dir(self):
            d = filedialog.askdirectory(initialdir=self.dir_var.get())
            if d:
                self.dir_var.set(d)

        def start_wait(self):
            self._start_rec(wait_mode=True)

        def start_now(self):
            self._start_rec(wait_mode=False)

        def _start_rec(self, wait_mode):
            self.refresh_devices(keep_selection=True)
            if not capture.HAS_SOUNDCARD:
                messagebox.showerror(
                    "Fehler", "Die Bibliothek 'soundcard' ist nicht installiert.\n"
                              "Bitte: pip install soundcard")
                return
            if not self._devices:
                messagebox.showerror("Fehler", "Kein Loopback-Gerät gefunden.")
                return
            idx = self.device_box.current()
            if idx < 0:
                messagebox.showerror("Fehler", "Bitte ein Gerät auswählen.")
                return
            device_id, _name, _ch = self._devices[idx]
            bit_depth = 24 if self.quality_box.current() == 1 else 16
            channels = 0 if self.channels.get() == "Auto" else int(self.channels.get())
            self.recorder.start(
                device_id=device_id,
                output_dir=self.dir_var.get(),
                samplerate=self.samplerate.get(),
                channels=channels,
                threshold_db=self.threshold.get(),
                silence_seconds=self.silence.get(),
                wait_mode=wait_mode,
                bit_depth=bit_depth,
                stop_after_track=not self.continue_after_track.get(),
                normalize=self.normalize_rec.get(),
                gain_db=self.gain.get(),
            )
            self.start_btn.config(state="disabled")
            self.rec_btn.config(state="disabled")
            self.stop_btn.config(state="normal")

        def stop_rec(self):
            self.recorder.stop()
            self.stop_btn.config(state="disabled")

        def _open_selected(self, _event=None):
            sel = self.file_list.curselection()
            if not sel:
                self.status.set("Bitte zuerst eine Aufnahme in der Liste wählen.")
                return
            if self.load_audio(self.file_list.get(sel[0])) is not False:
                self.notebook.select(self.tab_edit)

        # ---------- Bearbeitungs-Tab ----------

        def _build_edit_tab(self):
            frame = self.tab_edit
            frame.columnconfigure(0, weight=1)
            frame.rowconfigure(0, weight=1)

            self.canvas = tk.Canvas(frame, bg="#222831", height=260)
            self.canvas.grid(row=0, column=0, columnspan=3, sticky="wes",
                             padx=8, pady=(12, 4))
            self.canvas.bind("<Button-1>", self._click_start)
            self.canvas.bind("<B1-Motion>", self._drag_end)
            self.canvas.bind("<Button-3>", self._click_end)
            self.canvas.bind("<Button-2>", self._click_end)

            ops = ttk.LabelFrame(frame, text="Bearbeiten")
            ops.grid(row=1, column=0, columnspan=3, sticky="we", padx=8, pady=8)
            for col in (1, 3, 5):
                ops.columnconfigure(col, weight=1)

            ttk.Label(ops, text="Markierung: Mit der LINKEN Maustaste ziehen = Bereich w\u00e4hlen "
                               "(Rechtsklick = Ende)").grid(
                row=0, column=0, columnspan=6, sticky="w", padx=8, pady=2)

            ttk.Label(ops, text="Anfang (s):").grid(row=1, column=0, sticky="w", padx=8)
            self.start_var = tk.DoubleVar(value=0.0)
            ttk.Entry(ops, textvariable=self.start_var, width=9).grid(row=1, column=1, sticky="w")
            ttk.Label(ops, text="Ende (s):").grid(row=1, column=2, sticky="w", padx=8)
            self.end_var = tk.DoubleVar(value=0.0)
            ttk.Entry(ops, textvariable=self.end_var, width=9).grid(row=1, column=3, sticky="w")

            ttk.Button(ops, text="Auf Markierung zuschneiden",
                       command=self.do_trim).grid(row=1, column=4, padx=4)

            ttk.Label(ops, text="Fade-In (s):").grid(row=2, column=0, sticky="w", padx=8, pady=4)
            self.fade_in_var = tk.DoubleVar(value=2.0)
            ttk.Entry(ops, textvariable=self.fade_in_var, width=9).grid(row=2, column=1, sticky="w")
            ttk.Button(ops, text="Fade-In anwenden",
                       command=self.do_fade_in).grid(row=2, column=2, padx=4, pady=4)

            ttk.Label(ops, text="Fade-Out (s):").grid(row=3, column=0, sticky="w", padx=8)
            self.fade_out_var = tk.DoubleVar(value=4.0)
            ttk.Entry(ops, textvariable=self.fade_out_var, width=9).grid(row=3, column=1, sticky="w")
            ttk.Button(ops, text="Fade-Out anwenden",
                       command=self.do_fade_out).grid(row=3, column=2, padx=4)

            ttk.Button(ops, text="Normalisieren (-1 dB)",
                       command=self.do_normalize).grid(row=2, column=4, padx=4)
            ttk.Label(ops, text="Verstärkung (dB):").grid(row=3, column=3, sticky="e", padx=8)
            self.gain_var = tk.DoubleVar(value=0.0)
            ttk.Entry(ops, textvariable=self.gain_var, width=7).grid(row=3, column=4, sticky="w")
            ttk.Button(ops, text="Anwenden", command=self.do_gain).grid(row=3, column=5, padx=4)

            save = ttk.Frame(frame)
            save.grid(row=2, column=0, columnspan=3, pady=(0, 8))
            ttk.Label(save, text="Speichertiefe:").pack(side="left", padx=(8, 2))
            self.depth_box = ttk.Combobox(save, state="readonly", width=10,
                                          values=["16 bit", "24 bit"])
            self.depth_box.current(1)
            self.depth_box.pack(side="left", padx=(0, 10))
            ttk.Button(save, text="Zurücksetzen (Original)",
                       command=self.reset_audio).pack(side="left", padx=4)
            ttk.Button(save, text="Als WAV speichern …",
                       command=self.save_wav).pack(side="left", padx=4)
            ttk.Button(save, text="Sync starten …",
                       command=self.start_sync).pack(side="left", padx=4)
            ttk.Button(save, text="Als MP3 exportieren …",
                       command=self.save_mp3).pack(side="left", padx=4)

            tags = ttk.LabelFrame(frame, text="Tags (ID3 in WAV/MP3)")
            tags.grid(row=3, column=0, columnspan=3, sticky="we", padx=8, pady=(0, 8))
            self.tag_vars = {}
            tag_rows = [("Titel", "title"), ("Interpret", "artist"),
                        ("Album", "album"), ("Jahr", "year"),
                        ("Genre", "genre"), ("Kommentar", "comment")]
            for i, (label, key) in enumerate(tag_rows):
                row, col = divmod(i, 2)
                ttk.Label(tags, text=f"{label}:").grid(
                    row=row, column=col * 2, sticky="e", padx=(8, 2), pady=2)
                var = tk.StringVar()
                ttk.Entry(tags, textvariable=var, width=26).grid(
                    row=row, column=col * 2 + 1, sticky="we", padx=(0, 8), pady=2)
                self.tag_vars[key] = var
            for col in (1, 3):
                tags.columnconfigure(col, weight=1)
            ttk.Button(tags, text="Tags in geladene Datei schreiben",
                       command=self.write_tags_to_file).grid(
                row=3, column=0, columnspan=2, sticky="w", padx=8, pady=(2, 6))
            ttk.Button(tags, text="Tags bearbeiten (Internet-Suche) …",
                       command=self.edit_tags_dialog).grid(
                row=3, column=2, columnspan=2, sticky="e", padx=8, pady=(2, 6))

            ttk.Button(frame, text="Datei laden …",
                       command=self.load_dialog).grid(row=4, column=0, sticky="w", padx=8, pady=(0, 12))

        # ---------- Statusleiste ----------

        def _build_statusbar(self):
            bar = ttk.Frame(self)
            bar.pack(fill="x", side="bottom")
            # Reihenfolge entscheidend: Rechte Elemente zuerst reservieren,
            # damit lange Status-/Copyright-Texte den Button nicht aus dem
            # Fenster schieben. Der Status-Text wird bei Platzmangel
            # abgeschnitten statt die anderen zu verdraengen.
            self.update_btn = ttk.Button(bar, text="Update prüfen",
                                         command=self.check_update)
            self.update_btn.pack(side="right", padx=(0, 8))
            ttk.Label(bar, foreground="#666",
                      text=self._copyright_text()).pack(side="right", padx=(0, 8))
            ttk.Label(bar, text=f"v{app_version}", foreground="#666").pack(
                side="left", padx=8)
            ttk.Label(bar, textvariable=self.state_var, width=14).pack(
                side="left", padx=8)
            status_label = ttk.Label(bar, textvariable=self.status)
            status_label.pack(side="left", fill="x", expand=True, padx=8)
            self._update_buttons = [self.update_btn]

        def _set_update_buttons(self, state):
            for btn in getattr(self, "_update_buttons", []):
                try:
                    btn.config(state=state)
                except tk.TclError:
                    pass

        def _copyright_text(self):
            year = time.strftime("%Y")
            return (f"Copyright \u00a9 by eMBeOeL {year} \u2013 unterst\u00fctzt von Vibe. "
                    "Alle Rechte vorbehalten.")

        # ---------- Update ----------

        def check_update(self):
            self._set_update_buttons("disabled")
            self.status.set("Suche nach Updates …")
            self._update_q = queue.Queue()
            logging.getLogger(__name__).info("Update-Prüfung gestartet")
            threading.Thread(target=self._update_check_worker,
                             daemon=True).start()
            self.after(100, self._poll_update)

        def _poll_update(self):
            q = getattr(self, "_update_q", None)
            if q is None:
                return
            try:
                kind, payload = q.get_nowait()
            except queue.Empty:
                self.after(100, self._poll_update)
                return
            if kind == "check_ok":
                remote, available, local_label = payload
                self._update_check_done(remote, available, local_label)
            elif kind == "check_err":
                self._update_error(payload)
            elif kind == "apply_ok":
                self._update_apply_done()
            else:
                self._update_error(payload)

        def _update_check_worker(self):
            try:
                remote, available = updater.update_available()
                local = updater.local_sha()
                logging.getLogger(__name__).info(
                    "Update-Prüfung: lokal=%s, remote=%s, update=%s",
                    (local or "unbekannt")[:7], remote["short"], available)
                self._update_q.put(
                    ("check_ok", (remote, available, (local or "unbekannt")[:7])))
            except Exception as exc:
                logging.getLogger(__name__).warning(
                    "Update-Prüfung fehlgeschlagen: %s", exc)
                msg = str(exc)
                if "403" in msg or "rate limit" in msg.lower():
                    msg = ("GitHub-API-Limit erreicht (zu viele Anfragen). "
                           "Bitte später erneut versuchen.\n\n" + msg)
                self._update_q.put(("check_err", msg))

        def _update_check_done(self, remote, available, local_label):
            self._set_update_buttons("normal")
            if available:
                text = (f"Neue Version {remote['short']} ({remote['date']}) verfügbar.\n"
                        f"Installierte Version: {app_version} (Lokal: {local_label})\n\n"
                        f"Jetzt aktualisieren?")
                if messagebox.askyesno("Update verfügbar", text):
                    self._set_update_buttons("disabled")
                    self.status.set("Update wird geladen …")
                    logging.getLogger(__name__).info(
                        "Update wird heruntergeladen (%s) …", remote["short"])
                    self._update_q = queue.Queue()
                    threading.Thread(target=self._update_apply_worker,
                                     args=(remote["sha"],), daemon=True).start()
                    self.after(100, self._poll_update)
            else:
                self.status.set(f"Auf dem neuesten Stand ({remote['short']}).")
                messagebox.showinfo(
                    "Update",
                    f"Du bist auf dem neuesten Stand "
                    f"(Version {app_version}, {remote['short']}, {remote['date']}).")

        def _update_apply_worker(self, sha):
            try:
                updater.apply_update(sha)
                logging.getLogger(__name__).info("Update installiert (%s)", sha[:7])
                self._update_q.put(("apply_ok", None))
            except Exception as exc:
                logging.getLogger(__name__).warning(
                    "Update-Installation fehlgeschlagen: %s", exc)
                self._update_q.put(("apply_err", str(exc)))

        def _update_apply_done(self):
            self._set_update_buttons("normal")
            self.status.set("Update installiert.")
            if messagebox.askyesno(
                    "Update", "Update installiert. App neu starten?"):
                subprocess.Popen(updater.restart_command(),
                                 cwd=str(updater.app_root()))
                self.destroy()

        def _update_error(self, exc):
            self._set_update_buttons("normal")
            self.status.set("Update fehlgeschlagen.")
            messagebox.showerror("Update fehlgeschlagen", str(exc))

        # ---------- Ereignisverarbeitung ----------

        def _poll_events(self):
            try:
                while True:
                    event = self.events.get_nowait()
                    try:
                        self._handle_event(event)
                    except Exception:
                        logging.exception("Fehler beim Verarbeiten des UI-Events %r", event)
                        self.status.set("Interner Anzeigefehler (siehe musik-recorder.log)")
            except queue.Empty:
                pass
            self.after(80, self._poll_events)

        def _handle_event(self, event):
            state_names = {"idle": "Bereit", "waiting": "Wartet auf Musik…",
                           "recording": "AUFNAHME"}
            kind = event[0]
            value = event[1]
            elapsed = event[2] if len(event) > 2 else 0.0
            if kind == "level":
                self.level_var.set(value)
                self.meter_var.set(min(60.0, max(0.0, value + 60.0)))
            elif kind == "wave":
                if not self._got_wave:
                    self._got_wave = True
                    peak = max((abs(v) for pair in value for v in pair),
                               default=0.0)
                    logging.getLogger(__name__).info(
                        "Erste Wellenform-Daten empfangen (peak=%.4f)", peak)
                self._draw_live_wave(value)
                self.time_var.set(self._format_time(elapsed))
            elif kind == "state":
                self._state = value
                self.state_var.set(state_names.get(value, value))
                if value == "recording":
                    self.duration_var.set("")
                    self._got_wave = False
                    self._start_time_ticker()
                if value == "waiting":
                    self._live_hint("Wartet auf Musik …")
                if value in ("idle", "waiting"):
                    self._stop_time_ticker(reset=(value == "idle"))
                if value == "idle":
                    self.start_btn.config(state="normal")
                    self.rec_btn.config(state="normal")
                    self.stop_btn.config(state="disabled")
                    self._live_hint()
                    self.time_var.set("00:00")
            elif kind == "saved":
                self.status.set(f"Gespeichert: {value}")
                self.duration_var.set(self._audio_duration_text(value))
                self.file_list.insert("end", value)
                self.file_list.selection_clear(0, "end")
                self.file_list.selection_set("end")
                self.file_list.see("end")
            elif kind == "error":
                self.status.set(f"Fehler: {value}")
                messagebox.showerror("Fehler", value)

        def _start_time_ticker(self):
            self._stop_time_ticker(reset=False)
            self._rec_start = time.monotonic()
            self._tick_time()

        def _stop_time_ticker(self, reset=True):
            job = getattr(self, "_timer_job", None)
            if job is not None:
                self.after_cancel(job)
                self._timer_job = None
            if reset:
                self.time_var.set("00:00")

        def _tick_time(self):
            if self._state == "recording":
                elapsed = time.monotonic() - getattr(self, "_rec_start", time.monotonic())
                self.time_var.set(self._format_time(elapsed))
                self._timer_job = self.after(1000, self._tick_time)

        def delete_selected(self):
            sel = self.file_list.curselection()
            if not sel:
                messagebox.showinfo("Hinweis", "Bitte zuerst eine Aufnahme in der Liste auswählen.")
                return
            path = self.file_list.get(sel[0])
            if not messagebox.askyesno("Aufnahme löschen", f"Diese Datei wirklich löschen?\n\n{path}"):
                return
            try:
                Path(path).unlink()
            except Exception as exc:
                messagebox.showerror("Fehler", f"Datei konnte nicht gelöscht werden:\n{exc}")
                return
            self.file_list.delete(sel[0])
            self.status.set(f"Gelöscht: {path}")

        def clear_list(self):
            if not self.file_list.size():
                return
            if not messagebox.askyesno(
                    "Liste leeren",
                    "Alle Einträge aus der Liste entfernen?\n"
                    "(Die Dateien bleiben im Aufnahme-Ordner erhalten.)"):
                return
            self.file_list.delete(0, "end")
            self.status.set("Liste geleert (Dateien bleiben erhalten).")

        @staticmethod
        def _format_time(seconds):
            seconds = int(max(0.0, seconds))
            return f"{seconds // 60:02d}:{seconds % 60:02d}"

        def _draw_live_wave(self, env):
            c = self.live_canvas
            c.delete("all")
            if not env:
                return
            w = max(c.winfo_width(), 100)
            h = c.winfo_height() or 110
            mid = h / 2
            env_peak = max((abs(v) for pair in env for v in pair), default=0.0)
            if env_peak < 0.003:
                c.create_text(
                    w // 2, mid, fill="#e05555",
                    text="Kein Signal am gewählten Gerät – "
                         "bitte anderes Gerät wählen (Gerät prüfen)",
                    font=("TkDefaultFont", 11))
                return
            n = len(env)
            for i, (lo, hi) in enumerate(env):
                x0 = int(i * w / n)
                x1 = max(x0 + 1, int((i + 1) * w / n))
                top = mid - abs(hi) * mid * 0.95
                bottom = mid + abs(lo) * mid * 0.95
                c.create_rectangle(x0, top, x1, bottom, fill="#4fd1c5", outline="")

        # ---------- Editor-Aktionen ----------

        def load_dialog(self):
            p = filedialog.askopenfilename(
                initialdir=self.dir_var.get(),
                filetypes=[("Audio", "*.wav *.mp3 *.flac *.ogg *.m4a"),
                           ("Alle Dateien", "*.*")])
            if p:
                self.load_audio(p)

        def load_audio(self, path):
            log = logging.getLogger(__name__)
            try:
                if editor.is_wav(path):
                    self.audio = editor.AudioBuffer.load(path)
                else:
                    # MP3 & Co. besitzen keinen RIFF-Container; zum Bearbeiten
                    # wird die Datei per ffmpeg in ein temporaeres WAV dekodiert.
                    tmpdir = Path(tempfile.gettempdir()) / "musik-recorder"
                    tmpdir.mkdir(parents=True, exist_ok=True)
                    tmp_wav = tmpdir / (Path(path).stem + ".wav")
                    editor.decode_to_wav(path, tmp_wav)
                    self.audio = editor.AudioBuffer.load(tmp_wav)
                    log.info("Nicht-WAV-Datei per ffmpeg dekodiert: %s -> %s",
                             path, tmp_wav)
            except Exception as exc:
                messagebox.showerror("Fehler", f"Datei konnte nicht geladen werden:\n{exc}")
                return
            self.audio_path = path
            self.sel_start, self.sel_end = 0.0, self.audio.duration
            self.start_var.set(0.0)
            self.end_var.set(self.audio.duration)
            self._fill_tag_vars(editor.read_tags(path))
            self.status.set(f"Geladen: {path} ({self.audio.duration:.1f} s)")
            self.draw_wave()

        def _fill_tag_vars(self, tags):
            for key, var in self.tag_vars.items():
                var.set(tags.get(key, ""))

        def _collect_tags(self):
            return {key: var.get().strip() for key, var in self.tag_vars.items()}

        def write_tags_to_file(self):
            if self.audio is None and not self._ensure_audio_loaded():
                return
            if not self.audio_path:
                messagebox.showinfo("Hinweis",
                                    "Keine Datei geladen – Tags beziehen sich auf "
                                    "die geladene Originaldatei.")
                return
            self._save_tags(self.audio_path, self._collect_tags())

        def _save_tags(self, path, tags):
            try:
                editor.write_tags(path, tags)
                self._remember_tags(tags)
                self.status.set(f"Tags geschrieben: {path}")
            except Exception as exc:
                messagebox.showerror("Fehler", f"Tags konnten nicht geschrieben werden:\n{exc}")

        def edit_tags_dialog(self):
            if not self._ensure_audio_loaded():
                return
            tags = self._tag_dialog(self._collect_tags())
            if tags is None:
                return
            self._fill_tag_vars(tags)
            self._save_tags(self.audio_path, tags)

        def _tag_dialog(self, initial):
            dlg = tk.Toplevel(self)
            dlg.title("Tags")
            dlg.transient(self)
            dlg.wait_visibility()
            try:
                dlg.grab_set()
            except tk.TclError:
                pass
            dlg.geometry("560x440")
            dlg.minsize(520, 400)
            btns = ttk.Frame(dlg)
            btns.pack(side="bottom", fill="x", padx=10, pady=8)
            frame = ttk.Frame(dlg)
            frame.pack(fill="both", expand=True, padx=10, pady=(8, 0))
            frame.columnconfigure(0, weight=1)

            search = ttk.LabelFrame(frame,
                                    text="1. Tags aus dem Internet suchen")
            search.grid(row=0, column=0, sticky="we")
            search.columnconfigure(0, weight=1)
            search_var = tk.StringVar(value=initial.get("title", ""))
            search_entry = ttk.Entry(search, textvariable=search_var)
            search_entry.grid(
                row=0, column=0, sticky="we", padx=8, pady=(6, 2))
            search_entry.bind("<Return>", lambda _e: do_search())
            provider_var = tk.StringVar(value=tags_lookup.PROVIDERS[0])
            provider_box = ttk.Combobox(search, textvariable=provider_var,
                                        values=list(tags_lookup.PROVIDERS),
                                        state="readonly", width=12)
            provider_box.grid(row=0, column=1, padx=(4, 8), pady=(6, 2))
            search_status = tk.StringVar(
                value="Suchbegriff eingeben und suchen. Schlägt die Suche fehl, "
                      "erscheint die manuelle Eingabe.")
            ttk.Label(search, textvariable=search_status, foreground="#666",
                      wraplength=480, justify="left").grid(
                row=1, column=0, sticky="w", padx=8)
            hits = tk.Listbox(search, height=5)
            hits.grid(row=2, column=0, sticky="we", padx=8, pady=6)

            entries = {}
            memory = self._tag_memory
            manual = ttk.LabelFrame(frame, text="2. Tags prüfen/anpassen")
            for i, (label, key) in enumerate(
                    [("Titel", "title"), ("Interpret", "artist"),
                     ("Album", "album"), ("Jahr", "year"),
                     ("Genre", "genre"), ("Kommentar", "comment")]):
                ttk.Label(manual, text=f"{label}:").grid(
                    row=i, column=0, sticky="e", padx=(0, 4), pady=3)
                preset = initial.get(key, "")
                if not preset and key != "title":
                    preset = memory.get(key, "")
                var = tk.StringVar(value=preset)
                if key == "genre":
                    genre_box = ttk.Combobox(manual, textvariable=var, width=35,
                                             values=list(memory.get("genres", [])))
                    genre_box.grid(row=i, column=1, sticky="we", pady=3)
                else:
                    ttk.Entry(manual, textvariable=var, width=38).grid(
                        row=i, column=1, sticky="we", pady=3)
                entries[key] = var

            def reveal_manual(note=None):
                if not manual.winfo_manager():
                    manual.grid(row=1, column=0, sticky="we", pady=(8, 0))
                    dlg.geometry("560x780")
                if note:
                    search_status.set(note)

            hits_data = []
            def apply_hit(_event=None):
                sel = hits.curselection()
                if not sel:
                    return
                hit = hits_data[sel[0]]
                for key in ("title", "artist", "album", "year", "genre", "comment"):
                    if hit.get(key):
                        entries[key].set(hit[key])
                reveal_manual("Übernommen – Felder bei Bedarf anpassen, dann Speichern.")

            hits.bind("<Double-1>", apply_hit)

            def show_results(results):
                if not dlg.winfo_exists():
                    return
                hits_data.clear()
                hits.delete(0, "end")
                for hit in results:
                    label = " – ".join(
                        part for part in (hit.get("title"), hit.get("artist"),
                                          hit.get("album"), hit.get("year"),
                                          hit.get("genre")) if part)
                    hits.insert("end", label)
                    hits_data.append(hit)
                if results:
                    search_status.set("Treffer: Doppelklick übernimmt die Tags.")
                    hits.selection_set(0)
                    reveal_manual()
                else:
                    reveal_manual("Keine Treffer – bitte manuell eingeben.")

            log = logging.getLogger(__name__)
            search_queue = queue.Queue()

            def search_worker(query, provider):
                try:
                    results = tags_lookup.search(query, provider)
                    log.info("Tag-Suche (%s) '%s': %d Treffer",
                             provider, query, len(results))
                    search_queue.put(("ok", results))
                except Exception as exc:
                    log.warning("Tag-Suche (%s) '%s' fehlgeschlagen: %s",
                                provider, query, exc)
                    search_queue.put(("err", str(exc)))

            def poll_results():
                if not dlg.winfo_exists():
                    return
                try:
                    while True:
                        kind, payload = search_queue.get_nowait()
                        if kind == "ok":
                            show_results(payload)
                        else:
                            reveal_manual(
                                f"Online-Suche fehlgeschlagen ({payload}) – "
                                "bitte manuell eingeben.")
                except queue.Empty:
                    pass
                dlg.after(120, poll_results)

            def do_search():
                query = search_var.get().strip()
                if not query:
                    search_status.set("Bitte zuerst einen Suchbegriff eingeben.")
                    return
                search_status.set(
                    f"Suche im Internet ({provider_var.get()}) …")
                threading.Thread(target=search_worker,
                                 args=(query, provider_var.get()),
                                 daemon=True).start()

            poll_results()

            ttk.Button(search, text="Suchen",
                       command=do_search).grid(row=0, column=2, padx=(0, 8), pady=(6, 2))
            ttk.Button(search, text="Manuell eingeben",
                       command=lambda: reveal_manual()).grid(
                row=3, column=0, sticky="w", padx=8, pady=(0, 8))

            result = {}
            def ok():
                for k, v in entries.items():
                    result[k] = v.get().strip()
                dlg.destroy()
            ttk.Button(btns, text="Speichern", command=ok).pack(side="right")
            ttk.Button(btns, text="Abbrechen",
                       command=dlg.destroy).pack(side="right", padx=(0, 8))
            dlg.bind("<Escape>", lambda _e: dlg.destroy())
            if initial.get("title", "").strip():
                dlg.after(200, do_search)
            dlg.wait_window()
            return result or None

        def reset_audio(self):
            if self.audio_path:
                self.load_audio(self.audio_path)

        def draw_wave(self):
            c = self.canvas
            c.delete("all")
            if self.audio is None:
                c.create_text(c.winfo_width() // 2 or 300, 120,
                              text="Keine Datei geladen", fill="#999")
                return
            w = max(c.winfo_width(), 100)
            h = c.winfo_height() or 260
            mid = h / 2
            sr = self.audio.samplerate
            x0 = int(self.sel_start * sr / (self.audio.samples.shape[0] or 1) * w)
            x1 = int(self.sel_end * sr / (self.audio.samples.shape[0] or 1) * w)
            c.create_rectangle(x0, 0, x1, h, fill="#2e4053", outline="")
            for x, (lo, hi) in enumerate(self.audio.envelope(w)):
                c.create_line(x, mid - abs(hi) * mid * 0.95,
                              x, mid + abs(lo) * mid * 0.95, fill="#4fd1c5")
            for frac, color in ((x0 / max(w, 1), "#f6ad55"), (x1 / max(w, 1), "#f6ad55")):
                c.create_line(int(frac * w), 0, int(frac * w), h, fill=color)

        def _click_start(self, event):
            if self.audio is None:
                return
            w = max(self.canvas.winfo_width(), 1)
            pos = event.x / w * self.audio.duration
            self.sel_start = pos
            self.sel_end = pos
            self.start_var.set(round(self.sel_start, 3))
            self.end_var.set(round(self.sel_end, 3))
            self.draw_wave()

        def _drag_end(self, event):
            if self.audio is None or not hasattr(self, "sel_start"):
                return
            w = max(self.canvas.winfo_width(), 1)
            self.sel_end = event.x / w * self.audio.duration
            self.end_var.set(round(self.sel_end, 3))
            self.draw_wave()

        def _click_end(self, event):
            if self.audio is None:
                return
            w = max(self.canvas.winfo_width(), 1)
            self.sel_end = event.x / w * self.audio.duration
            self.end_var.set(round(self.sel_end, 3))
            self.draw_wave()

        def do_trim(self):
            if self.audio is None:
                return
            start, end = self.start_var.get(), self.end_var.get()
            if end < start:
                start, end = end, start
            if end - start < 0.1:
                messagebox.showinfo(
                    "Zuschneiden",
                    "Bitte zuerst einen Bereich w\u00e4hlen: Mit der linken "
                    "Maustaste \u00fcber die Wellenform ziehen "
                    "(oder Anfang/Ende in Sekunden eingeben).")
                return
            self.audio.trim_to(start, end)
            self.sel_start, self.sel_end = 0.0, self.audio.duration
            self.start_var.set(0.0)
            self.end_var.set(self.audio.duration)
            self.draw_wave()

        def do_fade_in(self):
            if self.audio is None:
                return
            self.audio.apply_fade_in(max(0.0, self.fade_in_var.get()))
            self.draw_wave()

        def do_fade_out(self):
            if self.audio is None:
                return
            self.audio.apply_fade_out(max(0.0, self.fade_out_var.get()))
            self.draw_wave()

        def do_normalize(self):
            if self.audio is None:
                return
            self.audio.apply_normalize(-1.0)
            self.draw_wave()

        def do_gain(self):
            if self.audio is None:
                return
            self.audio.apply_gain(self.gain_var.get())
            self.draw_wave()

        def _suggest_name(self, ext):
            base = Path(self.audio_path).stem if self.audio_path else "Bearbeitet"
            return f"{base}_bearbeitet.{ext}"

        def _ensure_audio_loaded(self):
            if self.audio is not None:
                return True
            if not messagebox.askyesno(
                    "Keine Aufnahme geladen",
                    "Es ist keine Aufnahme geladen. Jetzt eine Aufnahme laden?\n\n"
                    "(Die Aufnahmen liegen automatisch im Aufnahme-Ordner – "
                    "dort liegt auch deine zuletzt aufgenommene Datei.)"):
                return False
            start_dir = self.dir_var.get() if hasattr(self, "dir_var") else str(Path.home())
            p = filedialog.askopenfilename(
                initialdir=start_dir,
                filetypes=[("Audio", "*.wav"), ("Alle Dateien", "*.*")])
            if not p:
                return False
            self.load_audio(p)
            return self.audio is not None

        def _run_with_progress(self, title, work, on_done):
            """Fuehrt work() in einem Thread aus, zeigt Fortschrittsfenster."""
            dlg = tk.Toplevel(self)
            dlg.title(title)
            dlg.transient(self)
            dlg.resizable(False, False)
            ttk.Label(dlg, text=title).pack(pady=(12, 4), padx=16)
            bar = ttk.Progressbar(dlg, mode="indeterminate", length=320)
            bar.pack(padx=16, pady=6)
            bar.start(12)
            dlg.wait_visibility()
            try:
                dlg.grab_set()
            except tk.TclError:
                pass
            result_q = queue.Queue()

            def worker():
                try:
                    result_q.put(("ok", work()))
                except Exception as exc:
                    result_q.put(("err", str(exc)))

            threading.Thread(target=worker, daemon=True).start()

            def poll():
                if not dlg.winfo_exists():
                    return
                try:
                    kind, payload = result_q.get_nowait()
                except queue.Empty:
                    dlg.after(100, poll)
                    return
                bar.stop()
                try:
                    dlg.grab_release()
                except tk.TclError:
                    pass
                dlg.destroy()
                on_done(kind, payload)

            poll()

        def save_wav(self):
            if not self._ensure_audio_loaded():
                return
            p = filedialog.asksaveasfilename(
                defaultextension=".wav", initialfile=self._suggest_name("wav"),
                initialdir=self.dir_var.get(),
                filetypes=[("WAV", "*.wav")])
            if not p:
                return
            depth = 24 if self.depth_box.current() == 1 else 16
            self.audio.save_wav(p, bit_depth=depth)
            self._save_tags(p, self._collect_tags())
            self.status.set(f"Gespeichert: {p}")

        def save_mp3(self):
            if not self._ensure_audio_loaded():
                return
            import shutil
            if shutil.which("ffmpeg") is None:
                messagebox.showerror(
                    "MP3-Export",
                    "ffmpeg ist nicht installiert.\n"
                    "Bitte installieren (sudo apt install ffmpeg) "
                    "oder als WAV speichern.")
                return
            p = filedialog.asksaveasfilename(
                defaultextension=".mp3", initialfile=self._suggest_name("mp3"),
                initialdir=self.dir_var.get(),
                filetypes=[("MP3", "*.mp3")])
            if not p:
                return
            source = self.audio_path

            def on_done(kind, payload):
                if kind == "err":
                    messagebox.showerror("MP3-Export", payload)
                    return
                self._save_tags(p, self._collect_tags())
                note = ""
                deleted = False
                log = logging.getLogger(__name__)
                try:
                    if not source:
                        log.info("Kein WAV-Original gelöscht (Grund: keine "
                                 "Quelldatei bekannt)")
                    elif Path(source).resolve() == Path(p).resolve():
                        log.info("Kein WAV-Original gelöscht (Grund: Quelle "
                                 "ist die Zieldatei)")
                    elif not Path(source).exists():
                        log.info("Kein WAV-Original gelöscht (Grund: %s "
                                 "existiert nicht mehr)", source)
                    elif str(source).lower().endswith(".wav"):
                        Path(source).unlink()
                        note = " – WAV-Original gelöscht"
                        deleted = True
                        log.info("Quelldatei nach MP3-Export gelöscht: %s", source)
                        for i in range(self.file_list.size()):
                            if self.file_list.get(i) == source:
                                self.file_list.delete(i)
                                break
                    else:
                        log.info("Kein Original gelöscht (Grund: Quelle ist "
                                 "keine WAV-Datei: %s)", source)
                except Exception as exc:
                    log.warning("WAV-Original konnte nicht gelöscht werden: %s", exc)
                self.status.set(f"MP3 exportiert: {p}{note}")
                messagebox.showinfo(
                    "MP3-Export abgeschlossen",
                    f"Der Export ist fertig:\n\n{p}\n\n"
                    f"WAV-Original: {'gelöscht' if deleted else 'behalten'}")
                if messagebox.askyesno(
                        "Sync starten",
                        "Soll der Song jetzt in LyricSync synchronisiert "
                        "werden?"):
                    self._start_lyricsync(Path(p))

            self._run_with_progress(
                "MP3-Export läuft …",
                lambda: self.audio.save_mp3(p),
                on_done)

        def _start_lyricsync(self, path):
            ok, err = lyricsync_launcher.start_sync(path)
            log = logging.getLogger(__name__)
            if ok:
                log.info("LyricSync gestartet mit: %s", path)
                self.status.set(f"LyricSync gestartet mit: {path}")
            else:
                log.warning("LyricSync-Start fehlgeschlagen: %s", err)
                messagebox.showerror("Sync starten", err)

        def start_sync(self):
            """Oeffnet die geladene Aufnahme direkt in LyricSync."""
            if self.audio is None:
                messagebox.showinfo(
                    "Sync starten",
                    "Es ist keine Aufnahme geladen.\n"
                    "Bitte zuerst eine Aufnahme öffnen oder exportieren.")
                return
            if not self.audio_path or not Path(self.audio_path).exists():
                messagebox.showinfo(
                    "Sync starten",
                    "Die Aufnahme liegt noch nicht als Datei vor.\n"
                    "Bitte zuerst als WAV speichern oder als MP3 exportieren.")
                return
            self._start_lyricsync(Path(self.audio_path))

    app = App()
    app.mainloop()


if __name__ == "__main__":
    run()
