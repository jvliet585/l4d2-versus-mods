"""Main application window for L4D2 Versus Workshop Mod Manager."""

from __future__ import annotations

import os
import sys
import threading
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk

from src.config_manager import AppConfig, load_config, save_config
from src.steam_finder import find_l4d2_dir, is_l4d2_running, is_valid_l4d2_dir
from src.ui.mod_card import ModCard
from src.versus_manager import apply_versus_mods, get_active_mod_ids, restore_original
from src.workshop_scanner import VpkConflict, WorkshopMod, detect_vpk_conflicts, scan_workshop_mods

NO_PROFILE_LABEL = "— Sin perfil —"


class AppWindow(ctk.CTk):
    """Main window for managing L4D2 Workshop mods in Versus mode."""

    def __init__(self) -> None:
        super().__init__()

        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.title("L4D2 Versus Mod Manager")
        self.geometry("880x690")
        self.minsize(720, 560)
        self._set_window_icon()

        self.config_data: AppConfig = load_config()
        self.l4d2_dir: Path | None = None
        self.all_mods: list[WorkshopMod] = []
        self.selected_ids: set[str] = set()
        self.mod_cards: dict[str, ModCard] = {}
        self._is_busy = False

        self._build_layout()
        self._refresh_profile_menu()
        self._auto_detect_game()

    def _set_window_icon(self) -> None:
        base_dir = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
        icon_path = base_dir / "assets" / "app_icon.ico"
        if icon_path.is_file():
            try:
                self.iconbitmap(str(icon_path))
            except Exception:
                pass

    def _build_layout(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(3, weight=1)

        # ── Row 0: Top Header (Title + Game Path + Status) ──────────────────
        header = ctk.CTkFrame(self, corner_radius=12, fg_color=("#ebebeb", "#1a1d23"))
        header.grid(row=0, column=0, padx=16, pady=(14, 6), sticky="ew")
        header.grid_columnconfigure(0, weight=1)

        title_row = ctk.CTkFrame(header, fg_color="transparent")
        title_row.grid(row=0, column=0, padx=16, pady=(12, 4), sticky="ew")
        title_row.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            title_row,
            text="Left 4 Dead 2 — Mods de Workshop en Versus",
            font=ctk.CTkFont(size=18, weight="bold"),
            anchor="w",
        ).grid(row=0, column=0, sticky="w")

        self.status_badge = ctk.CTkLabel(
            title_row,
            text="Sin detectar",
            font=ctk.CTkFont(size=12, weight="bold"),
            corner_radius=8,
            padx=10,
            pady=4,
            fg_color="#3b4048",
            text_color="#e6edf3",
        )
        self.status_badge.grid(row=0, column=1, sticky="e")

        path_row = ctk.CTkFrame(header, fg_color="transparent")
        path_row.grid(row=1, column=0, padx=16, pady=(2, 10), sticky="ew")
        path_row.grid_columnconfigure(0, weight=1)

        self.path_label = ctk.CTkLabel(
            path_row,
            text="Carpeta del juego: buscando...",
            font=ctk.CTkFont(size=12),
            text_color="#9aa0a6",
            anchor="w",
        )
        self.path_label.grid(row=0, column=0, sticky="ew")

        self.browse_btn = ctk.CTkButton(
            path_row,
            text="Cambiar carpeta",
            width=130,
            height=28,
            fg_color="#2f3540",
            hover_color="#3c4350",
            command=self._choose_folder,
        )
        self.browse_btn.grid(row=0, column=1, padx=(10, 0), sticky="e")

        # ── Row 1: Patch Recovery Banner (hidden by default) ────────────────
        self.patch_banner = ctk.CTkFrame(self, corner_radius=10, fg_color="#1c2d42", border_width=1, border_color="#388bfd")
        self.patch_banner.grid_columnconfigure(0, weight=1)

        self.patch_label = ctk.CTkLabel(
            self.patch_banner,
            text="",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#cfe4ff",
            anchor="w",
        )
        self.patch_label.grid(row=0, column=0, padx=(14, 8), pady=8, sticky="ew")

        ctk.CTkButton(
            self.patch_banner,
            text="Re-aplicar mods",
            width=125,
            height=28,
            fg_color="#1f6feb",
            hover_color="#388bfd",
            command=self._reapply_saved_mods,
        ).grid(row=0, column=1, padx=4, pady=8)

        ctk.CTkButton(
            self.patch_banner,
            text="Ignorar",
            width=74,
            height=28,
            fg_color="#2f3540",
            hover_color="#3c4350",
            command=self._dismiss_patch_banner,
        ).grid(row=0, column=2, padx=(4, 12), pady=8)

        # ── Row 2: Toolbar (Search + Profiles + Quick Actions) ──────────────
        toolbar = ctk.CTkFrame(self, fg_color="transparent")
        toolbar.grid(row=2, column=0, padx=16, pady=(4, 4), sticky="ew")
        toolbar.grid_columnconfigure(0, weight=1)

        self.search_var = ctk.StringVar()
        self.search_var.trace_add("write", lambda *_: self._render_mod_list())

        self.search_entry = ctk.CTkEntry(
            toolbar,
            placeholder_text="Buscar mod por nombre, autor o ID...",
            textvariable=self.search_var,
            height=34,
        )
        self.search_entry.grid(row=0, column=0, padx=(0, 8), sticky="ew")

        ctk.CTkButton(
            toolbar,
            text="Todos",
            width=66,
            height=34,
            fg_color="#2f3540",
            hover_color="#3c4350",
            command=self._select_all,
        ).grid(row=0, column=1, padx=3)

        ctk.CTkButton(
            toolbar,
            text="Ninguno",
            width=72,
            height=34,
            fg_color="#2f3540",
            hover_color="#3c4350",
            command=self._deselect_all,
        ).grid(row=0, column=2, padx=3)

        ctk.CTkButton(
            toolbar,
            text="Recargar",
            width=78,
            height=34,
            fg_color="#2f3540",
            hover_color="#3c4350",
            command=self._load_mods_async,
        ).grid(row=0, column=3, padx=(3, 0))

        # Profile row inside toolbar
        profile_row = ctk.CTkFrame(toolbar, fg_color="transparent")
        profile_row.grid(row=1, column=0, columnspan=4, pady=(6, 0), sticky="ew")
        profile_row.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            profile_row,
            text="Perfil:",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#9aa0a6",
        ).grid(row=0, column=0, padx=(2, 8))

        self.profile_var = ctk.StringVar(value=NO_PROFILE_LABEL)
        self.profile_menu = ctk.CTkOptionMenu(
            profile_row,
            variable=self.profile_var,
            values=[NO_PROFILE_LABEL],
            height=30,
            fg_color="#252932",
            button_color="#2f3540",
            button_hover_color="#3c4350",
            command=self._on_profile_selected,
        )
        self.profile_menu.grid(row=0, column=1, sticky="ew", padx=(0, 8))

        ctk.CTkButton(
            profile_row,
            text="Guardar perfil",
            width=112,
            height=30,
            fg_color="#2f3540",
            hover_color="#3c4350",
            command=self._save_profile_dialog,
        ).grid(row=0, column=2, padx=3)

        ctk.CTkButton(
            profile_row,
            text="Eliminar",
            width=78,
            height=30,
            fg_color="#3b2628",
            hover_color="#5c3337",
            text_color="#ff7b72",
            command=self._delete_current_profile,
        ).grid(row=0, column=3, padx=(3, 0))

        # ── Row 3: Scrollable Mod List ──────────────────────────────────────
        self.scroll_frame = ctk.CTkScrollableFrame(
            self,
            corner_radius=12,
            fg_color=("#f5f5f5", "#16181d"),
        )
        self.scroll_frame.grid(row=3, column=0, padx=16, pady=6, sticky="nsew")
        self.scroll_frame.grid_columnconfigure(0, weight=1)

        self.empty_label = ctk.CTkLabel(
            self.scroll_frame,
            text="Buscando mods de la Workshop...",
            font=ctk.CTkFont(size=14),
            text_color="#8b949e",
        )
        self.empty_label.grid(row=0, column=0, pady=40)

        # ── Row 4: Bottom Action Bar ────────────────────────────────────────
        footer = ctk.CTkFrame(self, corner_radius=12, fg_color=("#ebebeb", "#1a1d23"))
        footer.grid(row=4, column=0, padx=16, pady=(4, 14), sticky="ew")
        footer.grid_columnconfigure(0, weight=1)

        self.info_label = ctk.CTkLabel(
            footer,
            text="0 mods seleccionados",
            font=ctk.CTkFont(size=13),
            text_color="#9aa0a6",
            anchor="w",
        )
        self.info_label.grid(row=0, column=0, padx=16, pady=12, sticky="ew")

        self.conflicts_btn = ctk.CTkButton(
            footer,
            text="Conflictos",
            width=105,
            height=38,
            fg_color="#2f3540",
            hover_color="#3c4350",
            command=self._on_check_conflicts,
        )
        self.conflicts_btn.grid(row=0, column=1, padx=4, pady=12)

        self.restore_btn = ctk.CTkButton(
            footer,
            text="Restaurar original",
            width=145,
            height=38,
            fg_color="#3b2628",
            hover_color="#5c3337",
            border_width=1,
            border_color="#da3633",
            text_color="#ff7b72",
            command=self._on_restore,
        )
        self.restore_btn.grid(row=0, column=2, padx=6, pady=12)

        self.apply_btn = ctk.CTkButton(
            footer,
            text="Aplicar en Versus",
            width=155,
            height=38,
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="#238636",
            hover_color="#2ea043",
            command=self._on_apply,
        )
        self.apply_btn.grid(row=0, column=3, padx=6, pady=12)

        self.play_btn = ctk.CTkButton(
            footer,
            text="Jugar L4D2",
            width=120,
            height=38,
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color="#1f6feb",
            hover_color="#388bfd",
            command=self._launch_l4d2,
        )
        self.play_btn.grid(row=0, column=4, padx=(0, 16), pady=12)

    # ── Directory Detection & Scanning ──────────────────────────────────────

    def _auto_detect_game(self) -> None:
        if self.config_data.l4d2_dir and is_valid_l4d2_dir(self.config_data.l4d2_dir):
            self._set_l4d2_dir(Path(self.config_data.l4d2_dir))
            return

        detected = find_l4d2_dir()
        if detected:
            self._set_l4d2_dir(detected)
        else:
            self.path_label.configure(text="Carpeta del juego: no detectada (selecciónala manualmente)")
            self.empty_label.configure(
                text="No se encontró Left 4 Dead 2 automáticamente.\nUsa 'Cambiar carpeta' para seleccionar la carpeta del juego."
            )

    def _choose_folder(self) -> None:
        folder = filedialog.askdirectory(title="Selecciona la carpeta de Left 4 Dead 2")
        if not folder:
            return
        candidate = Path(folder)
        if not is_valid_l4d2_dir(candidate):
            messagebox.showerror(
                "Carpeta no válida",
                "La carpeta seleccionada no contiene 'left4dead2.exe' y 'left4dead2/gameinfo.txt'.\n"
                "Selecciona la carpeta raíz de Left 4 Dead 2.",
            )
            return
        self._set_l4d2_dir(candidate)

    def _set_l4d2_dir(self, path: Path) -> None:
        self.l4d2_dir = path
        self.config_data.l4d2_dir = str(path)
        save_config(self.config_data)
        self.path_label.configure(text=f"Carpeta: {path}")
        self._load_mods_async()

    def _load_mods_async(self) -> None:
        if not self.l4d2_dir or self._is_busy:
            return
        self._set_busy(True, "Escaneando mods de la Workshop...")

        target_dir = self.l4d2_dir

        def worker() -> None:
            mods = scan_workshop_mods(target_dir)
            active = get_active_mod_ids(target_dir)
            self.after(0, lambda: self._on_mods_loaded(mods, active))

        threading.Thread(target=worker, daemon=True).start()

    def _on_mods_loaded(self, mods: list[WorkshopMod], active_ids: set[str]) -> None:
        self.all_mods = mods
        self.selected_ids = {m.mod_id for m in mods if m.mod_id in active_ids}
        self._update_status_badge(len(active_ids))
        self._check_patch_recovery(active_ids)
        self._render_mod_list()
        self._update_selection_label()
        self._set_busy(False)

    # ── Patch / Update Recovery Banner ──────────────────────────────────────

    def _check_patch_recovery(self, active_ids: set[str]) -> None:
        available_ids = {m.mod_id for m in self.all_mods}
        recoverable = [mid for mid in self.config_data.last_applied_ids if mid in available_ids]
        if recoverable and not active_ids:
            self.patch_label.configure(
                text=f"Steam restauró gameinfo.txt. ¿Deseas re-aplicar tus {len(recoverable)} mod(s) anteriores?"
            )
            self.patch_banner.grid(row=1, column=0, padx=16, pady=(2, 4), sticky="ew")
        else:
            self.patch_banner.grid_forget()

    def _reapply_saved_mods(self) -> None:
        available_ids = {m.mod_id for m in self.all_mods}
        self.selected_ids = {mid for mid in self.config_data.last_applied_ids if mid in available_ids}
        for mod_id, card in self.mod_cards.items():
            card.set_checked(mod_id in self.selected_ids)
        self._update_selection_label()
        self.patch_banner.grid_forget()
        self._on_apply()

    def _dismiss_patch_banner(self) -> None:
        self.config_data.last_applied_ids = []
        save_config(self.config_data)
        self.patch_banner.grid_forget()

    # ── Profiles / Presets ──────────────────────────────────────────────────

    def _refresh_profile_menu(self, select_name: str | None = None) -> None:
        names = [NO_PROFILE_LABEL] + sorted(self.config_data.profiles.keys(), key=str.lower)
        self.profile_menu.configure(values=names)
        if select_name and select_name in names:
            self.profile_var.set(select_name)
        elif self.profile_var.get() not in names:
            self.profile_var.set(NO_PROFILE_LABEL)

    def _on_profile_selected(self, choice: str) -> None:
        if choice == NO_PROFILE_LABEL:
            return
        profile_ids = set(self.config_data.profiles.get(choice, []))
        available_ids = {m.mod_id for m in self.all_mods}
        self.selected_ids = profile_ids & available_ids
        for mod_id, card in self.mod_cards.items():
            card.set_checked(mod_id in self.selected_ids)
        self._update_selection_label()

    def _save_profile_dialog(self) -> None:
        dialog = ctk.CTkInputDialog(
            title="Guardar perfil",
            text="Nombre del perfil (ej. Solo HUD, Torneo, Skins):",
        )
        name = dialog.get_input()
        if not name or not name.strip():
            return
        clean_name = name.strip()
        if clean_name == NO_PROFILE_LABEL:
            return
        self.config_data.profiles[clean_name] = sorted(self.selected_ids)
        save_config(self.config_data)
        self._refresh_profile_menu(select_name=clean_name)
        messagebox.showinfo("Perfil guardado", f"Se guardó '{clean_name}' con {len(self.selected_ids)} mod(s).")

    def _delete_current_profile(self) -> None:
        current = self.profile_var.get()
        if current == NO_PROFILE_LABEL or current not in self.config_data.profiles:
            messagebox.showinfo("Sin perfil seleccionado", "Selecciona un perfil guardado para eliminarlo.")
            return
        if not messagebox.askyesno("Eliminar perfil", f"¿Eliminar el perfil '{current}'?"):
            return
        del self.config_data.profiles[current]
        save_config(self.config_data)
        self._refresh_profile_menu(select_name=NO_PROFILE_LABEL)

    # ── Rendering & Selection ───────────────────────────────────────────────

    def _render_mod_list(self) -> None:
        for widget in self.scroll_frame.winfo_children():
            widget.destroy()
        self.mod_cards.clear()

        if not self.l4d2_dir:
            return

        query = self.search_var.get().strip().lower()
        filtered = [
            m
            for m in self.all_mods
            if not query or query in m.title.lower() or query in m.mod_id.lower() or query in m.author.lower()
        ]

        if not filtered:
            msg = (
                "No tienes mods descargados en left4dead2/addons/workshop."
                if not self.all_mods
                else "Ningún mod coincide con tu búsqueda."
            )
            ctk.CTkLabel(
                self.scroll_frame,
                text=msg,
                font=ctk.CTkFont(size=14),
                text_color="#8b949e",
            ).grid(row=0, column=0, pady=40)
            return

        for idx, mod in enumerate(filtered):
            card = ModCard(
                self.scroll_frame,
                mod=mod,
                enabled=mod.mod_id in self.selected_ids,
                on_toggle=self._on_mod_toggled,
            )
            card.grid(row=idx, column=0, padx=6, pady=5, sticky="ew")
            self.mod_cards[mod.mod_id] = card

    def _on_mod_toggled(self, mod_id: str, is_enabled: bool) -> None:
        if is_enabled:
            self.selected_ids.add(mod_id)
        else:
            self.selected_ids.discard(mod_id)
        self._update_selection_label()

    def _select_all(self) -> None:
        for mod_id, card in self.mod_cards.items():
            self.selected_ids.add(mod_id)
            card.set_checked(True)
        self._update_selection_label()

    def _deselect_all(self) -> None:
        for mod_id, card in self.mod_cards.items():
            self.selected_ids.discard(mod_id)
            card.set_checked(False)
        self._update_selection_label()

    def _update_selection_label(self) -> None:
        total = len(self.all_mods)
        selected = len(self.selected_ids)
        self.info_label.configure(text=f"{selected} de {total} mods seleccionados para Versus")

    def _update_status_badge(self, active_count: int) -> None:
        if active_count > 0:
            self.status_badge.configure(
                text=f"Activo: {active_count} mod(s) en Versus",
                fg_color="#1f6feb",
                text_color="#ffffff",
            )
        else:
            self.status_badge.configure(
                text="Estado: Original",
                fg_color="#3b4048",
                text_color="#e6edf3",
            )

    def _set_busy(self, busy: bool, message: str | None = None) -> None:
        self._is_busy = busy
        state = "disabled" if busy else "normal"
        self.apply_btn.configure(state=state)
        self.restore_btn.configure(state=state)
        self.browse_btn.configure(state=state)
        self.conflicts_btn.configure(state=state)
        if message:
            self.info_label.configure(text=message)

    # ── Conflict Detector ───────────────────────────────────────────────────

    def _on_check_conflicts(self) -> None:
        if self._is_busy:
            return
        selected_mods = [m for m in self.all_mods if m.mod_id in self.selected_ids]
        if len(selected_mods) < 2:
            messagebox.showinfo(
                "Sin conflictos",
                "Selecciona al menos 2 mods para revisar si modifican los mismos archivos.",
            )
            return

        self._set_busy(True, "Analizando conflictos entre VPKs...")

        def worker() -> None:
            conflicts = detect_vpk_conflicts(selected_mods)
            self.after(0, lambda: self._show_conflicts_result(conflicts))

        threading.Thread(target=worker, daemon=True).start()

    def _show_conflicts_result(self, conflicts: list[VpkConflict]) -> None:
        self._set_busy(False)
        self._update_selection_label()

        if not conflicts:
            messagebox.showinfo(
                "Sin conflictos",
                "Los mods seleccionados no sobrescriben archivos entre sí.",
            )
            return

        win = ctk.CTkToplevel(self)
        win.title(f"Conflictos detectados ({len(conflicts)})")
        win.geometry("680x440")
        win.transient(self)
        win.grab_set()
        win.grid_columnconfigure(0, weight=1)
        win.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(
            win,
            text=f"Se encontraron {len(conflicts)} archivo(s) repetido(s). El primer mod en la lista tiene prioridad:",
            font=ctk.CTkFont(size=13, weight="bold"),
            anchor="w",
        ).grid(row=0, column=0, padx=16, pady=(14, 8), sticky="ew")

        textbox = ctk.CTkTextbox(win, font=ctk.CTkFont(family="Consolas", size=12))
        textbox.grid(row=1, column=0, padx=16, pady=(0, 12), sticky="nsew")

        lines: list[str] = []
        for conflict in conflicts[:250]:
            overridden_names = ", ".join(m.title for m in conflict.overridden)
            lines.append(f"• {conflict.file_path}")
            lines.append(f"   Gana: {conflict.winner.title}")
            lines.append(f"   Sobrescribe a: {overridden_names}\n")
        if len(conflicts) > 250:
            lines.append(f"... y {len(conflicts) - 250} conflictos más.")

        textbox.insert("1.0", "\n".join(lines))
        textbox.configure(state="disabled")

        ctk.CTkButton(win, text="Cerrar", width=110, command=win.destroy).grid(
            row=2, column=0, pady=(0, 14)
        )

    # ── Apply & Restore Actions ─────────────────────────────────────────────

    def _check_game_closed(self) -> bool:
        if is_l4d2_running():
            messagebox.showwarning(
                "Left 4 Dead 2 está abierto",
                "Cierra Left 4 Dead 2 antes de aplicar o restaurar los mods para evitar conflictos con gameinfo.txt.",
            )
            return False
        return True

    def _on_apply(self) -> None:
        if not self.l4d2_dir or self._is_busy:
            return
        if not self._check_game_closed():
            return

        selected_mods = [m for m in self.all_mods if m.mod_id in self.selected_ids]
        self._set_busy(True, "Aplicando mods en Versus...")
        target_dir = self.l4d2_dir

        def worker() -> None:
            try:
                conflicts = detect_vpk_conflicts(selected_mods) if len(selected_mods) > 1 else []
                count = apply_versus_mods(target_dir, selected_mods)
                applied_ids = [m.mod_id for m in selected_mods]
                self.after(0, lambda: self._on_apply_done(count, applied_ids, len(conflicts), None))
            except Exception as exc:
                self.after(0, lambda: self._on_apply_done(0, [], 0, str(exc)))

        threading.Thread(target=worker, daemon=True).start()

    def _on_apply_done(
        self, count: int, applied_ids: list[str], conflict_count: int, error: str | None
    ) -> None:
        self._set_busy(False)
        self._update_selection_label()
        if error:
            messagebox.showerror("Error al aplicar", f"No se pudieron aplicar los mods:\n{error}")
            return

        self.config_data.last_applied_ids = applied_ids
        save_config(self.config_data)
        self.patch_banner.grid_forget()
        self._update_status_badge(count)

        if count > 0:
            extra = (
                f"\n\nNota: se detectaron {conflict_count} archivo(s) en conflicto entre mods; "
                "puedes ver el detalle en el botón 'Conflictos'."
                if conflict_count > 0
                else ""
            )
            if messagebox.askyesno(
                "Listo",
                f"Se habilitaron {count} mod(s) para Versus.{extra}\n\n¿Deseas abrir Left 4 Dead 2 ahora?",
            ):
                self._launch_l4d2()
        else:
            messagebox.showinfo(
                "Listo",
                "No había mods seleccionados, por lo que se restauró la configuración original.",
            )

    def _launch_l4d2(self) -> None:
        try:
            os.startfile("steam://rungameid/550")
        except OSError as exc:
            messagebox.showerror("Error al iniciar", f"No se pudo abrir Steam/L4D2:\n{exc}")

    def _on_restore(self) -> None:
        if not self.l4d2_dir or self._is_busy:
            return
        if not self._check_game_closed():
            return

        self._set_busy(True, "Restaurando configuración original...")
        target_dir = self.l4d2_dir

        def worker() -> None:
            try:
                restore_original(target_dir)
                self.after(0, lambda: self._on_restore_done(None))
            except Exception as exc:
                self.after(0, lambda: self._on_restore_done(str(exc)))

        threading.Thread(target=worker, daemon=True).start()

    def _on_restore_done(self, error: str | None) -> None:
        self._set_busy(False)
        if error:
            self._update_selection_label()
            messagebox.showerror("Error al restaurar", f"No se pudo restaurar:\n{error}")
            return

        self.selected_ids.clear()
        self.config_data.last_applied_ids = []
        save_config(self.config_data)
        self.patch_banner.grid_forget()

        for card in self.mod_cards.values():
            card.set_checked(False)
        self._update_status_badge(0)
        self._update_selection_label()
        messagebox.showinfo("Restaurado", "Se restauró gameinfo.txt original y se limpiaron los mods de Versus.")
