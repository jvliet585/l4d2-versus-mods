"""Main application window for L4D2 Versus Workshop Mod Manager (L4D2 Official + Sidebar)."""

from __future__ import annotations

import os
import sys
import threading
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk
from PIL import Image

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
        ctk.set_default_color_theme("dark-blue")

        self.title("L4D2 Versus Mod Manager")
        self.geometry("1000x690")
        self.minsize(820, 560)
        self.configure(fg_color="#0d0e11")

        self._logo_image: ctk.CTkImage | None = None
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

    def _assets_icon_path(self) -> Path:
        base_dir = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
        return base_dir / "assets" / "app_icon.ico"

    def _set_window_icon(self) -> None:
        icon_path = self._assets_icon_path()
        if icon_path.is_file():
            try:
                self.iconbitmap(str(icon_path))
            except Exception:
                pass

    def _build_layout(self) -> None:
        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # ══════════════════════════════════════════════════════════════════════
        # LEFT SIDEBAR (Negro Carbón + Rojo Sangre)
        # ══════════════════════════════════════════════════════════════════════
        sidebar = ctk.CTkFrame(
            self,
            width=275,
            corner_radius=0,
            fg_color="#14161b",
            border_width=1,
            border_color="#23262f",
        )
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_propagate(False)
        sidebar.grid_columnconfigure(0, weight=1)
        sidebar.grid_rowconfigure(4, weight=1)  # Spacer pushes bottom actions down

        # Brand Header
        brand_frame = ctk.CTkFrame(sidebar, fg_color="transparent")
        brand_frame.grid(row=0, column=0, padx=16, pady=(18, 12), sticky="ew")
        brand_frame.grid_columnconfigure(1, weight=1)

        icon_path = self._assets_icon_path()
        if icon_path.is_file():
            try:
                pil_logo = Image.open(icon_path).convert("RGBA").resize((42, 42), Image.Resampling.LANCZOS)
                self._logo_image = ctk.CTkImage(light_image=pil_logo, dark_image=pil_logo, size=(42, 42))
                ctk.CTkLabel(brand_frame, text="", image=self._logo_image).grid(
                    row=0, column=0, rowspan=2, padx=(0, 10)
                )
            except Exception:
                pass

        ctk.CTkLabel(
            brand_frame,
            text="L4D2 VERSUS",
            font=ctk.CTkFont(size=18, weight="bold"),
            text_color="#f1f3f5",
            anchor="w",
        ).grid(row=0, column=1, sticky="w")

        ctk.CTkLabel(
            brand_frame,
            text="Workshop Mod Manager",
            font=ctk.CTkFont(size=11),
            text_color="#e03131",
            anchor="w",
        ).grid(row=1, column=1, sticky="w")

        # Status Badge
        self.status_badge = ctk.CTkLabel(
            sidebar,
            text="Sin detectar",
            font=ctk.CTkFont(size=12, weight="bold"),
            corner_radius=8,
            height=30,
            fg_color="#22252d",
            text_color="#dee2e6",
        )
        self.status_badge.grid(row=1, column=0, padx=16, pady=(0, 14), sticky="ew")

        # Game Folder Section
        folder_box = ctk.CTkFrame(sidebar, corner_radius=10, fg_color="#1a1d24", border_width=1, border_color="#262932")
        folder_box.grid(row=2, column=0, padx=16, pady=(0, 12), sticky="ew")
        folder_box.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            folder_box,
            text="CARPETA DEL JUEGO",
            font=ctk.CTkFont(size=10, weight="bold"),
            text_color="#868e96",
            anchor="w",
        ).grid(row=0, column=0, padx=12, pady=(10, 2), sticky="ew")

        self.path_label = ctk.CTkLabel(
            folder_box,
            text="Buscando Left 4 Dead 2...",
            font=ctk.CTkFont(size=11),
            text_color="#ced4da",
            anchor="w",
            justify="left",
            wraplength=220,
        )
        self.path_label.grid(row=1, column=0, padx=12, pady=(0, 8), sticky="ew")

        self.browse_btn = ctk.CTkButton(
            folder_box,
            text="Cambiar carpeta",
            height=30,
            fg_color="#242730",
            hover_color="#303440",
            text_color="#f1f3f5",
            command=self._choose_folder,
        )
        self.browse_btn.grid(row=2, column=0, padx=12, pady=(0, 12), sticky="ew")

        # Profiles Section
        profile_box = ctk.CTkFrame(sidebar, corner_radius=10, fg_color="#1a1d24", border_width=1, border_color="#262932")
        profile_box.grid(row=3, column=0, padx=16, pady=(0, 12), sticky="ew")
        profile_box.grid_columnconfigure((0, 1), weight=1)

        ctk.CTkLabel(
            profile_box,
            text="PERFILES / PRESETS",
            font=ctk.CTkFont(size=10, weight="bold"),
            text_color="#868e96",
            anchor="w",
        ).grid(row=0, column=0, columnspan=2, padx=12, pady=(10, 4), sticky="ew")

        self.profile_var = ctk.StringVar(value=NO_PROFILE_LABEL)
        self.profile_menu = ctk.CTkOptionMenu(
            profile_box,
            variable=self.profile_var,
            values=[NO_PROFILE_LABEL],
            height=30,
            fg_color="#242730",
            button_color="#2e323d",
            button_hover_color="#3b404d",
            command=self._on_profile_selected,
        )
        self.profile_menu.grid(row=1, column=0, columnspan=2, padx=12, pady=(0, 8), sticky="ew")

        ctk.CTkButton(
            profile_box,
            text="Guardar",
            height=28,
            fg_color="#242730",
            hover_color="#303440",
            command=self._save_profile_dialog,
        ).grid(row=2, column=0, padx=(12, 4), pady=(0, 12), sticky="ew")

        ctk.CTkButton(
            profile_box,
            text="Eliminar",
            height=28,
            fg_color="#291719",
            hover_color="#452124",
            text_color="#ff8787",
            command=self._delete_current_profile,
        ).grid(row=2, column=1, padx=(4, 12), pady=(0, 12), sticky="ew")

        # Bottom Actions in Sidebar
        actions_box = ctk.CTkFrame(sidebar, fg_color="transparent")
        actions_box.grid(row=5, column=0, padx=16, pady=(4, 16), sticky="ew")
        actions_box.grid_columnconfigure(0, weight=1)

        self.info_label = ctk.CTkLabel(
            actions_box,
            text="0 mods seleccionados",
            font=ctk.CTkFont(size=12),
            text_color="#adb5bd",
            anchor="w",
        )
        self.info_label.grid(row=0, column=0, pady=(0, 8), sticky="ew")

        self.conflicts_btn = ctk.CTkButton(
            actions_box,
            text="Revisar conflictos",
            height=32,
            fg_color="#22252d",
            hover_color="#2e323d",
            text_color="#dee2e6",
            command=self._on_check_conflicts,
        )
        self.conflicts_btn.grid(row=1, column=0, pady=(0, 8), sticky="ew")

        self.restore_btn = ctk.CTkButton(
            actions_box,
            text="Restaurar original",
            height=34,
            fg_color="#231416",
            hover_color="#3d1d20",
            border_width=1,
            border_color="#862e2e",
            text_color="#ffa8a8",
            command=self._on_restore,
        )
        self.restore_btn.grid(row=2, column=0, pady=(0, 8), sticky="ew")

        self.apply_btn = ctk.CTkButton(
            actions_box,
            text="Aplicar en Versus",
            height=40,
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="#c92a2a",
            hover_color="#e03131",
            text_color="#ffffff",
            command=self._on_apply,
        )
        self.apply_btn.grid(row=3, column=0, pady=(0, 8), sticky="ew")

        self.play_btn = ctk.CTkButton(
            actions_box,
            text="Jugar L4D2",
            height=38,
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color="#2b8a3e",
            hover_color="#37b24d",
            text_color="#ffffff",
            command=self._launch_l4d2,
        )
        self.play_btn.grid(row=4, column=0, sticky="ew")

        # ══════════════════════════════════════════════════════════════════════
        # RIGHT MAIN AREA (Search + Recovery Banner + Mod List)
        # ══════════════════════════════════════════════════════════════════════
        main_area = ctk.CTkFrame(self, fg_color="transparent")
        main_area.grid(row=0, column=1, padx=14, pady=14, sticky="nsew")
        main_area.grid_columnconfigure(0, weight=1)
        main_area.grid_rowconfigure(2, weight=1)

        # Patch Recovery Banner (hidden by default)
        self.patch_banner = ctk.CTkFrame(
            main_area,
            corner_radius=10,
            fg_color="#2b1618",
            border_width=1,
            border_color="#c92a2a",
        )
        self.patch_banner.grid_columnconfigure(0, weight=1)

        self.patch_label = ctk.CTkLabel(
            self.patch_banner,
            text="",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#ffd8d8",
            anchor="w",
        )
        self.patch_label.grid(row=0, column=0, padx=(14, 8), pady=8, sticky="ew")

        ctk.CTkButton(
            self.patch_banner,
            text="Re-aplicar mods",
            width=125,
            height=28,
            fg_color="#c92a2a",
            hover_color="#e03131",
            command=self._reapply_saved_mods,
        ).grid(row=0, column=1, padx=4, pady=8)

        ctk.CTkButton(
            self.patch_banner,
            text="Ignorar",
            width=74,
            height=28,
            fg_color="#242730",
            hover_color="#303440",
            command=self._dismiss_patch_banner,
        ).grid(row=0, column=2, padx=(4, 12), pady=8)

        # Search & Quick Filter Toolbar
        toolbar = ctk.CTkFrame(main_area, fg_color="transparent")
        toolbar.grid(row=1, column=0, pady=(0, 8), sticky="ew")
        toolbar.grid_columnconfigure(0, weight=1)

        self.search_var = ctk.StringVar()
        self.search_var.trace_add("write", lambda *_: self._render_mod_list())

        self.search_entry = ctk.CTkEntry(
            toolbar,
            placeholder_text="Buscar mod por nombre, autor o ID...",
            textvariable=self.search_var,
            height=36,
            fg_color="#181a20",
            border_color="#2a2d36",
        )
        self.search_entry.grid(row=0, column=0, padx=(0, 8), sticky="ew")

        ctk.CTkButton(
            toolbar,
            text="Todos",
            width=70,
            height=36,
            fg_color="#1e2128",
            hover_color="#2b2f3a",
            command=self._select_all,
        ).grid(row=0, column=1, padx=3)

        ctk.CTkButton(
            toolbar,
            text="Ninguno",
            width=76,
            height=36,
            fg_color="#1e2128",
            hover_color="#2b2f3a",
            command=self._deselect_all,
        ).grid(row=0, column=2, padx=3)

        ctk.CTkButton(
            toolbar,
            text="Recargar",
            width=82,
            height=36,
            fg_color="#1e2128",
            hover_color="#2b2f3a",
            command=self._load_mods_async,
        ).grid(row=0, column=3, padx=(3, 0))

        # Scrollable Mod List
        self.scroll_frame = ctk.CTkScrollableFrame(
            main_area,
            corner_radius=12,
            fg_color="#111318",
            border_width=1,
            border_color="#20232b",
        )
        self.scroll_frame.grid(row=2, column=0, sticky="nsew")
        self.scroll_frame.grid_columnconfigure(0, weight=1)

        self.empty_label = ctk.CTkLabel(
            self.scroll_frame,
            text="Buscando mods de la Workshop...",
            font=ctk.CTkFont(size=14),
            text_color="#868e96",
        )
        self.empty_label.grid(row=0, column=0, pady=40)

    # ── Directory Detection & Scanning ──────────────────────────────────────

    def _auto_detect_game(self) -> None:
        if self.config_data.l4d2_dir and is_valid_l4d2_dir(self.config_data.l4d2_dir):
            self._set_l4d2_dir(Path(self.config_data.l4d2_dir))
            return

        detected = find_l4d2_dir()
        if detected:
            self._set_l4d2_dir(detected)
        else:
            self.path_label.configure(text="No detectada (selecciónala manualmente)")
            self.empty_label.configure(
                text="No se encontró Left 4 Dead 2 automáticamente.\nUsa 'Cambiar carpeta' en el panel izquierdo."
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
        self.path_label.configure(text=str(path))
        self._load_mods_async()

    def _load_mods_async(self) -> None:
        if not self.l4d2_dir or self._is_busy:
            return
        self._set_busy(True, "Escaneando mods...")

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
            self.patch_banner.grid(row=0, column=0, pady=(0, 8), sticky="ew")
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
            self.selected_ids = (
                get_active_mod_ids(self.l4d2_dir) & {m.mod_id for m in self.all_mods}
                if self.l4d2_dir
                else set()
            )
        else:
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
                text_color="#868e96",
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
        self.info_label.configure(text=f"{selected} de {total} mods seleccionados")

    def _update_status_badge(self, active_count: int) -> None:
        if active_count > 0:
            self.status_badge.configure(
                text=f"ACTIVO: {active_count} mod(s) en Versus",
                fg_color="#c92a2a",
                text_color="#ffffff",
            )
        else:
            self.status_badge.configure(
                text="ESTADO: Original",
                fg_color="#22252d",
                text_color="#dee2e6",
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

        self._set_busy(True, "Analizando conflictos...")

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
        win.configure(fg_color="#14161b")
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

        textbox = ctk.CTkTextbox(
            win,
            font=ctk.CTkFont(family="Consolas", size=12),
            fg_color="#0d0e11",
            border_width=1,
            border_color="#262932",
        )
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

        ctk.CTkButton(
            win,
            text="Cerrar",
            width=110,
            fg_color="#c92a2a",
            hover_color="#e03131",
            command=win.destroy,
        ).grid(row=2, column=0, pady=(0, 14))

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
        self._set_busy(True, "Aplicando en Versus...")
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
                "puedes ver el detalle en 'Revisar conflictos'."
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

        self._set_busy(True, "Restaurando original...")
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
