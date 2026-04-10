"""Rocky Voice GUI - Settings popup panel."""

import tkinter as tk

import customtkinter as ctk

import virtual_mic
from config import load_config, save_config


class SettingsPanel(ctk.CTkToplevel):
    AUTO_DEVICE_LABEL = "Auto Detect (Virtual Mic or System Default)"

    def __init__(self, parent, on_save=None):
        super().__init__(parent)
        self.title("Rocky Voice - Settings")
        self.geometry("480x420")
        self.resizable(False, False)
        self.grab_set()

        self._on_save = on_save
        self._cfg = load_config()
        self._devices = virtual_mic.list_output_devices()

        self._build_ui()

    def _build_ui(self):
        pad = {"padx": 20, "pady": 8}

        ctk.CTkLabel(self, text="OpenRouter API Key", anchor="w").pack(fill="x", **pad)
        self._api_key_var = tk.StringVar(value=self._cfg.get("api_key", ""))
        api_entry = ctk.CTkEntry(self, textvariable=self._api_key_var, show="*", width=420)
        api_entry.pack(fill="x", padx=20, pady=(0, 12))

        show_var = tk.BooleanVar(value=False)

        def toggle_show():
            api_entry.configure(show="" if show_var.get() else "*")

        ctk.CTkCheckBox(self, text="Show key", variable=show_var, command=toggle_show).pack(
            anchor="w", padx=20
        )

        ctk.CTkFrame(self, height=1, fg_color="gray30").pack(fill="x", padx=20, pady=12)

        ctk.CTkLabel(self, text="Voice Model", anchor="w").pack(fill="x", **pad)
        self._model_var = tk.StringVar(value=self._cfg.get("model", "yourtts"))
        ctk.CTkOptionMenu(
            self,
            variable=self._model_var,
            values=["yourtts", "xtts", "rvc"],
        ).pack(anchor="w", padx=20, pady=(0, 12))

        ctk.CTkLabel(self, text="Playback Speed", anchor="w").pack(fill="x", **pad)
        speed_frame = ctk.CTkFrame(self, fg_color="transparent")
        speed_frame.pack(fill="x", padx=20, pady=(0, 12))
        self._speed_var = tk.DoubleVar(value=self._cfg.get("speed", 1.5))
        self._speed_label = ctk.CTkLabel(speed_frame, text=f"{self._speed_var.get():.1f}x", width=45)
        self._speed_label.pack(side="right")

        def on_speed(value):
            self._speed_label.configure(text=f"{float(value):.1f}x")

        ctk.CTkSlider(
            speed_frame,
            from_=0.5,
            to=2.0,
            variable=self._speed_var,
            command=on_speed,
        ).pack(side="left", fill="x", expand=True, padx=(0, 10))

        ctk.CTkLabel(self, text="Output Device", anchor="w").pack(fill="x", **pad)
        device_names = [self.AUTO_DEVICE_LABEL] + [d["name"] for d in self._devices]
        saved_idx = self._cfg.get("device_index")
        saved_name = self.AUTO_DEVICE_LABEL
        if saved_idx is not None:
            for device in self._devices:
                if device["index"] == saved_idx:
                    saved_name = device["name"]
                    break
        self._device_var = tk.StringVar(value=saved_name)
        ctk.CTkOptionMenu(self, variable=self._device_var, values=device_names).pack(
            anchor="w", padx=20, pady=(0, 12)
        )

        button_frame = ctk.CTkFrame(self, fg_color="transparent")
        button_frame.pack(fill="x", padx=20, pady=16)
        ctk.CTkButton(button_frame, text="Save", command=self._save, width=100).pack(
            side="right", padx=(8, 0)
        )
        ctk.CTkButton(
            button_frame,
            text="Cancel",
            command=self.destroy,
            fg_color="gray30",
            hover_color="gray40",
            width=100,
        ).pack(side="right")

    def _save(self):
        selected_name = self._device_var.get()
        device_index = None
        if selected_name != self.AUTO_DEVICE_LABEL:
            for device in self._devices:
                if device["name"] == selected_name:
                    device_index = device["index"]
                    break

        cfg = {
            "api_key": self._api_key_var.get().strip(),
            "model": self._model_var.get(),
            "speed": round(self._speed_var.get(), 1),
            "device_index": device_index,
        }
        save_config(cfg)
        if self._on_save:
            self._on_save(cfg)
        self.destroy()
