"""ModCard widget displaying a Workshop mod's thumbnail, metadata, badges, and actions."""

from __future__ import annotations

import subprocess
import webbrowser
from typing import Callable

import customtkinter as ctk
from PIL import Image

from src.workshop_scanner import WorkshopMod


class ModCard(ctk.CTkFrame):
    """A clean horizontal card representing a single Workshop mod in L4D2 Official style."""

    def __init__(
        self,
        master: ctk.CTkBaseClass,
        mod: WorkshopMod,
        enabled: bool,
        on_toggle: Callable[[str, bool], None],
        **kwargs,
    ) -> None:
        super().__init__(
            master,
            corner_radius=10,
            fg_color="#181a20",
            border_width=1,
            border_color="#262932",
            **kwargs,
        )
        self.mod = mod
        self._on_toggle = on_toggle
        self._var = ctk.BooleanVar(value=enabled)
        self._ctk_image: ctk.CTkImage | None = None

        self.grid_columnconfigure(1, weight=1)

        # Thumbnail or clean placeholder
        if mod.thumb_path and mod.thumb_path.is_file():
            try:
                pil_img = Image.open(mod.thumb_path).convert("RGB")
                pil_img = pil_img.resize((64, 64), Image.Resampling.LANCZOS)
                self._ctk_image = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=(64, 64))
                thumb_widget = ctk.CTkLabel(self, text="", image=self._ctk_image, width=64, height=64)
            except Exception:
                thumb_widget = self._make_placeholder()
        else:
            thumb_widget = self._make_placeholder()

        thumb_widget.grid(row=0, column=0, padx=(12, 12), pady=10, sticky="w")

        # Text info container
        info_frame = ctk.CTkFrame(self, fg_color="transparent")
        info_frame.grid(row=0, column=1, pady=8, sticky="ew")
        info_frame.grid_columnconfigure(0, weight=1)

        title_label = ctk.CTkLabel(
            info_frame,
            text=mod.title,
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color="#f1f3f5",
            anchor="w",
            justify="left",
        )
        title_label.grid(row=0, column=0, sticky="ew")

        meta_text = f"Por {mod.author}  •  ID: {mod.mod_id}  •  {mod.size_mb:.1f} MB"
        meta_label = ctk.CTkLabel(
            info_frame,
            text=meta_text,
            font=ctk.CTkFont(size=12),
            text_color="#868e96",
            anchor="w",
            justify="left",
        )
        meta_label.grid(row=1, column=0, pady=(2, 0), sticky="ew")

        # Discrete sv_consistency / script tags when applicable
        if mod.has_scripts or mod.has_models:
            badge_row = ctk.CTkFrame(info_frame, fg_color="transparent")
            badge_row.grid(row=2, column=0, pady=(4, 0), sticky="w")

            col = 0
            if mod.has_scripts:
                ctk.CTkLabel(
                    badge_row,
                    text="⚠ Scripts (posible bloqueo Versus)",
                    font=ctk.CTkFont(size=10, weight="bold"),
                    corner_radius=5,
                    padx=6,
                    pady=1,
                    fg_color="#3b260e",
                    text_color="#f59f00",
                ).grid(row=0, column=col, padx=(0, 6))
                col += 1

            if mod.has_models:
                ctk.CTkLabel(
                    badge_row,
                    text="Modelos (sv_consistency)",
                    font=ctk.CTkFont(size=10),
                    corner_radius=5,
                    padx=6,
                    pady=1,
                    fg_color="#232730",
                    text_color="#adb5bd",
                ).grid(row=0, column=col)

        # Quick-access buttons (Workshop page & Reveal VPK) + Toggle switch
        actions_frame = ctk.CTkFrame(self, fg_color="transparent")
        actions_frame.grid(row=0, column=2, padx=(8, 14), pady=10, sticky="e")

        if mod.mod_id.isdigit():
            ctk.CTkButton(
                actions_frame,
                text="Workshop",
                width=72,
                height=26,
                font=ctk.CTkFont(size=11),
                fg_color="#22252d",
                hover_color="#2e323d",
                text_color="#dee2e6",
                command=self._open_workshop,
            ).grid(row=0, column=0, padx=(0, 6))

        ctk.CTkButton(
            actions_frame,
            text="VPK",
            width=46,
            height=26,
            font=ctk.CTkFont(size=11),
            fg_color="#22252d",
            hover_color="#2e323d",
            text_color="#dee2e6",
            command=self._reveal_vpk,
        ).grid(row=0, column=1, padx=(0, 10))

        self.switch = ctk.CTkSwitch(
            actions_frame,
            text="",
            variable=self._var,
            command=self._handle_toggle,
            width=46,
            progress_color="#c92a2a",
            button_color="#f1f3f5",
            button_hover_color="#ffffff",
        )
        self.switch.grid(row=0, column=2)

    def _make_placeholder(self) -> ctk.CTkLabel:
        return ctk.CTkLabel(
            self,
            text="VPK",
            width=64,
            height=64,
            corner_radius=8,
            fg_color="#22252d",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#868e96",
        )

    def _open_workshop(self) -> None:
        webbrowser.open(f"https://steamcommunity.com/sharedfiles/filedetails/?id={self.mod.mod_id}")

    def _reveal_vpk(self) -> None:
        try:
            subprocess.Popen(["explorer", "/select,", str(self.mod.vpk_path)])
        except OSError:
            pass

    def _handle_toggle(self) -> None:
        self._on_toggle(self.mod.mod_id, self._var.get())

    def set_checked(self, value: bool) -> None:
        self._var.set(value)
